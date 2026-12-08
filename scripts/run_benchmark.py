"""Controlled benchmark (Exposé §6.2): every package × both paths × N sequential runs, after one discarded warm-up.

    uv run python scripts/run_benchmark.py --tag bench1          # 24 packages × 2 paths × 3 runs
    uv run python scripts/run_benchmark.py --tag pilot-assisted --assisted
        # invoice, PO and goods receipt come from the verified extraction; the agent retrieves and judges MSA clauses

Writes results/<tag>/{aod.sqlite, audit/*.json, manifest.json}. Re-running a tag skips finished
(package, path, run) combinations, so an interrupted benchmark can resume.
"""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import ollama

from agent_on_duty import contracts, pipeline
from agent_on_duty.agent.react import BENCHMARK_MODEL, MAX_STEPS, MODEL, RUN_OPTIONS, THINK
from agent_on_duty.audit import store
from agent_on_duty.audit.store import RecommendationWriter
from agent_on_duty.extraction.extract import merge_ocr_reports, ocr_sensitivity_pairs
from agent_on_duty.retrieval.path_a import EMBED_MODEL

OCR_EVIDENCE_LOSS_THRESHOLD_PERCENT = 0.0


def _sh(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def ollama_env(name: str) -> str | None:
    """Value the local Ollama app was started with (macOS launchctl env, else this process env), if set."""
    import os
    return _sh("launchctl", "getenv", name) or os.environ.get(name) or None


def ollama_num_parallel() -> str | None:
    return ollama_env("OLLAMA_NUM_PARALLEL")


def manifest(args) -> dict:
    import faiss, pydantic, pymupdf  # noqa: E401 — versions only
    return {
        "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "hardware": {"cpu": _sh("sysctl", "-n", "machdep.cpu.brand_string") or platform.processor(),
                     "ram_bytes": _sh("sysctl", "-n", "hw.memsize"), "machine": platform.machine(),
                     "os": platform.platform()},
        "software": {"python": sys.version.split()[0], "ollama": _sh("ollama", "--version"),
                     "pymupdf": pymupdf.VersionBind, "faiss": faiss.__version__, "pydantic": pydantic.__version__},
        "source_control": {
            "commit": _sh("git", "rev-parse", "HEAD"),
            "dirty": bool(_sh("git", "status", "--porcelain", "--untracked-files=no")),
        },
        "ollama_num_parallel": ollama_num_parallel(),
        "ollama_flash_attention": ollama_env("OLLAMA_FLASH_ATTENTION"),
        "ollama_kv_cache_type": ollama_env("OLLAMA_KV_CACHE_TYPE"),
        "model": MODEL, "embed_model": EMBED_MODEL, "run_options": RUN_OPTIONS, "think": THINK, "max_steps": MAX_STEPS,
        "packages": args.packages, "paths": args.paths, "runs": args.runs,
        "mode": "assisted" if args.assisted else "research", "allow_parallel": args.allow_parallel,
        "contract_library_fingerprint": pipeline.contract_library_fingerprint(contracts.LIBRARY),
    }


def dataset_fingerprints(packages: list[Path]) -> dict:
    fingerprints = {}
    for package in packages:
        digest = hashlib.sha256()
        for pdf in sorted(package.glob("*.pdf")):
            digest.update(pdf.name.encode())
            with pdf.open("rb") as source:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(block)
        fingerprints[package.name] = {
            "pdfs_sha256": digest.hexdigest(),
            "ground_truth_sha256": hashlib.sha256((package / "ground_truth.json").read_bytes()).hexdigest(),
        }
    return fingerprints


def done_runs(audit_dir: Path, mode: str | None = None) -> set[tuple[str, str, int]]:
    out = set()
    for f in audit_dir.glob("*.json"):
        r = json.loads(f.read_text())
        if mode and r.get("mode", "research") != mode:
            continue
        out.add((r["package_id"], r["retrieval_path"], r.get("run")))
    return out


def audit_integrity_issues(
    audit_dir: Path,
    expected: set[tuple[str, str, int]],
    mode: str,
    tag: str,
    model_settings: dict,
) -> list[str]:
    issues = []
    for path in audit_dir.glob("*.json"):
        try:
            record = json.loads(path.read_text())
        except json.JSONDecodeError:
            issues.append(f"{path.name} is not valid JSON")
            continue
        if record.get("mode", "research") != mode:
            continue
        key = (record.get("package_id"), record.get("retrieval_path"), record.get("run"))
        if key not in expected:
            issues.append(f"{path.name} does not match an expected package/path/run")
        if record.get("tag") != tag:
            issues.append(f"{path.name} has a missing or mismatched benchmark tag")
        if record.get("model_settings") != model_settings:
            issues.append(f"{path.name} has mismatched model settings")
        if not isinstance(record.get("ocr_metrics"), dict):
            issues.append(f"{path.name} is missing OCR metrics")
        if not isinstance(record.get("retrieved_evidence"), list):
            issues.append(f"{path.name} is missing retrieved-evidence provenance")
    return issues


def manifest_mismatches(previous: dict, current: dict) -> list[str]:
    fields = (
        "model", "embed_model", "run_options", "think", "max_steps", "packages", "paths", "runs",
        "mode", "allow_parallel", "ollama_num_parallel", "ollama_flash_attention", "ollama_kv_cache_type",
        "software", "hardware", "dataset_fingerprints", "contract_library_fingerprint",
        "ocr_evidence_loss_threshold_percent", "source_control",
    )
    return [field for field in fields if field in previous and previous[field] != current[field]]


def benchmark_ocr_report(packages: list[Path], path: str, index_root: Path) -> dict:
    """Count each package PDF once and each shared library contract once."""
    reports, contract_packages = [], {}
    for package in packages:
        build_path = index_root / path / package.name / "build.json"
        build = json.loads(build_path.read_text())
        if "ocr_metrics" not in build:
            raise RuntimeError(f"Missing OCR metrics in {build_path}; rebuild the indexes before benchmarking.")
        report = build["ocr_metrics"]
        for source in report.get("documents", []):
            source["affected_package_ids"] = [package.name]
        reports.append(report)
        for contract_id in build.get("contracts", []):
            contract_packages.setdefault(contract_id, set()).add(package.name)
    for contract_id, affected_packages in sorted(contract_packages.items()):
        build_path = index_root / path / "contracts" / contract_id / "build.json"
        build = json.loads(build_path.read_text())
        if "ocr_metrics" not in build:
            raise RuntimeError(f"Missing OCR metrics in {build_path}; rebuild the indexes before benchmarking.")
        report = build["ocr_metrics"]
        for source in report.get("documents", []):
            source["affected_package_ids"] = sorted(affected_packages)
        reports.append(report)
    combined = merge_ocr_reports(reports)
    combined["potentially_affected_package_ids"] = sorted({
        package_id
        for source in combined["documents"]
        if any(page["ocr_status"] in {"failed", "skipped"} for page in source["pages"])
        for package_id in source.get("affected_package_ids", [])
    })
    combined["potentially_affected_packages"] = len(combined["potentially_affected_package_ids"])
    return combined


def select_packages(data: Path, requested: list[str] | None = None) -> list[Path]:
    if not data.is_dir():
        raise ValueError(f"Benchmark package directory does not exist: {data}")
    if requested and len(set(requested)) != len(requested):
        raise ValueError("Duplicate benchmark package IDs are not allowed")
    found = {p.name: p for p in data.iterdir() if p.is_dir()}
    missing = sorted(set(requested or []) - found.keys())
    if missing:
        raise ValueError(f"Unknown benchmark package(s): {', '.join(missing)}")
    packages = sorted((found[name] for name in requested), key=lambda p: p.name) if requested else \
        sorted(found.values(), key=lambda p: p.name)
    if not packages:
        raise ValueError(f"No benchmark packages found in {data}")
    for package in packages:
        ground_truth_path = package / "ground_truth.json"
        if not ground_truth_path.is_file():
            raise ValueError(f"Missing ground_truth.json for {package.name}")
        if not list(package.glob("*.pdf")):
            raise ValueError(f"No PDF documents found for {package.name}")
        try:
            truth = json.loads(ground_truth_path.read_text())
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid ground_truth.json for {package.name}: {exc}") from exc
        if not isinstance(truth, dict):
            raise ValueError(f"Invalid ground_truth.json for {package.name}: expected a JSON object")
        required = {"documents", "fields", "expected_flags", "expected_recommendation"}
        missing_fields = required - truth.keys()
        if missing_fields:
            raise ValueError(f"Incomplete ground truth for {package.name}: missing {', '.join(sorted(missing_fields))}")
        if (not isinstance(truth["documents"], dict) or not isinstance(truth["fields"], dict)
                or not isinstance(truth["expected_flags"], list)
                or not isinstance(truth["expected_recommendation"], str)):
            raise ValueError(f"Invalid ground-truth field types for {package.name}")
    return packages


def benchmark_status(ocr_stats: dict, threshold: float = OCR_EVIDENCE_LOSS_THRESHOLD_PERCENT) -> str:
    return "incomplete" if ocr_stats.get("evidence_loss_percent", 0) > threshold else "complete"


def benchmark_eligibility_issues(tag: str, model: str, assisted: bool, paths: list[str], runs: int,
                                 package_count: int, num_parallel: str | None,
                                 worktree_dirty: bool = False) -> list[str]:
    issues = []
    if tag != "bench1":
        issues.append("The final benchmark tag must be 'bench1'.")
    if model != BENCHMARK_MODEL:
        issues.append(f"The final benchmark model must be {BENCHMARK_MODEL}.")
    if assisted:
        issues.append("Assisted-mode runs are excluded from benchmark results.")
    if set(paths) != {"A", "B"} or len(paths) != 2:
        issues.append("The final benchmark must include Path A and Path B exactly once.")
    if runs != 3:
        issues.append("The final benchmark requires three runs per package and path.")
    if package_count != 24:
        issues.append("The final benchmark requires all 24 generated packages.")
    if num_parallel != "1":
        issues.append("The final benchmark requires OLLAMA_NUM_PARALLEL=1.")
    if worktree_dirty:
        issues.append("The benchmark code must be committed with a clean worktree for reproducibility.")
    return issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="bench1")
    ap.add_argument("--packages", nargs="*", help="package ids (default: all)")
    ap.add_argument("--paths", nargs="+", default=["A", "B"])
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--data", type=Path, default=Path("data/packages"))
    ap.add_argument("--index", type=Path, default=Path("data/index"))
    ap.add_argument("--assisted", action="store_true",
                    help="pre-submit invoice, PO and goods receipt from the verified extraction (recorded in the manifest)")
    ap.add_argument("--allow-parallel", action="store_true",
                    help="run even if OLLAMA_NUM_PARALLEL is not 1 (recorded in the manifest)")
    args = ap.parse_args()

    try:
        out = store.benchmark_directory(Path("results"), args.tag)
    except store.DatabaseIdentityError as exc:
        ap.error(str(exc))
    db = out / "aod.sqlite"
    previous_manifest_path = out / "manifest.json"
    if db.is_file() and not previous_manifest_path.is_file() and store.list_verifications(db, kind=store.BENCHMARK):
        ap.error("Existing benchmark records require their original run manifest. Use an unused --tag.")
    if args.runs < 1:
        ap.error("--runs must be at least 1")
    if not args.paths or any(path not in {"A", "B"} for path in args.paths):
        ap.error("--paths must contain A and/or B")
    if ollama_num_parallel() != "1" and not args.allow_parallel:
        sys.exit("OLLAMA_NUM_PARALLEL is not 1 (Exposé §6.2). See SETUP.md (Ollama settings), restart Ollama, "
                 "then retry — or pass --allow-parallel for a non-final run.")
    if MODEL != BENCHMARK_MODEL:
        print(f"NOTE: AOD_MODEL={MODEL} — a development run, not a benchmark result (the exposé fixes "
              f"{BENCHMARK_MODEL}). The model is recorded in the manifest.")

    try:
        pkgs = select_packages(args.data, args.packages)
    except ValueError as exc:
        ap.error(str(exc))
    args.packages = [p.name for p in pkgs]
    run_manifest = manifest(args) | {
        "benchmark_status": "preparing",
        "ocr_evidence_loss_threshold_percent": OCR_EVIDENCE_LOSS_THRESHOLD_PERCENT,
        "dataset_fingerprints": dataset_fingerprints(pkgs),
    }
    readiness_issues = benchmark_eligibility_issues(
        args.tag, MODEL, args.assisted, args.paths, args.runs, len(pkgs), ollama_num_parallel(),
        run_manifest["source_control"]["dirty"],
    )
    run_manifest["benchmark_eligibility_issues"] = readiness_issues
    if previous_manifest_path.exists():
        mismatches = manifest_mismatches(json.loads(previous_manifest_path.read_text()), run_manifest)
        if mismatches:
            ap.error(
                f"Tag {args.tag!r} already contains results with different settings "
                f"({', '.join(mismatches)}); use a new --tag."
            )
    mode = "assisted" if args.assisted else "research"
    expected = {
        (package.name, path, run)
        for package in pkgs for path in args.paths for run in range(1, args.runs + 1)
    }
    audit_issues = audit_integrity_issues(
        out / "audit", expected, mode, args.tag,
        {"model": MODEL, **RUN_OPTIONS, "think": THINK, "max_steps": MAX_STEPS},
    )
    if audit_issues:
        ap.error(
            f"Tag {args.tag!r} contains inconsistent audit records "
            f"({'; '.join(audit_issues)}); use a new --tag."
        )
    try:
        store.initialize_database(db, store.BENCHMARK)
    except store.DatabaseIdentityError as exc:
        ap.error(str(exc))
    (out / "manifest.json").write_text(json.dumps(run_manifest, indent=1))
    writer = RecommendationWriter(db, out / "audit", kind=store.BENCHMARK)

    for pdir in pkgs:  # preparation (criterion 4) — timed, not part of verification latency
        for path in args.paths:
            pipeline.prepare(pdir, path, args.index)

    ocr_path = "A" if "A" in args.paths else args.paths[0]
    ocr_stats = benchmark_ocr_report(pkgs, ocr_path, args.index)
    run_manifest["ocr"] = ocr_stats
    linked_contract_ids = {
        contract_id
        for package in pkgs
        for contract_id in json.loads(
            (args.index / ocr_path / package.name / "build.json").read_text()
        ).get("contracts", [])
    }
    run_manifest["linked_contract_fingerprints"] = {
        contract_id: json.loads(
            (args.index / ocr_path / "contracts" / contract_id / "build.json").read_text()
        )["source_fingerprint"]
        for contract_id in sorted(linked_contract_ids)
    }
    run_manifest["ocr_validation_status"] = benchmark_status(ocr_stats)
    run_manifest["benchmark_status"] = (
        "incomplete" if run_manifest["ocr_validation_status"] == "incomplete" or readiness_issues else "running"
    )
    status_reasons = []
    if run_manifest["ocr_validation_status"] == "incomplete":
        status_reasons.append("OCR evidence loss exceeds the zero-percent benchmark threshold.")
    status_reasons.extend(readiness_issues)
    run_manifest["benchmark_status_reason"] = "; ".join(status_reasons) or None
    (out / "ocr.json").write_text(json.dumps(ocr_stats, indent=1))
    (out / "manifest.json").write_text(json.dumps(run_manifest, indent=1))
    if run_manifest["benchmark_status"] == "incomplete":
        print("WARNING: benchmark eligibility failed; " + run_manifest["benchmark_status_reason"], flush=True)

    print("warm-up (discarded) ...", flush=True)
    for path in args.paths:
        pipeline.verify(pkgs[0], path, args.index, assisted=args.assisted)

    done = done_runs(out / "audit", mode)
    todo = [(p, path, r) for r in range(1, args.runs + 1) for p in pkgs for path in args.paths
            if (p.name, path, r) not in done]
    print(f"{len(todo)} verifications to run (sequential)", flush=True)
    t0 = time.perf_counter()
    for i, (pdir, path, r) in enumerate(todo, 1):
        run, vid = pipeline.verify(pdir, path, args.index, writer, extra={"run": r, "tag": args.tag},
                                   assisted=args.assisted)
        rec = run.recommendation.label if run.recommendation else "-"
        eta = (time.perf_counter() - t0) / i * (len(todo) - i) / 60
        print(f"[{i}/{len(todo)}] {pdir.name} {path} run{r} ({run.mode}): {run.status.value} {run.seconds:.0f}s {rec}"
              f"  (eta {eta:.0f} min)",
              flush=True)
    completed = done_runs(out / "audit", mode)
    expected = {(p.name, path, r) for p in pkgs for path in args.paths for r in range(1, args.runs + 1)}
    run_manifest["completed_verifications"] = len(completed & expected)
    run_manifest["expected_verifications"] = len(expected)
    missing_ocr_metrics = 0
    for audit in (out / "audit").glob("*.json"):
        record = json.loads(audit.read_text())
        key = (record["package_id"], record["retrieval_path"], record.get("run"))
        if record.get("mode", "research") == mode and key in expected and not isinstance(record.get("ocr_metrics"), dict):
            missing_ocr_metrics += 1
    if (run_manifest["ocr_validation_status"] == "incomplete" or readiness_issues
            or run_manifest["completed_verifications"] < len(expected) or missing_ocr_metrics):
        run_manifest["benchmark_status"] = "incomplete"
        if run_manifest["completed_verifications"] < len(expected) or missing_ocr_metrics:
            status_reasons.append("Expected verification runs or OCR audit metrics are missing.")
    else:
        required_pairs = ocr_sensitivity_pairs(ocr_stats, args.paths)
        sensitivity_path = out / "ocr_sensitivity.json"
        sensitivity = json.loads(sensitivity_path.read_text()) if sensitivity_path.exists() else {}
        completed_pairs = {
            (item.get("package_id"), item.get("path"))
            for item in sensitivity.get("comparisons", [])
        }
        expected_settings = {
            "model": MODEL, "run_options": RUN_OPTIONS, "think": THINK, "max_steps": MAX_STEPS,
        }
        if required_pairs and (
            sensitivity.get("status") != "complete"
            or completed_pairs != required_pairs
            or len(sensitivity.get("comparisons", [])) != len(required_pairs)
            or sensitivity.get("model_settings") != expected_settings
        ):
            run_manifest["benchmark_status"] = "incomplete"
            status_reasons.append("Successful OCR pages require complete paired OCR sensitivity comparisons.")
        else:
            run_manifest["benchmark_status"] = "complete"
    run_manifest["benchmark_status_reason"] = "; ".join(status_reasons) or None
    (out / "manifest.json").write_text(json.dumps(run_manifest, indent=1))


if __name__ == "__main__":
    main()
