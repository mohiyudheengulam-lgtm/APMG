# Benchmark Validation and OCR Safeguards

## Regression tests

Run the focused checks from the repository root:

| Test file / command | Purpose | Failure scenario covered | Expected result |
|---|---|---|---|
| `tests/test_path_b_retrieval.py`<br>`uv run pytest tests/test_path_b_retrieval.py -v` | Verify cached OKF reads, cache invalidation, OCR metadata preservation, and stale-concept cleanup. | Re-reading a concept parses it repeatedly; changed content remains stale; OCR status is lost; deleted clauses remain in a rebuilt bundle. | One file read per unchanged concept; changed metadata is reloaded; page OCR provenance survives; obsolete concept files are removed. |
| `tests/test_ocr_failure_handling.py`<br>`uv run pytest tests/test_ocr_failure_handling.py -v` | Verify Tesseract success, failure, missing-executable handling, and blank-page detection. | Tesseract is absent, exits non-zero, or a page is blank. | OCR outcomes are explicit (`success`, `failed`, `skipped`, `not_required`); failures are measurable; blank pages do not trigger OCR. |
| `tests/test_extraction.py tests/test_path_b.py`<br>`uv run pytest tests/test_extraction.py tests/test_path_b.py -v` | Verify extracted fields, page citations, OKF source metadata, and OCR page metadata. | A document page is misread, page numbers are changed, or extraction metadata is dropped during concept generation. | Ground-truth fields and page references match; frontmatter retains source and page-level provenance. |
| `tests/test_benchmark_validation.py`<br>`uv run pytest tests/test_benchmark_validation.py -v` | Verify dataset selection, ground-truth validation, OCR aggregation, paired sensitivity, input fingerprints, resume integrity, and report exports. | Changed ground truth is scored against stale audit results, a run with different model settings is silently reused, or OCR loss changes retrieval/outcomes without measurement. | Changed inputs make evaluation incomplete; inconsistent audit records are rejected before resuming; counterfactual results quantify retrieval, recommendation, and correctness changes. |
| `tests/test_okf_bundle_generation.py`<br>`uv run pytest tests/test_okf_bundle_generation.py -v` | Verify end-to-end OKF generation and input-fingerprint caching. | Package files or source metadata are omitted; unchanged sources are needlessly re-extracted. | The bundle is navigable with source metadata and OCR metrics; unchanged inputs reuse the cached bundle. |
| `tests/test_agent.py::test_research_mode_finds_all_flags_and_compacts tests/test_agent.py::test_ocr_failure_is_visible_on_verification_record`<br>`uv run pytest tests/test_agent.py::test_research_mode_finds_all_flags_and_compacts tests/test_agent.py::test_ocr_failure_is_visible_on_verification_record -v` | Verify a procurement outcome and that OCR loss reaches the verification audit. | Correct evidence yields a wrong recommendation, or OCR loss is hidden from the run record. | The scripted end-to-end outcome matches ground truth; OCR-failed runs carry page metrics and an explicit warning. |

Run all regressions with:

```bash
uv run pytest
```

## OCR measurement and interpretation

OCR outcomes are stored per page in extraction data, OKF frontmatter, build metadata, verification audit JSON, and benchmark exports. `ocr.json`, `manifest.json`, `summary.json`, `summary.md`, and `runs.csv` include the relevant aggregate metrics. The corpus inventory counts each package PDF once and each shared library contract once; the run-level audit records each verification's OCR exposure.

`Pages Requiring OCR` counts pages without a text layer that contain page content. Pages with no text, image, or drawing are counted as blank and do not require OCR. OCR evidence loss is `(failed + skipped) / pages requiring OCR × 100`; an OCR attempt that returns no readable text is a failure. A missing Tesseract executable is reported as skipped, not as success.

**Threshold: 0.0% OCR evidence loss.** Any failed or skipped OCR page makes the benchmark `incomplete`. This is intentionally stricter than a percentage tolerance: a missed invoice line or MSA clause can change a procurement flag, and a small overall rate can conceal loss in a critical document. Runs may finish for diagnosis, but their results must not be presented as benchmark conclusions. Interrupted runs and runs missing OCR audit metrics are also marked incomplete or unverified.

`Potential Benchmark Impact` counts verification runs whose inputs contain OCR-failed or skipped pages. The report separately counts failed pages actually returned by the retrieval tool. These are conservative impact indicators, not proof that the recommendation changed. When OCR succeeds on any scanned page, run the paired counterfactual command below before evaluation. It reruns each affected package/path with the same model settings after forcing only OCR-required pages to fail, then reports retrieval, recommendation, and ground-truth correctness changes. Any successful OCR page lacking a complete paired report keeps the benchmark incomplete. If there are no OCR-successful pages, there is no recovery baseline to compare; the report marks sensitivity not applicable and does not establish OCR accuracy on scanned documents.

Evaluation re-hashes the manifest's PDFs and ground-truth files and checks the contract-library fingerprint before scoring. Changed or missing inputs are listed in `summary.md` and `ocr.json`, and prevent a complete status. When resuming a tag, every matching audit record must also match the tag, model settings, OCR metrics, and retrieved-evidence provenance; otherwise the runner stops and requires a new tag.

## Clean-environment pre-submission commands

From the repository root:

```bash
uv sync
uv run python scripts/dataset_generator.py
uv run pytest
```

Install Tesseract before evaluating scanned PDFs (`brew install tesseract` on macOS, or `sudo apt-get install tesseract-ocr` on Debian/Ubuntu). Then start Ollama and install the fixed models:

```bash
ollama pull qwen3:1.7b
ollama pull nomic-embed-text
export OLLAMA_NUM_PARALLEL=1 OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0
uv run python scripts/speed_check.py
uv run python scripts/okf_bundle_converter.py --packages data/packages --index-root data/index
uv run python scripts/run_benchmark.py --tag bench1 --runs 3
uv run python scripts/run_ocr_sensitivity.py --tag bench1
uv run python scripts/evaluate.py --tag bench1
```

Review `results/bench1/manifest.json`, `results/bench1/ocr.json`, and `results/bench1/summary.md`. A result is benchmark-ready only when the manifest says `complete`, all expected verification runs are present, OCR evidence loss is 0.0%, all audit records carry OCR metrics, and the required benchmark settings are recorded. The fixed model, `OLLAMA_NUM_PARALLEL=1`, generated dataset, `bench1` tag, and a clean committed source revision are required. The manifest records package/ground-truth hashes, contract-library fingerprints, model/runtime settings, hardware, software, and source revision; reusing a tag with different settings or inputs is rejected.
