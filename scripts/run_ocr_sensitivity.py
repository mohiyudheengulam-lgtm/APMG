"""Paired OCR-success versus forced-failure counterfactuals for scanned benchmark inputs."""

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from agent_on_duty.audit import store
from agent_on_duty import pipeline
from agent_on_duty.agent.react import AgentRun, MAX_STEPS, MODEL, RUN_OPTIONS, THINK, RunStatus
from agent_on_duty.extraction import extract
from agent_on_duty.extraction.extract import OCRStatus, ocr_sensitivity_pairs


def _successful_ocr_exists(index_root: Path, path: str, package_id: str, build: dict) -> bool:
    reports = [build.get("ocr_metrics", {})]
    for contract_id in build.get("contracts", []):
        contract_build = index_root / path / "contracts" / contract_id / "build.json"
        if contract_build.exists():
            reports.append(json.loads(contract_build.read_text()).get("ocr_metrics", {}))
    return any(
        page.get("ocr_status") == OCRStatus.SUCCEEDED.value
        for report in reports
        for document in report.get("documents", [])
        for page in document.get("pages", [])
    )


def compare_runs(
    package_id: str,
    path: str,
    baseline,
    failed,
    expected_flags: list[str],
    counterfactual_error: str | None = None,
) -> dict:
    baseline_recommendation = baseline.recommendation.label if baseline.recommendation else None
    failed_recommendation = failed.recommendation.label if failed.recommendation else None
    baseline_pages = {(item["document"], item["page"]) for item in baseline.retrieved_evidence}
    failed_pages = {(item["document"], item["page"]) for item in failed.retrieved_evidence}

    def retrieval_signature(run):
        results = [
            {
                "tool": call["name"],
                "arguments": call["arguments"],
                "result": call.get("result_sha256", call["result"]),
            }
            for step in run.steps for call in step.tool_calls
            if call["name"] in {"search", "read"}
        ]
        return hashlib.sha256(json.dumps(results, sort_keys=True).encode()).hexdigest()

    def correct(recommendation):
        flags = set(recommendation.split(",")) - {"NO_DISCREPANCY"} if recommendation else set()
        return recommendation is not None and flags == set(expected_flags)

    return {
        "package_id": package_id,
        "path": path,
        "baseline_recommendation": baseline_recommendation,
        "failed_ocr_recommendation": failed_recommendation,
        "recommendation_changed": baseline_recommendation != failed_recommendation,
        "baseline_retrieved_pages": len(baseline_pages),
        "failed_ocr_retrieved_pages": len(failed_pages),
        "retrieved_pages_changed": baseline_pages != failed_pages,
        "retrieval_changed": (
            baseline_pages != failed_pages
            or retrieval_signature(baseline) != retrieval_signature(failed)
        ),
        "baseline_correct": correct(baseline_recommendation),
        "failed_ocr_correct": correct(failed_recommendation),
        "correctness_changed": correct(baseline_recommendation) != correct(failed_recommendation),
        "baseline_status": baseline.status.value,
        "failed_ocr_status": failed.status.value,
        "counterfactual_error": counterfactual_error,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default="bench1")
    parser.add_argument("--data", type=Path, default=Path("data/packages"))
    parser.add_argument("--index", type=Path, default=Path("data/index"))
    parser.add_argument("--packages", nargs="*", help="subset for diagnosis; incomplete coverage stays unverified")
    parser.add_argument("--paths", nargs="+", choices=("A", "B"), help="subset for diagnosis; defaults to manifest paths")
    args = parser.parse_args()

    try:
        output = store.benchmark_directory(Path("results"), args.tag)
        if not (output / "aod.sqlite").is_file():
            raise store.DatabaseIdentityError("Identified benchmark database required.")
    except store.DatabaseIdentityError as exc:
        parser.error(str(exc))
    manifest_path = output / "manifest.json"
    if not manifest_path.is_file():
        parser.error(f"Missing benchmark manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text())
    paths = args.paths or manifest.get("paths", [])
    package_ids = args.packages or manifest.get("packages", [])
    expected_pairs = ocr_sensitivity_pairs(manifest.get("ocr", {}), manifest.get("paths", []))
    selected_pairs = expected_pairs & {(package_id, path) for package_id in package_ids for path in paths}
    if not selected_pairs and expected_pairs:
        parser.error("Selected packages and paths contain no successful OCR pages.")

    comparisons = []
    with tempfile.TemporaryDirectory(prefix="ocr-sensitivity-", dir=output) as temp:
        temp_root = Path(temp)
        for package_id, path in sorted(selected_pairs):
            package = args.data / package_id
            if not package.is_dir():
                parser.error(f"Benchmark package is missing: {package}")
            baseline_index = temp_root / "baseline"
            failure_index = temp_root / "failed"
            build = pipeline.prepare(package, path, baseline_index)
            if not _successful_ocr_exists(baseline_index, path, package_id, build):
                raise RuntimeError(
                    f"{package_id}/{path} was recorded with successful OCR, but current extraction has none."
                )
            baseline, _ = pipeline.verify(package, path, baseline_index)

            original_ocr = extract._ocr_page
            extract._ocr_page = lambda page: (
                "", OCRStatus.FAILED, "Forced OCR-failure counterfactual",
            )
            counterfactual_error = None
            try:
                failed, _ = pipeline.verify(package, path, failure_index)
            except ValueError as exc:
                if str(exc) != "unrecognised document type":
                    raise
                counterfactual_error = f"{type(exc).__name__}: {exc}"
                failed = AgentRun(package_id=package_id, path=path, status=RunStatus.ERROR)
            finally:
                extract._ocr_page = original_ocr

            ground_truth = json.loads((package / "ground_truth.json").read_text())
            comparisons.append(compare_runs(
                package_id, path, baseline, failed, ground_truth["expected_flags"], counterfactual_error,
            ))

    covered_pairs = {(item["package_id"], item["path"]) for item in comparisons}
    all_pairs_covered = covered_pairs == expected_pairs
    settings = {"model": MODEL, "run_options": RUN_OPTIONS, "think": THINK, "max_steps": MAX_STEPS}
    report = {
        "status": "not_applicable" if not expected_pairs else "complete" if all_pairs_covered else "partial",
        "model_settings": settings,
        "expected_comparisons": len(expected_pairs),
        "completed_comparisons": len(comparisons),
        "recommendations_changed": sum(item["recommendation_changed"] for item in comparisons),
        "recommendation_sensitivity_percent": (
            round(100 * sum(item["recommendation_changed"] for item in comparisons) / len(comparisons), 2)
            if comparisons else 0.0
        ),
        "retrieval_changed_comparisons": sum(item["retrieval_changed"] for item in comparisons),
        "correctness_changed_comparisons": sum(item["correctness_changed"] for item in comparisons),
        "comparisons": comparisons,
    }
    sensitivity_path = output / "ocr_sensitivity.json"
    sensitivity_path.write_text(json.dumps(report, indent=1))

    if report["status"] == "complete":
        manifest = json.loads(manifest_path.read_text())
        sensitivity_reason = "Successful OCR pages require complete paired OCR sensitivity comparisons."
        if (
            manifest.get("benchmark_status") == "incomplete"
            and manifest.get("benchmark_status_reason") == sensitivity_reason
            and manifest.get("ocr_validation_status") == "complete"
            and not manifest.get("benchmark_eligibility_issues")
            and isinstance(manifest.get("expected_verifications"), int)
            and manifest.get("completed_verifications") == manifest.get("expected_verifications")
        ):
            manifest["benchmark_status"] = "complete"
            manifest["benchmark_status_reason"] = None
            manifest_path.write_text(json.dumps(manifest, indent=1))

    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
