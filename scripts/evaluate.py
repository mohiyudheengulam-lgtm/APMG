"""Evaluation (Exposé §6.3–6.5): audit records + ground truth → results/<tag>/summary.md and CSVs.

    uv run python scripts/evaluate.py --tag bench1
    uv run python scripts/evaluate.py --tag pilot
"""

import argparse
import csv
import hashlib
import json
import statistics
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from agent_on_duty import contracts, pipeline
from agent_on_duty.audit import store
from agent_on_duty.extraction.extract import merge_ocr_reports, ocr_sensitivity_pairs

FLAGS = ["FLAGGED_PRICE_MISMATCH", "FLAGGED_QUANTITY_MISMATCH", "FLAGGED_LINE_TOTAL_MISMATCH",
         "FLAGGED_SURCHARGE", "FLAGGED_MISSING_DOCUMENT"]
ROUTING_MARGIN = 5.0  # percentage points (§6.4)


def dec(v) -> Decimal | None:
    try:
        return Decimal(str(v)) if v is not None else None
    except InvalidOperation:
        return None


# ------------------------------------------------------------------ per-run scoring

def score_fields(run: dict, gt: dict) -> tuple[int, int]:
    """EM over every ground-truth line field (quantity, unit_price, line_total) and invoice surcharge amount."""
    correct = total = 0
    for doc_type, expected in gt["fields"].items():
        submitted = {ln["item_no"]: ln for ln in (run["submitted_values"].get(doc_type) or {}).get("lines", [])}
        for line in expected["lines"]:
            got = submitted.get(line["item_no"], {})
            for key in ("quantity", "unit_price", "line_total"):
                if key in line:
                    total += 1
                    correct += dec(got.get(key)) == dec(line[key])
        if doc_type == "invoice":
            got_s = {s["label"].lower(): dec(s["amount"]) for s in
                     (run["submitted_values"].get("invoice") or {}).get("surcharges", [])}
            for s in expected["surcharges"]:
                total += 1
                correct += got_s.get(s["label"].lower()) == dec(s["amount"])
    return correct, total


def score_calculations(run: dict, gt: dict) -> tuple[int, int]:
    """EM of each expected variance amount (quantity, price, line total) against the tool calculations."""
    calcs = run.get("findings") or []
    correct = total = 0
    for f in gt["expected_findings"]:
        if f.get("error_type") in ("quantity", "price", "line_total"):
            total += 1
            correct += any(c["flag"] == f["flag"] and c.get("item_no") == f["item_no"] and dec(c.get("amount")) == dec(f["amount"])
                           for c in calcs)
    return correct, total


def score_citation(run: dict, gt: dict) -> tuple[int, int]:
    """Clause citation is correct only if document and page match (§6.3). Scored where a surcharge is present."""
    if not gt["surcharge_relevant"]:
        return 0, 0
    want = gt["msa_clauses"]["surcharges"]
    cites = run.get("cited_clauses") or []
    ok = bool(cites) and all(c["document"] == want["document"] and c["page"] == want["page"] for c in cites)
    return int(ok), 1


def predicted_flags(run: dict) -> set[str]:
    return set(run["recommendation"].split(",")) - {"NO_DISCREPANCY"} if run["recommendation"] else set()


def evidence_complete(run: dict, gt: dict) -> bool:
    """Every finding carries evidence, and every surcharge finding cites the correct MSA document and page."""
    want = gt["msa_clauses"]["surcharges"]
    for f in run.get("findings") or []:
        if not f.get("evidence"):
            return False
        if f["flag"] == "FLAGGED_SURCHARGE" and not any(
                e["document"] == want["document"] and e["page"] == want["page"] for e in f["evidence"]):
            return False
    return run["recommendation"] is not None


def ocr_impact(run: dict) -> dict:
    """Relate failed OCR source pages to the pages actually returned by retrieval tools."""
    failed_pages = {
        (doc["document"], page["page"])
        for doc in (run.get("ocr_metrics") or {}).get("documents", [])
        for page in doc["pages"]
        if page["ocr_status"] in ("failed", "skipped")
    }
    retrieved = {
        (item["document"], item["page"])
        for item in run.get("retrieved_evidence", [])
    }
    affected_pages = failed_pages & retrieved
    return {
        "failed_pages": len(failed_pages),
        "retrieved_failed_pages": len(affected_pages),
        "affected": bool(failed_pages),
        "retrieved_affected": bool(affected_pages),
    }


def dataset_integrity_issues(data: Path, manifest: dict) -> list[str]:
    expected = manifest.get("dataset_fingerprints")
    package_ids = manifest.get("packages")
    if not isinstance(expected, dict) or not isinstance(package_ids, list):
        return ["Manifest is missing package and ground-truth fingerprints."]
    if set(expected) != set(package_ids):
        return ["Manifest package list does not match its fingerprint inventory."]

    issues = []
    for package_id in package_ids:
        package = data / package_id
        if not package.is_dir() or not (package / "ground_truth.json").is_file():
            issues.append(f"Benchmark package or ground truth is missing: {package_id}")
            continue
        digest = hashlib.sha256()
        pdfs = sorted(package.glob("*.pdf"))
        for pdf in pdfs:
            digest.update(pdf.name.encode())
            with pdf.open("rb") as source:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(block)
        actual = {
            "pdfs_sha256": digest.hexdigest(),
            "ground_truth_sha256": hashlib.sha256((package / "ground_truth.json").read_bytes()).hexdigest(),
        }
        if actual != expected[package_id]:
            issues.append(f"Package input fingerprint changed: {package_id}")

    library_fingerprint = manifest.get("contract_library_fingerprint")
    if not library_fingerprint:
        issues.append("Manifest is missing the contract-library fingerprint.")
    elif library_fingerprint != pipeline.contract_library_fingerprint(contracts.LIBRARY):
        issues.append("Contract-library fingerprint changed since the benchmark run.")
    return issues


def error_cause(run: dict, gt: dict) -> str | None:
    """First-pass cause attribution (§6.5 step 5); flagged runs are reviewed manually afterwards."""
    if predicted_flags(run) == set(gt["expected_flags"]) and run["recommendation"] is not None:
        return None
    if run["run_status"] != "finished":
        return "invalid output format" if run["invalid_tool_calls"] else "step limit / no answer"
    expected_docs = set(gt["fields"])
    if not expected_docs <= set(run["submitted_values"]):
        return "retrieval miss"
    fc, ft = score_fields(run, gt)
    if fc < ft:
        return "retrieval miss" if run["invalid_tool_calls"] == 0 else "wrong tool use"
    cc, ct = score_citation(run, gt)
    if ct and not cc:
        return "wrong clause"
    calc_c, calc_t = score_calculations(run, gt)
    if calc_c < calc_t:
        return "incorrect calculation"
    return "wrong tool use"


# ------------------------------------------------------------------ aggregation

def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def pct(c, t):
    return 100.0 * c / t if t else float("nan")


def evaluate(tag: str, data: Path, index: Path, mode: str = "research") -> dict:
    out = store.benchmark_directory(Path("results"), tag)
    without_signoff = store.decisions_without_signoff(out / "aod.sqlite", kind=store.BENCHMARK)
    runs = [json.loads(f.read_text()) for f in sorted((out / "audit").glob("*.json"))]
    runs = [r for r in runs if r.get("mode", "research") == mode]  # never mix research and assisted runs
    manifest_path = out / "manifest.json"
    run_manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    integrity_issues = dataset_integrity_issues(data, run_manifest) if run_manifest else [
        "Benchmark manifest is missing."
    ]
    ocr_reports = [r["ocr_metrics"] for r in runs if isinstance(r.get("ocr_metrics"), dict)]
    run_ocr_impacts = [ocr_impact(r) for r in runs]
    ocr_run_failures = sum(impact["affected"] for impact in run_ocr_impacts)
    ocr_retrieved_failures = sum(impact["retrieved_affected"] for impact in run_ocr_impacts)
    ocr_retrieved_failed_pages = sum(impact["retrieved_failed_pages"] for impact in run_ocr_impacts)
    ocr_run_missing = len(runs) - len(ocr_reports)
    ocr_dataset = run_manifest.get("ocr")
    if not isinstance(ocr_dataset, dict):
        ocr_dataset = merge_ocr_reports(ocr_reports)
        affected_packages = {
            package_id
            for source in ocr_dataset["documents"]
            if any(page["ocr_status"] in {"failed", "skipped"} for page in source["pages"])
            for package_id in source.get("affected_package_ids", [])
        }
        ocr_dataset["potentially_affected_package_ids"] = sorted(affected_packages)
        ocr_dataset["potentially_affected_packages"] = len(affected_packages)
    threshold = run_manifest.get("ocr_evidence_loss_threshold_percent", 0.0)
    expected_status = run_manifest.get("benchmark_status")
    expected_verifications = run_manifest.get("expected_verifications")
    sensitivity_path = out / "ocr_sensitivity.json"
    sensitivity = json.loads(sensitivity_path.read_text()) if sensitivity_path.exists() else {}
    required_sensitivity_pairs = ocr_sensitivity_pairs(ocr_dataset, run_manifest.get("paths", []))
    completed_sensitivity_pairs = {
        (item.get("package_id"), item.get("path"))
        for item in sensitivity.get("comparisons", [])
    }
    expected_sensitivity_settings = {
        "model": run_manifest.get("model"),
        "run_options": run_manifest.get("run_options"),
        "think": run_manifest.get("think"),
        "max_steps": run_manifest.get("max_steps"),
    }
    sensitivity_issues = []
    if ocr_dataset.get("ocr_successful_pages", 0) and not required_sensitivity_pairs:
        sensitivity_issues.append("Successful OCR pages cannot be mapped to benchmark package/path pairs.")
    elif required_sensitivity_pairs and (
        sensitivity.get("status") != "complete"
        or completed_sensitivity_pairs != required_sensitivity_pairs
        or len(sensitivity.get("comparisons", [])) != len(required_sensitivity_pairs)
        or sensitivity.get("model_settings") != expected_sensitivity_settings
    ):
        sensitivity_issues.append(
            "Successful OCR pages require complete paired sensitivity results; run "
            f"`uv run python scripts/run_ocr_sensitivity.py --tag {tag}`."
        )
    verification_count_mismatch = (
        isinstance(expected_verifications, int) and expected_verifications != len(runs)
    )
    ocr_incomplete = (
        expected_status in {"incomplete", "preparing", "running"}
        or bool(run_manifest.get("benchmark_eligibility_issues"))
        or bool(integrity_issues)
        or bool(sensitivity_issues)
        or ocr_dataset.get("evidence_loss_percent", 0) > threshold
        or ocr_run_failures > 0
        or run_manifest.get("completed_verifications", 0) < run_manifest.get("expected_verifications", 0)
        or verification_count_mismatch
    )
    ocr_status = "incomplete" if ocr_incomplete else (
        "unverified" if expected_status != "complete" or ocr_run_missing or expected_verifications is None
        else expected_status
    )
    ocr_summary = {
        **ocr_dataset,
        "benchmark_status": ocr_status,
        "evidence_loss_threshold_percent": threshold,
        "ocr_failure_affected_verifications": ocr_run_failures,
        "ocr_failure_pages_retrieved": ocr_retrieved_failed_pages,
        "verifications_retrieving_ocr_failure_pages": ocr_retrieved_failures,
        "verifications_missing_ocr_metrics": ocr_run_missing,
        "potentially_affected_verifications": ocr_run_failures,
        "benchmark_status_reason": run_manifest.get("benchmark_status_reason"),
        "data_integrity_issues": integrity_issues,
        "sensitivity_issues": sensitivity_issues,
        "outcome_sensitivity": (
            f"Paired counterfactuals: {len(completed_sensitivity_pairs)}; recommendations changed in "
            f"{sensitivity.get('recommendations_changed', 0)} "
            f"({sensitivity.get('recommendation_sensitivity_percent', 0):.1f}%); retrieval changed in "
            f"{sensitivity.get('retrieval_changed_comparisons', 0)}; ground-truth correctness changed in "
            f"{sensitivity.get('correctness_changed_comparisons', 0)}."
            if required_sensitivity_pairs and not sensitivity_issues else
            "Not measured: successful OCR pages require paired successful-OCR versus failed-OCR reruns."
            if required_sensitivity_pairs or ocr_dataset.get("ocr_successful_pages", 0) else
            "Not applicable: no OCR-successful pages were present for a paired counterfactual."
        ),
    }
    gts = {p.name: json.loads((p / "ground_truth.json").read_text()) for p in data.iterdir() if p.is_dir()}
    by_path = defaultdict(list)
    for r in runs:
        by_path[r["retrieval_path"]].append(r)

    per_run_rows, summary = [], {}
    for path, rs in sorted(by_path.items()):
        agg = defaultdict(int)
        flag_counts = {f: [0, 0, 0] for f in FLAGS}
        by_case = defaultdict(lambda: [0, 0])
        causes = defaultdict(int)
        latencies, tokens, tool_calls = [], [], 0
        for r in rs:
            gt = gts[r["package_id"]]
            fc, ft = score_fields(r, gt)
            cc, ct = score_calculations(r, gt)
            ci, cit = score_citation(r, gt)
            pred, exp = predicted_flags(r), set(gt["expected_flags"])
            for f in FLAGS:
                flag_counts[f][0] += f in pred and f in exp
                flag_counts[f][1] += f in pred and f not in exp
                flag_counts[f][2] += f not in pred and f in exp
            correct_rec = r["recommendation"] is not None and pred == exp
            by_case[gt["case_type"]][0] += correct_rec
            by_case[gt["case_type"]][1] += 1
            cause = error_cause(r, gt)
            if cause:
                causes[cause] += 1
            agg["field_c"] += fc; agg["field_t"] += ft
            agg["calc_c"] += cc; agg["calc_t"] += ct
            agg["cite_c"] += ci; agg["cite_t"] += cit
            agg["rec_c"] += correct_rec
            agg["valid"] += r["recommendation"] is not None
            agg["step_limit"] += r["run_status"] == "step_limit"
            agg["evidence"] += evidence_complete(r, gt)
            agg["invalid_calls"] += r["invalid_tool_calls"]
            n_calls = sum(len(s["tool_calls"]) for s in r["steps"])
            tool_calls += n_calls
            latencies.append(r["seconds_total"])
            tokens.append(r["prompt_tokens_total"])
            ocr_run = ocr_impact(r)
            per_run_rows.append({
                "package_id": r["package_id"], "path": path, "run": r.get("run"), "case_type": gt["case_type"],
                "status": r["run_status"], "expected": gt["expected_recommendation"], "predicted": r["recommendation"],
                "correct": correct_rec, "field_em": f"{fc}/{ft}", "calc_em": f"{cc}/{ct}", "citation": f"{ci}/{cit}",
                "seconds": r["seconds_total"], "prompt_tokens": r["prompt_tokens_total"], "steps": len(r["steps"]),
                "tool_calls": n_calls, "invalid_tool_calls": r["invalid_tool_calls"], "cause": cause or "",
                "ocr_failed_pages": (r.get("ocr_metrics") or {}).get("ocr_failed_pages", 0),
                "ocr_skipped_pages": (r.get("ocr_metrics") or {}).get("ocr_skipped_pages", 0),
                "ocr_evidence_loss_percent": (r.get("ocr_metrics") or {}).get("evidence_loss_percent", 0.0),
                "ocr_affected": ocr_run["affected"],
                "ocr_failure_pages_retrieved": ocr_run["retrieved_failed_pages"],
            })
            agg["ocr_affected"] += ocr_run["affected"]
            agg["ocr_failure_pages_retrieved"] += ocr_run["retrieved_failed_pages"]
        n = len(rs)
        run_pkgs = {r["package_id"] for r in rs}
        builds = [json.loads(b.read_text()) for b in (index / path).glob("*/build.json") if b.parent.name in run_pkgs]
        contract_builds = [json.loads(b.read_text()) for b in (index / path / "contracts").glob("*/build.json")]
        micro = [sum(v[i] for v in flag_counts.values()) for i in range(3)]
        summary[path] = {
            "runs": n,
            "field_em": pct(agg["field_c"], agg["field_t"]),
            "calc_em": pct(agg["calc_c"], agg["calc_t"]),
            "citation_acc": pct(agg["cite_c"], agg["cite_t"]),
            "recommendation_acc": pct(agg["rec_c"], n),
            "flags": {f: prf(*v) for f, v in flag_counts.items()},
            "flag_micro": prf(*micro),
            "surcharge_f1": prf(*flag_counts["FLAGGED_SURCHARGE"])[2] * 100,
            "latency_median_s": statistics.median(latencies) if latencies else float("nan"),
            "prompt_tokens_mean": statistics.mean(tokens) if tokens else float("nan"),
            "tokens_per_correct_field": (sum(tokens) / agg["field_c"]) if agg["field_c"] else float("nan"),
            "valid_share": pct(agg["valid"], n),
            "invalid_tool_call_rate": pct(agg["invalid_calls"], tool_calls),
            "step_limit_share": pct(agg["step_limit"], n),
            "evidence_complete_share": pct(agg["evidence"], n),
            "ocr_affected_runs": agg["ocr_affected"],
            "ocr_failure_pages_retrieved": agg["ocr_failure_pages_retrieved"],
            "prep_build_s_total": sum(b["build_seconds"] for b in builds),
            "prep_extract_s_total": sum(b["extract_seconds"] for b in builds),
            "prep_storage_bytes": sum(b["storage_bytes"] for b in builds),
            # one-off per contract in the library, shared by all its packages
            "prep_contract_build_s": sum(b["build_seconds"] for b in contract_builds),
            "prep_contract_storage_bytes": sum(b["storage_bytes"] for b in contract_builds),
            "by_case": {k: pct(*v) for k, v in sorted(by_case.items())},
            "causes": dict(causes),
        }

    summary["_governance"] = {"decisions_without_signoff": without_signoff}
    summary["_routing"] = routing(summary)
    summary["_ocr"] = ocr_summary

    csv_fields = [
        "package_id", "path", "run", "case_type", "status", "expected", "predicted", "correct",
        "field_em", "calc_em", "citation", "seconds", "prompt_tokens", "steps", "tool_calls",
        "invalid_tool_calls", "cause", "ocr_failed_pages", "ocr_skipped_pages", "ocr_evidence_loss_percent",
        "ocr_affected", "ocr_failure_pages_retrieved",
    ]
    with open(out / "runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=csv_fields)
        w.writeheader()
        w.writerows(per_run_rows)
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    (out / "summary.md").write_text(render(tag, summary))
    (out / "ocr.json").write_text(json.dumps(ocr_summary, indent=1, default=str))
    return summary


def routing(summary: dict) -> dict:
    """§6.4: per source type, prefer the path ≥5 pp more accurate; otherwise the cheaper one (tokens, then latency)."""
    if not {"A", "B"} <= summary.keys():
        return {}
    a, b = summary["A"], summary["B"]
    groups = {"structured records (PO/GR/invoice)": "field_em", "MSA clauses": "citation_acc"}
    out = {}
    for group, metric in groups.items():
        diff = a[metric] - b[metric]
        if abs(diff) >= ROUTING_MARGIN:
            out[group] = {"path": "A" if diff > 0 else "B", "reason": f"{metric} differs by {abs(diff):.1f} pp"}
        else:
            cheaper = min(("A", "B"), key=lambda p: (summary[p]["prompt_tokens_mean"], summary[p]["latency_median_s"]))
            out[group] = {"path": cheaper, "reason": f"{metric} within {ROUTING_MARGIN} pp ({abs(diff):.1f}); lower token use/latency"}
    return out


def render(tag: str, s: dict) -> str:
    paths = [p for p in ("A", "B") if p in s]
    row = lambda label, fn: f"| {label} | " + " | ".join(fn(s[p]) for p in paths) + " |"
    f1 = lambda v: f"{v:.1f}"
    ocr = s.get("_ocr", {})
    lines = [f"# Agent On Duty — results `{tag}`", "",
             f"**Benchmark status: {ocr.get('benchmark_status', 'unverified').upper()}**",
             "" if ocr.get("benchmark_status") == "complete" else
             "> OCR reliability is incomplete or unverified; do not treat these results as benchmark conclusions.",
             "",
             "## OCR Statistics", "",
             f"- Total documents processed: {ocr.get('total_documents_processed', 0)}",
             f"- Total PDF pages processed: {ocr.get('total_pdf_pages_processed', 0)}",
             f"- Pages Requiring OCR: {ocr.get('ocr_triggered_pages', 0)}",
             f"- OCR Success: {ocr.get('ocr_successful_pages', 0)}",
             f"- OCR Failures: {ocr.get('ocr_failed_pages', 0)}",
             f"- OCR Skipped: {ocr.get('ocr_skipped_pages', 0)}",
             f"- OCR Success Rate: {ocr.get('ocr_success_rate_percent', 100.0):.1f}%",
             f"- Blank pages detected: {ocr.get('blank_pages_detected', 0)}",
             f"- Image-only pages detected: {ocr.get('image_only_pages_detected', 0)}",
             f"- Evidence loss among OCR-required pages: {ocr.get('evidence_loss_percent', 0):.1f}%",
             f"- Documents affected by OCR failures: {ocr.get('documents_affected_by_ocr_failures', 0)}",
             f"- Potential Evidence Loss: {ocr.get('potentially_affected_packages', 0)} procurement package(s)",
             f"- Potential Benchmark Impact: {ocr.get('potentially_affected_verifications', 0)} verification results",
             f"- Failed OCR pages returned by retrieval: {ocr.get('ocr_failure_pages_retrieved', 0)}",
             f"- Verifications that retrieved failed OCR pages: "
             f"{ocr.get('verifications_retrieving_ocr_failure_pages', 0)}",
             f"- Evidence-loss threshold: {ocr.get('evidence_loss_threshold_percent', 0):.1f}%",
             f"- Status detail: {'; '.join(filter(None, [ocr.get('benchmark_status_reason'), *ocr.get('data_integrity_issues', []), *ocr.get('sensitivity_issues', [])])) or 'No OCR evidence loss or input-integrity issues detected.'}",
             f"- Outcome sensitivity: {ocr.get('outcome_sensitivity', 'not assessed')}",
             "",
             "| Metric | " + " | ".join(f"Path {p}" for p in paths) + " |", "|---|" + "---|" * len(paths),
             row("Runs", lambda x: str(x["runs"])),
             "| **1. Accuracy** |" + " |" * len(paths),
             row("Field EM %", lambda x: f1(x["field_em"])),
             row("Calculation EM %", lambda x: f1(x["calc_em"])),
             row("Clause citation correct %", lambda x: f1(x["citation_acc"])),
             row("Recommendation exactly correct %", lambda x: f1(x["recommendation_acc"])),
             row("Flag micro P / R / F1", lambda x: " / ".join(f"{v:.2f}" for v in x["flag_micro"])),
             *[row(f"{fl.removeprefix('FLAGGED_')} F1", lambda x, fl=fl: f"{x['flags'][fl][2]:.2f}") for fl in FLAGS],
             "| **2. Latency** |" + " |" * len(paths),
             row("Median seconds / verification", lambda x: f1(x["latency_median_s"])),
             "| **3. Tokens** |" + " |" * len(paths),
             row("Mean input tokens / verification", lambda x: f"{x['prompt_tokens_mean']:.0f}"),
             row("Input tokens / correct field", lambda x: f"{x['tokens_per_correct_field']:.0f}"),
             "| **4. Preparation** |" + " |" * len(paths),
             row("Build seconds (all packages, incl. extraction)", lambda x: f"{x['prep_build_s_total']:.1f}"),
             row("Storage KB", lambda x: f"{x['prep_storage_bytes'] / 1024:.0f}"),
             row("Contract library: one-off build seconds", lambda x: f"{x.get('prep_contract_build_s', 0):.1f}"),
             row("Contract library: storage KB", lambda x: f"{x.get('prep_contract_storage_bytes', 0) / 1024:.0f}"),
             "| **5. Reliability** |" + " |" * len(paths),
             row("Valid recommendation %", lambda x: f1(x["valid_share"])),
             row("Invalid tool-call rate %", lambda x: f1(x["invalid_tool_call_rate"])),
             row("Step limit reached %", lambda x: f1(x["step_limit_share"])),
             row("Evidence complete %", lambda x: f1(x["evidence_complete_share"])),
             "", f"Decisions recorded without manager sign-off: **{s['_governance']['decisions_without_signoff']}** (expected 0)",
             "", "Engineering hours: take from the sprint log.", "",
             "## Correct recommendation by case type (%)", "",
             "| Case | " + " | ".join(f"Path {p}" for p in paths) + " |", "|---|" + "---|" * len(paths)]
    for case in sorted({c for p in paths for c in s[p]["by_case"]}):
        lines.append(f"| {case} | " + " | ".join(f1(s[p]["by_case"].get(case, float('nan'))) for p in paths) + " |")
    lines += ["", "## Error causes (first pass)", ""]
    for p in paths:
        lines.append(f"- Path {p}: " + (", ".join(f"{k}: {v}" for k, v in sorted(s[p]["causes"].items())) or "none"))
    if s["_routing"]:
        lines += ["", "## Retrieval-path assignment (SQ3, §6.4)", ""]
        lines += [f"- **{g}** → Path {r['path']} ({r['reason']})" for g, r in s["_routing"].items()]
    lines += ["", "_Small corpus — descriptive only, no significance claims (§6.5)._"]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="bench1")
    ap.add_argument("--data", type=Path, default=Path("data/packages"))
    ap.add_argument("--index", type=Path, default=Path("data/index"))
    ap.add_argument("--assisted", action="store_true",
                    help="score assisted-mode runs (documents pre-submitted from extraction) instead of research runs")
    args = ap.parse_args()
    try:
        evaluate(args.tag, args.data, args.index, "assisted" if args.assisted else "research")
    except store.DatabaseIdentityError as exc:
        ap.error(str(exc))
    print((store.benchmark_directory(Path("results"), args.tag) / "summary.md").read_text())
