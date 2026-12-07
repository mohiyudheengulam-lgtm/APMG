# Agent on Duty — A34 reproducible evaluation scenarios

Design baseline: `02f8e15da804b5f44d3826b36ca36ba38dd26301` on `feature/sara/post-approval-actions`. Sara approved EV01–EV12. The scenarios use existing synthetic fixtures and scripted human actions. Expected criteria remain below alongside the recorded A35 outcomes.

## Historical implementation evidence

M1 supplies the pinned baseline and human decision policy. M2 supplies local ledger, confirmation, role, retry and concurrency evidence. M3 supplies PDF, exact-version approval, email export and dispatch evidence. M4 supplies durable status and history evidence. The [A26 acceptance map](agent_on_duty_progress.md#2026-12-07--a26-and-m4-exit-verification) records **192 backend tests passed in 178.29 s**, exit 0 with the existing Starlette TestClient deprecation warning, and six connected Chrome checkpoints passed. Those runs were on `e264d85b96f75d0fc24ec65a8df6bdc1370ae354` with A21–A25 worktree changes before the publication checkpoint. The A25 frontend checks were reused after a source-hash match. These are historical M1–M4 results. See the [progress log](agent_on_duty_progress.md) for the execution context and [business workflow](agent_on_duty_business_workflow.md) for the expected transitions.

## Common A35 evaluation record

| Field | Record for each scenario |
| --- | --- |
| Identity | Scenario ID, execution time in UTC, exact tested commit and branch, worktree status and relevant local source differences |
| Environment | OS, Python and relevant installed versions (pytest, FastAPI/Starlette/httpx, SQLite, PyMuPDF). For browser checks, add browser, Node, frontend build and fixture provenance |
| Inputs and hashes | Full pytest node IDs, including parameter variants, fixed values below and SHA-256 of fixture-defining test sources and actual input files, if present. For a generated input snapshot, identify the serialization and hash the exact captured bytes. Record **NOT APPLICABLE** for absent file inputs. IDs, clocks, paths and contemporaneous artifact hashes are runtime values. Compare their bindings and within-run byte equality |
| Retrieval path | **NOT APPLICABLE** for EV01–EV12. The saved synthetic path `B` is fixture metadata. For an integrated benchmark record actual Path A (RAG) or Path B (OKF) |
| Effective mode | **NOT APPLICABLE** for EV01–EV12. For an integrated benchmark record the effective verification mode from the run, including any fallback |
| Execution and evidence | Exact command, exit code, per-node results, evidence references and any retained hashes or before/after record comparisons |
| Actual outcome | Verdict PASS, FAIL or BLOCKED, observed status, counts, errors and artifact/provenance checks. Initialize to **NOT RUN under A35** |
| Limitations | Fixture boundary, assertion-only evidence, environment deviations, unavailable evidence and simulation scope |

## A35 execution procedure

From the repository root in PowerShell, with the existing Windows project environment, define the following function. The scenario commands pass exact pytest node IDs to it. Tests construct isolated databases with `tmp_path` through `db` and `http`. Start each invocation with fresh fixture state. Retain the command, per-node output, assertion diagnostics and exit code. The listed assertions serve as evidence for values and comparisons that passing tests do not print. Attach any separately captured hashes or artifacts to the run record and identify their source. A scenario passes only when every required checkpoint below is evidenced. Report an unmet criterion as FAIL or missing execution evidence as BLOCKED, with the reason.

```powershell
function Invoke-Evaluation {
    .\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA @args
    Write-Output "pytest exit code: $LASTEXITCODE"
}
git rev-parse HEAD
git --no-optional-locks status --short --branch
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -B -c "from importlib.metadata import version; print([(p, version(p)) for p in ('pytest', 'fastapi', 'starlette', 'httpx', 'pymupdf')])"
.\.venv\Scripts\python.exe -B -c "import sqlite3; print(sqlite3.sqlite_version)"
Get-FileHash -Algorithm SHA256 -Path 'tests/test_post_decision_actions.py','tests/test_workflow_api.py','tests/test_workflow_status.py','tests/test_discrepancy_reports.py','tests/test_report_lifecycle.py','tests/test_report_approval.py','tests/test_report_revisions.py','tests/test_report_communication.py','tests/conftest.py'
```

Record Windows version separately (for example with `[Environment]::OSVersion.VersionString`). If running all scenario commands, the repeated lifecycle node rebuilds the same fixture in isolation. Alternatively, reference one complete lifecycle run from EV04 and EV06–EV09. Parameterized selectors intentionally run every variant. The full backend regression at A35 can use `Invoke-Evaluation` with no arguments. Record it separately from the scenario verdicts.

### Shared fixed inputs

- `tests/test_post_decision_actions.py` provides `db`, `save(db)`, `approve` and `confirm`. Default evidence is a finished synthetic verification of package `SYN`, fixture path `B`, with no findings. The flagged form adds `SURCHARGE`, amount `98.11` and `synthetic.pdf` page 1. Service confirmation uses `Supplier-A`, `Inv-001`, exact decimal `123.4700`, `EUR`, manager `Confirmer` and evidence `Confirmed against synthetic supplier invoice`. The usual service decision actor is manager `Reviewer`.
- `tests/test_workflow_api.py` provides `http`, manager `Synthetic manager` and payment `Supplier A`, `Inv-1`, decimal text `102.3000`, `EUR`, evidence `Synthetic invoice page 1` and `confirmed=true`. The paired clean/flagged HTTP test uses the generated verification ID as the invoice number to keep the two identities distinct.
- `test_workstation_rejection_to_manual_dispatch` uses `save_report_evidence(db, fixture_recommendation(source="Receipt.pdf"))`. The source locator is `Receipt.pdf` page 12 with `Eintrag.pdf` page 2 and `Contrat.pdf` page 9 in the saved findings. The quantity finding has item `Łódź 001`, expected `0.0000`, actual `99.123456789012345678901234567890` and impact `0.00`. The surcharge item is `Part-` plus 160 Zs and impact `-5.1200`. The missing-document finding cites `SYN` page 1. The buyer is procurement reviewer `Synthetic buyer`; the recipient is `supplier+test@example.test`. Document labels are saved synthetic citations.

## EV01 — Clean invoice approval

Start with `save(db)` and the clean branch of the HTTP fixture. The manager approves using confirmed payment details. In the clean HTTP branch, the test reads `GET /api/workflows/{vid}` for the same verification immediately after the action completes and asserts the persisted status.

Pass with one `PAYMENT_AUTHORIZED` ledger row and one `AUTHORIZE_PAYMENT` action in `DONE` after one attempt, exact amount and saved confirmation provenance. Replaying the completed action returns the same output. Record `RESOLVED` for the clean submission. The status suite supplies supporting transition evidence via the confirmed recovery path. Retain the ledger/action linkage, attempt result and status evidence.

```powershell
Invoke-Evaluation tests/test_post_decision_actions.py::test_a09_clean_authorization_is_exact_and_idempotent tests/test_workflow_api.py::test_api_confirmed_flagged_and_clean tests/test_workflow_status.py::test_authorization_and_override_status_follow_durable_operations
```

**A35 result: PASS.** Clean approval recorded one local authorization and one completed action. The existing HTTP test read the saved workflow through `/api/workflows/{vid}` and asserted `RESOLVED` immediately after approval.

## EV02 — Flagged invoice approval

Use `save(db, flagged=True)`. The manager submits approval without justification, then uses `Reviewed synthetic finding` with the HTTP payment input. The service test uses `Accepted synthetic surcharge`, exercises a justified approval with no confirmation and uses a separate fresh flagged record for the confirmed case.

Pass if missing justification gives HTTP 409 with decision unset (or the service approval-comment error). Justification alone leaves the action FAILED and ledger empty. The fully confirmed case creates one authorization with exact `102.3000` over HTTP or `123.4700` in the service fixture. Retain response/rejection evidence, stored justification and ledger amount.

```powershell
Invoke-Evaluation tests/test_workflow_api.py::test_api_confirmed_flagged_and_clean tests/test_post_decision_actions.py::test_a09_flagged_approval_needs_justification_and_confirmed_payable_amount
```

**A35 result: PASS.** Missing justification was refused. Justification without confirmation left the service ledger empty. The confirmed cases stored the exact payable amount and service justification.

## EV03 — Missing or unreliable invoice data

Use a finished `save(db)` with no payment supplied. Use the existing blank supplier/currency/evidence, float amount, wrong role, mismatched verification and punctuation-only supplier variants. The manager records approval, observes the failed action, attempts retries without confirmation in the service fixture, then supplies first confirmation for the correct verification and retries. The HTTP fixture also attempts to replace `102.3000` with `110`.

Pass if malformed or mismatched confirmation produces validation or action failure and authorization count stays zero. Approval without confirmation leaves `PAYMENT_AUTHORIZATION_PENDING`; recording the first correct confirmation alone leaves the ledger empty. Retry authorizes the confirmed amount and yields `RESOLVED`. Replacement is refused with HTTP 409 and the original evidence/history stays. Retain the validation results, pre-confirmation ledger count, attempt sequence and final status/amount.

```powershell
Invoke-Evaluation tests/test_post_decision_actions.py::test_a09_confirmation_rejects_missing_or_unreliable_inputs tests/test_post_decision_actions.py::test_a09_invalid_confirmation_does_not_authorize tests/test_post_decision_actions.py::test_a11_missing_evidence_requires_separate_manager_confirmation tests/test_workflow_api.py::test_api_missing_confirmation_and_retry
```

**A35 result: PASS.** Invalid or mismatched confirmation failed. First valid confirmation and retry resolved the pending workflow at the exact amount, and replacement was refused.

## EV04 — Invoice rejection

Start the shared report lifecycle with an eligible verification and zero actions. `Synthetic manager` selects `REJECTED` with no payment input. Capture the checkpoint before report approval. The service variant injects `fail_block`, then removes it and retries only the block.

Pass with `PAYMENT_BLOCKED`, a completed draft action, one current unapproved v1 PDF whose bytes match its stored SHA-256, and `REPORT_AWAITING_APPROVAL`. The PDF retains the saved values and citations, shows unverified identity/missing data and omits the private note. The failed-block variant stays `REPORT_DRAFT_PENDING` and refuses approval or revision until block recovery. Retain the two action outcomes, PDF hash/text checks and transition evidence.

```powershell
Invoke-Evaluation tests/test_report_lifecycle.py::test_workstation_rejection_to_manual_dispatch tests/test_workflow_status.py::test_rejection_waits_for_both_actions_even_when_block_is_retried_last
```

**A35 result: PASS.** Rejection recorded the payment block and produced an unapproved v1 PDF, with the expected finding text, citations and hash. The checkpoint was `REPORT_AWAITING_APPROVAL`; the block-failure variant stayed pending until recovery.

## EV05 — Manager override

Use clean saved evidence. Submit `OVERRIDDEN` as `Synthetic manager` with reason `Review`. The service fixture uses reason `Internal review needed`; the status suite also injects a temporary hold-write failure under reason `Internal evidence needs review` and retries after removing it.

Pass with only `HOLD_PAYMENT` completed and one `PAYMENT_ON_HOLD` row with null amount and currency, `INTERNAL_REVIEW` persisted and a single transition to it. The status survives the injected failure and a second decision is refused. Retain the ledger outcome, reason and status/history evidence.

```powershell
Invoke-Evaluation 'tests/test_workflow_api.py::test_api_block_and_hold' tests/test_post_decision_actions.py::test_a09_block_and_hold_without_monetary_claims tests/test_workflow_status.py::test_authorization_and_override_status_follow_durable_operations
```

**A35 result: PASS.** Override recorded `PAYMENT_ON_HOLD` with null amount and currency, and `INTERNAL_REVIEW` persisted through the injected failure and retry. A second decision was refused.

## EV06 — Report revision

After EV04's v1 preview and exact-tuple approval in the lifecycle test, the manager requests revision with reason `Add the buyer's verified invoice identifier and supplier instructions`. The buyer proposes `SYN-INV-204` citing `Receipt.pdf` page 12 and `Please review the listed discrepancies.` The manager publishes the proposal, previews v2 and separately approves its exact ID/version/hash. The status suite also starts revision from an unapproved v1.

Pass if publication creates v2 with a different SHA-256, keeps v1 bytes and approval, preserves findings and payment block, and starts v2 unapproved in `REPORT_AWAITING_APPROVAL`. Stale v1 preview/sign-off and preapproval v2 export return 409. Fresh approval of v2 yields `REPORT_APPROVED_AWAITING_DISPATCH`. Retain both version/hash and approval records from the independent database reopen, protected text checks and transition evidence.

```powershell
Invoke-Evaluation tests/test_report_lifecycle.py::test_workstation_rejection_to_manual_dispatch tests/test_workflow_status.py::test_revision_edges_and_concurrent_dispatch_replay
```

**A35 result: PASS.** Publishing produced v2 with a different hash, preserved v1 and its approval, refused stale requests and required fresh approval of v2. Chrome repeated the revision and approval flow.

## EV07 — Supplier email export

Use the approved v2 from EV06. The buyer explicitly confirms `supplier+test@example.test`, exports a local draft bound to the approved tuple and downloads it using the returned export hash. Check this stage before dispatch. The status suite repeats export and compares the returned hash.

Pass if the downloaded .eml matches the canonical exported bytes and hash, carries `X-Unsent: 1`, has the fixed recipient and contains exactly one attachment whose bytes equal the approved v2 PDF. Dispatch is absent, status stays `REPORT_APPROVED_AWAITING_DISPATCH`, the export event has no new status and financial rows are unchanged. Retain the three byte/hash comparisons, message metadata and workflow/event evidence.

```powershell
Invoke-Evaluation tests/test_report_lifecycle.py::test_workstation_rejection_to_manual_dispatch tests/test_workflow_status.py::test_revision_edges_and_concurrent_dispatch_replay
```

**A35 result: PASS.** Exported and downloaded bytes matched the canonical draft. The decoded attachment matched the approved v2 PDF, there was no dispatch at export, and the workflow stayed `REPORT_APPROVED_AWAITING_DISPATCH`.

## EV08 — Separate dispatch confirmation

After EV07, the buyer sends a separate confirmation request with `confirmed=true`, the exact approved tuple, fixed recipient, recorded export hash and reference `Synthetic A20 attestation`. The test simulates the attestation without sending mail. The service fixture also submits two concurrent identical attestations.

Pass with one dispatch record bound to v2/hash, recipient and export, with buyer provenance and final `AWAITING_CORRECTED_INVOICE`. Preserve the seven lifecycle edges and prior report/approval and financial records on independent read. Identical replay adds zero transitions; post-dispatch revision returns 409. Retain workflow detail/history, the persisted dispatch row assertion and deduplication evidence.

```powershell
Invoke-Evaluation tests/test_report_lifecycle.py::test_workstation_rejection_to_manual_dispatch tests/test_workflow_status.py::test_revision_edges_and_concurrent_dispatch_replay
```

**A35 result: PASS.** The separate synthetic attestation persisted as `AWAITING_CORRECTED_INVOICE`. The final browser database contained one dispatch bound to v2 and the export hash, with all seven status transitions retained. Identical replay added no transition in the backend fixture.

## EV09 — Invalid role or transition

Use fresh `http` evidence. Submit decision, confirmation and retry as procurement reviewer `Buyer`, then with missing role or reviewer, a blank reviewer, or unknown role. The service case attempts direct `RESOLVED`, an event with actor and reason `Forged`, event replacement and a second decision against a saved approval. The lifecycle also attempts terminal correction, reopening, authorization replacement and another decision after dispatch.

Pass with 403 for procurement, 422 for malformed identity, and no new decision in the fresh verification. The database refuses arbitrary status, forged transition and event replacement and retains the original event. Terminal routes return 404, a second decision returns 409, and workflow detail/history stay equal to their saved snapshots. Retain response codes, database error assertions and before/after history comparisons.

```powershell
Invoke-Evaluation tests/test_workflow_api.py::test_api_permissions_apply_to_each_write tests/test_workflow_status.py::test_database_rejects_arbitrary_status_forged_transition_and_replacement tests/test_report_lifecycle.py::test_workstation_rejection_to_manual_dispatch
```

**A35 result: PASS.** Invalid role and identity inputs, forged transitions and post-dispatch mutations were refused. Protected decision, detail and history comparisons passed.

## EV10 — Action failure and retry

Use service sign-off by `Original manager` with shared confirmation. Inject `synthetic execution failure` on ledger write, remove the injection, then retry the original action as `Recovery manager` and replay. In the HTTP case write `broken trace` to the fixture audit JSON before approval, then recover the pending action after the 503. The report fixture publishes the existing deterministic draft before injecting a database failure at report-version or workflow-event storage and retries against the canonical file.

Pass if the signed decision and confirmed evidence survive, the failed or interrupted action is visible, and the same logical action succeeds after recovery. Recorded ledger failure plus retry gives two attempts, preserved failure and one ledger row; replay adds no output. Projection failure leaves a pending action and retry reaches `RESOLVED`. Report recovery adopts the matching canonical file without changing its bytes or modification time. The concurrent report retry check verifies one version and one PDF. Retain identities, attempts, decision snapshot and report byte/count comparisons.

```powershell
Invoke-Evaluation tests/test_post_decision_actions.py::test_a11_recovers_failed_attempt_with_original_evidence tests/test_workflow_api.py::test_api_projection_failure_recovers_committed_decision tests/test_discrepancy_reports.py::test_report_recovers_published_file_after_database_rollback tests/test_discrepancy_reports.py::test_concurrent_manager_retries_publish_one_version
```

**A35 result: PASS.** Recorded and interrupted failures preserved the decision. Retrying recovered the same authorization action, and a report retry reused its canonical bytes. The concurrent report fixture produced one PDF/version.

## EV11 — Duplicate authorization and concurrency

Use `db` with the shared payment confirmation. Two managers retry the same action or two separate signed actions for the same invoice using a two-thread barrier. Also authorize `Supplier-A` / `Inv-001` first, then try `Supplier A` / `INV001` for `900.12 USD` in another verification. The status suite submits two concurrent decisions on the same verification once its injected event failure is removed.

Pass with one ledger row in every duplicate case. Same-action retries return the same result with one execution event. Separate actions for the same invoice yield one DONE and one FAILED conflict, with one attempt each. The normalized identity collision preserves the first authorization. Concurrent decisions commit one decision edge and return `already reviewed` for the other. Retain per-thread outcomes, action/ledger IDs and event counts. Worker ordering may vary.

```powershell
Invoke-Evaluation tests/test_post_decision_actions.py::test_a11_concurrent_retries tests/test_post_decision_actions.py::test_a09_conflicting_cross_verification_authorization_fails_closed tests/test_workflow_status.py::test_decision_rolls_back_if_event_is_ignored_then_concurrent_requests_commit_once
```

**A35 result: PASS.** Concurrent same-action requests shared one result. Same-invoice retries and normalized duplicate identity produced one authorization, and concurrent decision requests committed once.

## EV12 — Legacy compatibility and benchmark isolation

Use the pre-M4 database reconstructed by the migration test from eight synthetic records. It includes a historic `REJECTED` by `Historical manager`, a completed dispatch and an early approval whose block is restored to pending. Reopen concurrently, inspect saved states and history, recover the early block, then publish and separately approve a revision. For isolation, use the synthetic `benchmark` API DB and the `bench`/manifest-marked `app` schema fixtures. Attempt decision, confirmation and retry as `Synthetic manager` in benchmark scope.

Pass if historical decisions, audit bytes and prior events are preserved, legacy transition fields remain null and no downstream actions are invented for the historical decision. Verify the migration status map, retained index and clean FK check. The early approval remains communication-ineligible until fresh approval after block recovery and publication. Benchmark workflow operations return 403 with byte-identical database content, and the benchmark schema has neither workflow status nor workflow events. Legacy benchmark review is still exercised by the existing schema test. Retain the migration comparisons, statuses, response codes and database isolation assertions.

```powershell
Invoke-Evaluation tests/test_workflow_status.py::test_migration_seeds_only_evidenced_states_without_rewriting_history tests/test_workflow_status.py::test_benchmark_database_remains_outside_workflow_status_migration tests/test_workflow_api.py::test_api_benchmark_and_failed_verification
```

**A35 result: PASS.** The migration retained audit bytes, history and legacy decisions. The early approval remained ineligible until fresh post-revision approval. Benchmark workflow writes were refused with byte equality and schema isolation checks passing.

## Coverage limits and deferred work

- The fixed inputs are saved recommendations, payment payloads and synthetic audit/database records. EV03 checks validation, missing confirmation and retry. Source PDF extraction/OCR and independent validation of a human's factual assertions against source documents are outside that fixture.
- The backend lifecycle exercises HTTP and read-only database reopen. A35 also ran the headless Chrome lifecycle and demo using the recovered runner and hash-matched build. Those scripts and outputs are local temporary artifacts.
- EV07/EV08 cover draft bytes and synthetic attestation. External sending, delivery, recipient replacement and resending are outside the evidence. EV09 uses self-declared roles. EV11 checks controlled SQLite thread races and recorded identity normalization. Those fixtures give no claim about authenticated identities, arbitrary invoice aliases or sustained concurrency.
- EV12 covers a synthetic pre-M4 migration and benchmark write guards. Integrated RAG/OKF benchmarking is separate team work. Use agreed main after Area 5 and Navya OCR integration for the benchmark baseline, and the post-approval merge for the demo baseline. Record the frozen commit, environment, hashes of package and contract inputs, actual retrieval path and effective mode per run, actual outcomes and limitations. Keep the model, prompt, tools, settings and inputs fixed across paths, with the project benchmark convention `qwen3:1.7b` and `bench1`. EV12 does not establish benchmark performance, retrieval quality or integrated compatibility.
- **DEFERRED — corrected invoice scenarios (A27–A33).** EV08 stops at awaiting correction. EV09 checks that correction and reopening controls are unavailable.
- **DEFERRED — workflow KPI measurement (A36).** Per-scenario checks are acceptance evidence. Historical test duration is a test-run observation.

## A35 execution evidence — 2026-12-07

**Snapshot.** `feature/sara/post-approval-actions` at `02f8e15da804b5f44d3826b36ca36ba38dd26301` with an uncommitted four-line change in `tests/test_workflow_api.py`. The existing `test_api_confirmed_flagged_and_clean` now reads the persisted status of the clean HTTP case and checks HTTP 200 and `RESOLVED`. No test was added. The pre-existing `communication.py` status entry had zero content diff against HEAD. The A34 documentation and untracked local instructions were already in the worktree.

**Environment.** Windows 11 build 26300, Python 3.12.10, SQLite 3.49.1, pytest 9.2.0, FastAPI 0.162.0, Starlette 1.10.0, httpx 0.28.1, Pydantic 2.14.2, PyMuPDF 1.28.2, Uvicorn 0.54.0, Node 26.13.1, Next.js 16.3.0 and Chrome 158.0.8127.89. Retrieval path and effective mode are **NOT APPLICABLE** for all EV01–EV12 cases and the connected browser/demo. The tests seed saved recommendations and the browser uses local synthetic PDFs and artifacts.

**Backend.** Started at 18:32:27 UTC. One full regression finished with **192 passed, 1 warning in 162.06 s**, exit 0. The warning was the existing Starlette TestClient deprecation about httpx. The `-rA` output contains passes for all **25 approved selectors**, covering **38 concrete pytest cases** with parameter variants counted once. Scenario verdicts above reuse this run. The temporary root is `%TEMP%/aod-a35-cd0a1bfce162444287a638c3d35df1ca`, with the complete node list in `backend.log`.

```powershell
$run = Join-Path $env:TEMP 'aod-a35-cd0a1bfce162444287a638c3d35df1ca'
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA --basetemp (Join-Path $run 'pytest') 2>&1 |
    Tee-Object -FilePath (Join-Path $run 'backend.log')
```

Use a new empty run root when repeating the command. The source hashes below identify the fixture definitions and scripted inputs. The workflow test source labels reference saved data. For backend tests without file inputs, the input-file hash field is **NOT APPLICABLE**.

| Backend fixture source | SHA-256 |
| --- | --- |
| `test_post_decision_actions.py` | `d5d8a3ea34972e87cebcb0544e0f77ca3ecb3350b4b7429ef6060a7f2e1ceacd` |
| `test_workflow_api.py` | `323e7bf2d9426f3caeb1eb7503b3e8f80a4f3562544e495d5dbdfc743432ac6a` |
| `test_workflow_status.py` | `7380014b4c0b9cc9ab3ba3ae2e6e972eec68cf815cde67f528b27404dd32f14e` |
| `test_discrepancy_reports.py` | `7f34b0564a962f48c589a0f111bb8d82ced9e19531f7ca0130e7ee61789fad66` |
| `test_report_lifecycle.py` | `44bf4ff56c9aa42afee49c8e47094964ff9b6b59354557689aef8c41d751ba4e` |
| `test_report_approval.py` | `8ee2c03fb395903601dab12cce2ce9a079f2d5230a5f519d701263a8a21061c5` |
| `test_report_revisions.py` | `5a57794ade05deaf5e145a21d06cebe5927da893060961069cc3640a40b900a8` |
| `test_report_communication.py` | `21535b1fa5e044cd19e618304768043882170e20eec3e66a160dc7c52603ee83` |
| `conftest.py` | `d1a0e2aca9bdeb5d5fc60714e5a1460e2a118311014cd107c1527e316442c959` |

### Connected browser and local demo

The separate temporary A26 copy was unavailable. The original A25 `browser-final` runner and static export that A26 reused were recovered from `%TEMP%/aod-m4-batch2-5311a75796b9443e8257a966cba21171`. The three runner files were copied byte-for-byte into a fresh browser fixture directory. All 32 files in frontend `src`, `public` and the six build/tool configuration and dependency files matched the build copy by SHA-256. The dependency junction's source lock also matched the repository lock, and all 397 entries in the installed npm lock matched the repository lock's version, integrity and resolved fields. Lint, TypeScript and static webpack build results are historical A25 evidence. The connected run below is new A35 evidence using that hash-matched static export.

Started at 18:33:46 UTC. **Six Chrome checkpoints passed, exit 0.** Chrome showed workflow filtering and failures, recovered a lost rejection response and displayed the payment block, previewed and approved v1, published a procurement proposal and separately approved v2, confirmed a recipient and downloaded the unsent draft, then recovered a lost dispatch response and verified persistence across reload. This run served as the connected synthetic demo. A supplemental read-only SQLite/artifact check verified two stored approval/hash bindings, the exact MIME attachment, one dispatch and all seven status transitions. The first supplemental query matched both export and dispatch because both have output references. Filtering by the export event type corrected the evidence query. The browser run required no rerun.

```powershell
$repo = (Get-Location).Path
$base = Join-Path $env:TEMP 'aod-m4-batch2-5311a75796b9443e8257a966cba21171'
$web = Join-Path $base 'web'
$smoke = Join-Path $run 'browser'
# For a repeat, copy fixture.py, run.mjs and smoke.mjs from browser-final into a fresh $smoke.
node (Join-Path $smoke 'run.mjs') $smoke $repo $web 2>&1 |
    Tee-Object -FilePath (Join-Path $run 'browser.log')
.\.venv\Scripts\python.exe -B (Join-Path $run 'check_demo_artifacts.py') $smoke
```

The runner, read-only checker, logs, build manifests and local demo artifacts remain in the temporary run directory. The checker reads the lifecycle ID from `browser/fixture.json`, compares the SQLite report hashes and approval tuples with local PDF bytes, compares the downloaded .eml with the canonical export, parses the MIME attachment and checks the final dispatch and ordered status transitions. These observed hashes identify this run. Generated IDs and output bytes can differ in a new run.

| Browser input or evidence | SHA-256 |
| --- | --- |
| `fixture.py` | `f87a084b4cb27caf5c2e5d9c9df27605252f8a5ec8a4accdbacc677fe933157d` |
| `run.mjs` | `a150fb529d2609340fac2c8333251f02d114ec2a24fe34f7f23ecc3ffde71e2f` |
| `smoke.mjs` | `ac9f367434e449f79398dd049da7ec2b62b1153589f18981c0f821d433aa286f` |
| `frontend-inputs.sha256` | `8fff2f393cfd45eef63c154b2ab82cb6c0216da549b05595ed9147925eab2290` |
| `static-output.sha256` | `3770852e9b3b4254532947f452ce6ae58412de1ef93eb50b975bd9cd1788059d` |
| `web/package-lock.json` | `96f26258c8c4828380102d5a3eda0a4119d581a5ecefc943ddfdbe909f69e4fb` |
| npm installed lock | `f234273e761ab13db12486bd758d0cb8e9261de92086237abbe6b9acfe7f9151` |
| `Receipt.pdf` | `d0ba0bbd63798fb94568d1154ca0e3fcd4ec06a5a2b2d80c9797ad91dc54962c` |
| `Eintrag.pdf` | `fd40a6338034f85165b36364b2b5d1ea128d9b747949662d44a8d30046a66fe0` |
| `Contrat.pdf` | `f7b11beb300ca2a4e00fe82fed9b037179b19d093292def9df6f5152887b67f7` |
| v1 report PDF | `27990947224ed2dff67da14ab3229b2d66a3e9c2207dcca41893d150f194fe59` |
| v2 report PDF and decoded attachment | `d2ebdf34384b56174b259e388e36c3c959011ef24f35a29398f6f7e386343adb` |
| Canonical and downloaded .eml | `6257c12db8cccd12fa6aec190d6fdcb16610d3a2cc8f0c4c93e2fd30a75a0c88` |

**Separate integrated evaluation — NOT RUN.** A35 verifies the individual local workflow. Live extraction, live Ollama, actual email sending and delivery, and integrated RAG/OKF compatibility were outside the execution scope. Corrected invoice processing and workflow KPI measurement remain **DEFERRED**.

## A38 Stream A — integrated validation (2026-12-07)

**Snapshot.** Local `feature/sara/post-approval-integration` at merge commit `a72f842cf2251ac845735364b7958e474ff9694a`, with first parent `92341f2c31bbc9ee8fb9c36cd3e95a9781b6ccb1` (confirmed main with PRs #8/#9) and second parent `f6b5eb001d2d8843bd88899b126d3d8e5892573a` (published individual candidate). The test snapshot also includes the unstaged synthetic `tests/test_post_approval_integration.py` (SHA-256 `270a143119bd037f3e3518c49f8dee49758aa900f364cd2e202c26a8a612975f`). Documentation was updated after validation. The team's 112-test main result and the earlier A35/A38 individual evidence are separate.

**Environment.** Windows 11 build 26300, Python 3.12.10, SQLite 3.49.1, pytest 9.2.0, FastAPI 0.162.0, Starlette 1.10.0, httpx 0.28.1, PyMuPDF 1.28.2, Pydantic 2.14.2, Uvicorn 0.54.0, Node 26.13.1, Next.js 16.3.0 and Chrome 158.0.8127.89. The original virtual environment supplied installed Python dependencies. `PYTHONPATH` directed imports to the isolated worktree, verified using the resolved `audit/store.py` path. Retrieval path and effective mode are **NOT APPLICABLE** to the seeded workflow, cross-component test and browser demo.

| Integrated check | Actual result |
| --- | --- |
| Full backend, including EV01–EV12 | **257 passed in 165.09 s, one warning**. One run covered all 25 approved selectors (38 concrete cases), migrations, decision and retry safety, report/communication lifecycle and duplicate guards. |
| Calculator-to-report with OCR audit | PASS within the full regression. Synthetic split invoice lines with an unpriced PO produce expected 8, actual 10 and unknown impact. Rejection persisted the payment block, both seeded OCR audit fields and the manager decision. The v1 preview hash matched and its PDF rendered both invoice page references and the receipt citation. |
| Benchmark write isolation | PASS within the full regression. The API guard rejected writes with an unchanged benchmark database. Both `bench` and manifest-marked `app` schema fixtures stayed outside workflow migration. |
| Locked npm install | PASS, 35.35 s. Offline cache installed 397 locked packages. Existing ESLint deprecation and resolver install-script coverage notices. |
| Frontend lint / TypeScript | PASS, 10.39 s / 3.93 s. |
| Fresh static build | PASS, 35.78 s. |
| Durable Chrome demo | PASS, six checkpoints, 6.89 s. Clean approval, rejection/revision, exact approved attachment and separate dispatch with persisted history. |

The backend, frontend and Chrome checks exited 0. The loopback server was stopped after Chrome finished. The backend reported the existing Starlette TestClient deprecation warning about httpx. The merge and worktree setup emitted a message about the pre-existing `packed-refs.lock` and completed successfully. The lock remained unchanged.

Reproduction from PowerShell, with `$original` set to the original checkout and `$wt` to the integration worktree. Use a fresh run directory. The actual evidence root is `%TEMP%/aod-a38-integrated-f6b5eb0`, with `backend.log`, `frontend-times.log`, `browser.log` and `browser-times.log`.

```powershell
$run = Join-Path $env:TEMP ('aod-a38-validation-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $run | Out-Null
$py = Join-Path $original '.venv/Scripts/python.exe'
Set-Location $wt
$env:PYTHONPATH = Join-Path $wt 'src'
$env:AOD_HOME = Join-Path $run 'backend-home'
& $py -B -m pytest -p no:cacheprovider -rA --basetemp (Join-Path $run 'pytest')
Push-Location web
npm.cmd ci --offline --no-audit --no-fund
$env:NEXT_TELEMETRY_DISABLED = '1'
$env:AOD_EXPORT = '1'
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit --incremental false
npm.cmd run build -- --webpack
Pop-Location
# Stop with Ctrl+C after the second-terminal browser check.
& $py -B scripts/post_approval_demo/serve.py --run-dir (Join-Path $run 'demo') --web-out (Join-Path $wt 'web/out')
# Second terminal, from $wt, with $run set to the same directory:
node scripts/post_approval_demo/check.mjs (Join-Path $run 'demo')
```

**Compatibility and limits.** The combined store retains the workstation-only migration and atomic workflow writes. Its only content changes from the individual candidate are `ocr_metrics` and `retrieved_evidence` in JSON serialization. Calculation, extraction, retrieval and benchmark runner match merged main. Benchmark write isolation is a synthetic assertion. No live comparative benchmark, live OCR/LLM run, actual payment or external dispatch was performed. The team still needs to confirm how finished runs with OCR warnings should be handled operationally. Corrected invoice processing, workflow KPIs and the preserved extraction/citation series remain outside Stream A. A38 remains IN_PROGRESS pending final PR readiness approval.
