import importlib.util
import json
from types import SimpleNamespace
from pathlib import Path

import pytest

from agent_on_duty import contracts, pipeline
from agent_on_duty.audit.store import BENCHMARK, initialize_database
from agent_on_duty.extraction.extract import (
    DocType, ExtractedDocument, OCRStatus, PageText, ocr_report, ocr_sensitivity_pairs,
)


def _load_script(name):
    path = Path(__file__).parents[1] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


evaluate_module = _load_script("evaluate")
benchmark_module = _load_script("run_benchmark")
evaluate = evaluate_module.evaluate
ocr_impact = evaluate_module.ocr_impact
OCR_EVIDENCE_LOSS_THRESHOLD_PERCENT = benchmark_module.OCR_EVIDENCE_LOSS_THRESHOLD_PERCENT
benchmark_ocr_report = benchmark_module.benchmark_ocr_report
audit_integrity_issues = benchmark_module.audit_integrity_issues
dataset_fingerprints = benchmark_module.dataset_fingerprints
benchmark_eligibility_issues = benchmark_module.benchmark_eligibility_issues
benchmark_status = benchmark_module.benchmark_status
select_packages = benchmark_module.select_packages
dataset_integrity_issues = evaluate_module.dataset_integrity_issues
compare_runs = _load_script("run_ocr_sensitivity").compare_runs


def test_dataset_selection_requires_valid_ground_truth(packages):
    root = packages[0].parent

    assert select_packages(root, [packages[0].name]) == [packages[0]]
    with pytest.raises(ValueError, match="Unknown benchmark package"):
        select_packages(root, ["PKG-NOT-FOUND"])
    with pytest.raises(ValueError, match="Duplicate benchmark package"):
        select_packages(root, [packages[0].name, packages[0].name])


def test_dataset_selection_rejects_missing_ground_truth(tmp_path):
    package = tmp_path / "PKG-BAD"
    package.mkdir()
    (package / "invoice.pdf").touch()

    with pytest.raises(ValueError, match="Missing ground_truth.json"):
        select_packages(tmp_path)


def test_dataset_selection_rejects_malformed_ground_truth(tmp_path):
    package = tmp_path / "PKG-BAD"
    package.mkdir()
    (package / "invoice.pdf").touch()
    (package / "ground_truth.json").write_text("[]")

    with pytest.raises(ValueError, match="expected a JSON object"):
        select_packages(tmp_path)


def test_ocr_inventory_counts_package_and_shared_contract_once(tmp_path):
    index = tmp_path / "index" / "A"
    package_report = ocr_report([
        ExtractedDocument(
            filename="invoice.pdf", doc_type=DocType.INVOICE,
            pages=[PageText(page=1, text="invoice")],
        )
    ])
    contract_report = ocr_report([
        ExtractedDocument(
            filename="msa.pdf", doc_type=DocType.MSA,
            pages=[PageText(page=1, text="", ocr=True, ocr_status=OCRStatus.FAILED)],
        )
    ])
    package_dir = index / "PKG-001"
    package_dir.mkdir(parents=True)
    (package_dir / "build.json").write_text(json.dumps({
        "contracts": ["supplier"], "ocr_metrics": package_report,
    }))
    contract_dir = index / "contracts" / "supplier"
    contract_dir.mkdir(parents=True)
    (contract_dir / "build.json").write_text(json.dumps({"ocr_metrics": contract_report}))

    result = benchmark_ocr_report([package_dir], "A", tmp_path / "index")

    assert result["total_documents_processed"] == 2
    assert result["total_pdf_pages_processed"] == 2
    assert result["ocr_failed_pages"] == 1
    assert result["evidence_loss_percent"] == 100
    assert result["potentially_affected_packages"] == 1
    assert result["potentially_affected_package_ids"] == ["PKG-001"]


def test_zero_ocr_evidence_loss_threshold_marks_any_failure_incomplete():
    assert OCR_EVIDENCE_LOSS_THRESHOLD_PERCENT == 0
    assert benchmark_status({"evidence_loss_percent": 0}) == "complete"
    assert benchmark_status({"evidence_loss_percent": 0.01}) == "incomplete"


def test_pilot_settings_cannot_be_marked_benchmark_eligible():
    issues = benchmark_eligibility_issues(
        "pilot", "qwen3:1.7b", False, ["B"], 1, 1, "1",
    )

    assert len(issues) == 4
    assert any("bench1" in issue for issue in issues)
    assert any("Path A and Path B" in issue for issue in issues)
    assert any("clean worktree" in issue for issue in benchmark_eligibility_issues(
        "bench1", "qwen3:1.7b", False, ["A", "B"], 3, 24, "1", worktree_dirty=True,
    ))


def test_evaluation_detects_changed_benchmark_inputs(tmp_path):
    package = tmp_path / "PKG-001"
    package.mkdir()
    (package / "invoice.pdf").write_bytes(b"synthetic pdf input")
    ground_truth = package / "ground_truth.json"
    ground_truth.write_text('{"expected_flags": []}')
    manifest = {
        "packages": ["PKG-001"],
        "dataset_fingerprints": dataset_fingerprints([package]),
        "contract_library_fingerprint": pipeline.contract_library_fingerprint(contracts.LIBRARY),
    }

    assert dataset_integrity_issues(tmp_path, manifest) == []

    ground_truth.write_text('{"expected_flags": ["FLAGGED_SURCHARGE"]}')
    assert dataset_integrity_issues(tmp_path, manifest) == [
        "Package input fingerprint changed: PKG-001"
    ]


def test_benchmark_resume_rejects_mismatched_audit_settings(tmp_path):
    audit_dir = tmp_path / "audit"
    audit_dir.mkdir()
    settings = {"model": "qwen3:1.7b", "think": False, "max_steps": 8}
    audit = {
        "package_id": "PKG-001",
        "retrieval_path": "B",
        "run": 1,
        "mode": "research",
        "tag": "bench1",
        "model_settings": settings,
        "ocr_metrics": {},
        "retrieved_evidence": [],
    }
    audit_path = audit_dir / "run.json"
    audit_path.write_text(json.dumps(audit))
    expected = {("PKG-001", "B", 1)}

    assert audit_integrity_issues(audit_dir, expected, "research", "bench1", settings) == []

    audit["model_settings"] = {**settings, "model": "different-model"}
    audit_path.write_text(json.dumps(audit))
    assert "run.json has mismatched model settings" in audit_integrity_issues(
        audit_dir, expected, "research", "bench1", settings,
    )


def test_ocr_sensitivity_distinguishes_potential_from_retrieved_page_impact():
    metrics = ocr_report([
        ExtractedDocument(
            filename="scan.pdf", doc_type=DocType.MSA,
            pages=[PageText(page=2, text="", ocr=True, ocr_status=OCRStatus.FAILED)],
        )
    ])
    run = {"ocr_metrics": metrics, "retrieved_evidence": [{"document": "scan.pdf", "page": 2}]}

    impact = ocr_impact(run)

    assert impact == {
        "failed_pages": 1, "retrieved_failed_pages": 1, "affected": True, "retrieved_affected": True,
    }


def test_ocr_sensitivity_pairs_measure_retrieval_and_recommendation_changes():
    metrics = ocr_report([
        ExtractedDocument(
            filename="scan.pdf", doc_type=DocType.MSA,
            pages=[PageText(page=2, text="OCR evidence", ocr=True, ocr_status=OCRStatus.SUCCEEDED)],
        )
    ])
    metrics["documents"][0]["affected_package_ids"] = ["PKG-001"]
    baseline = SimpleNamespace(
        recommendation=SimpleNamespace(label="FLAGGED_SURCHARGE"),
        retrieved_evidence=[{"document": "scan.pdf", "page": 2}],
        status=SimpleNamespace(value="finished"),
        steps=[SimpleNamespace(tool_calls=[{
            "name": "read", "arguments": {"file": "msa/fees.md"}, "result": "same truncated output",
            "result_sha256": "successful-ocr-result",
        }])],
    )
    failed = SimpleNamespace(
        recommendation=SimpleNamespace(label="NO_DISCREPANCY"),
        retrieved_evidence=[{"document": "scan.pdf", "page": 2}],
        status=SimpleNamespace(value="finished"),
        steps=[SimpleNamespace(tool_calls=[{
            "name": "read", "arguments": {"file": "msa/fees.md"}, "result": "same truncated output",
            "result_sha256": "failed-ocr-result",
        }])],
    )

    assert ocr_sensitivity_pairs(metrics, ["A", "B"]) == {("PKG-001", "A"), ("PKG-001", "B")}
    comparison = compare_runs("PKG-001", "B", baseline, failed, ["FLAGGED_SURCHARGE"])
    assert comparison["recommendation_changed"]
    assert comparison["retrieval_changed"]
    assert not comparison["retrieved_pages_changed"]
    assert comparison["correctness_changed"]


def test_evaluation_requires_paired_sensitivity_for_successful_ocr(packages, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    package = packages[0]
    output = tmp_path / "results" / "sensitivity-required"
    (output / "audit").mkdir(parents=True)
    initialize_database(output / "aod.sqlite", BENCHMARK)
    report = ocr_report([
        ExtractedDocument(
            filename="scan.pdf", doc_type=DocType.MSA,
            pages=[PageText(page=1, text="clause", ocr=True, ocr_status=OCRStatus.SUCCEEDED)],
        )
    ])
    report["documents"][0]["affected_package_ids"] = [package.name]
    manifest = {
        "benchmark_status": "complete",
        "expected_verifications": 0,
        "completed_verifications": 0,
        "ocr_evidence_loss_threshold_percent": 0,
        "packages": [package.name],
        "paths": ["B"],
        "dataset_fingerprints": dataset_fingerprints([package]),
        "contract_library_fingerprint": pipeline.contract_library_fingerprint(contracts.LIBRARY),
        "model": "qwen3:1.7b",
        "run_options": {},
        "think": False,
        "max_steps": 8,
        "ocr": report,
    }
    (output / "manifest.json").write_text(json.dumps(manifest))

    result = evaluate("sensitivity-required", package.parent, tmp_path / "index")

    assert result["_ocr"]["benchmark_status"] == "incomplete"
    assert "run_ocr_sensitivity.py --tag sensitivity-required" in result["_ocr"]["sensitivity_issues"][0]


def test_evaluation_exports_ocr_stats_and_incomplete_warning(packages, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "results" / "ocr-regression"
    (output / "audit").mkdir(parents=True)
    initialize_database(output / "aod.sqlite", BENCHMARK)
    report = ocr_report([
        ExtractedDocument(
            filename="scan.pdf", doc_type=DocType.MSA,
            pages=[PageText(page=3, text="", ocr=True, ocr_status=OCRStatus.SKIPPED, image_only=True)],
        )
    ])
    (output / "manifest.json").write_text(json.dumps({
        "benchmark_status": "incomplete",
        "ocr_evidence_loss_threshold_percent": 0,
        "ocr": report,
    }))

    result = evaluate("ocr-regression", packages[0].parent, tmp_path / "index")
    summary = (output / "summary.md").read_text()
    exported = json.loads((output / "ocr.json").read_text())

    assert result["_ocr"]["benchmark_status"] == "incomplete"
    assert result["_ocr"]["ocr_skipped_pages"] == 1
    assert "OCR Statistics" in summary
    assert "do not treat these results as benchmark conclusions" in summary
    assert exported["documents"][0]["document"] == "scan.pdf"


def test_evaluation_marks_interrupted_run_incomplete(packages, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    output = tmp_path / "results" / "interrupted"
    (output / "audit").mkdir(parents=True)
    initialize_database(output / "aod.sqlite", BENCHMARK)
    report = ocr_report([
        ExtractedDocument(
            filename="invoice.pdf", doc_type=DocType.INVOICE,
            pages=[PageText(page=1, text="invoice")],
        )
    ])
    (output / "manifest.json").write_text(json.dumps({
        "benchmark_status": "running",
        "expected_verifications": 1,
        "completed_verifications": 0,
        "ocr_evidence_loss_threshold_percent": 0,
        "ocr": report,
    }))

    result = evaluate("interrupted", packages[0].parent, tmp_path / "index")

    assert result["_ocr"]["benchmark_status"] == "incomplete"
    assert "OCR reliability is incomplete" in (output / "summary.md").read_text()
