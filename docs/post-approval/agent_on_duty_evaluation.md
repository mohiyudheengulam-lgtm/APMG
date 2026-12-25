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

**Compatibility and limits.** The combined store retains the workstation-only migration and atomic workflow writes. Its only content changes from the individual candidate are `ocr_metrics` and `retrieved_evidence` in JSON serialization. Calculation, extraction, retrieval and benchmark runner match merged main. Benchmark write isolation is a synthetic assertion. No live comparative benchmark, live OCR/LLM run, actual payment or external dispatch was performed. At this historical checkpoint the finished-run OCR policy was still open. See Batch 4B for the implemented policy. Corrected invoice processing, workflow KPIs and the preserved extraction/citation series remain outside Stream A. A38 remains IN_PROGRESS pending final PR readiness approval.

## A38 review remediation — Batch 1

**Baseline and environment.** Windows NT 10.0.26300.0, Python 3.12.10, SQLite 3.49.1, pytest 9.2.0, FastAPI 0.162.0, Starlette 1.10.0, httpx 0.28.1, PyMuPDF 1.28.2, Node 26.13.1, Next.js 16.3.0 and Chrome 158.0.8127.89. The temporary integration worktree started at 8c73132096789ede725bcb2b987dc1a22e244993 with only the unstaged PR publication entry. This section records local synthetic Batch 1 checks separately from the older individual, integrated and teammate runs.

**Reproduction.** The baseline test below passed in 67.60 s, exit 0, with one pre-existing Starlette TestClient/httpx deprecation warning. Its assertions confirmed the pre-fix HTTP 503 after SQLite commit and the pending action's recovery through manual retry. Extracting the baseline _validate_label() from git show HEAD:src/agent_on_duty/audit/reports.py and running it against the three synthetic labels returned invalid evidence each time, exit 0. Inspection confirmed that the baseline frontend catch branch invoked the callback that navigates away from Approvals. No controlled baseline browser replay was run.

~~~powershell
$py = '<original-checkout>/.venv/Scripts/python.exe'
& $py -B -m pytest -p no:cacheprovider -q tests/test_workflow_api.py::test_api_projection_failure_recovers_committed_decision
~~~

**Backend regression scenarios.** The focused suite exercises missing, corrupt, incomplete and mismatched JSON on approval and rejection, authorization or block with report, persistence across reads, repair without changing saved evidence, duplicate refusal and an injected transaction rollback. Existing tests cover role and ownership, manual recovery, path and hash integrity, revision guards, rendering controls and unsupported glyphs. The new punctuation case extracts all three labels from both draft versions and checks their stored hashes.

~~~powershell
$env:PYTHONPATH = 'src'
& $py -B -m pytest -p no:cacheprovider -q tests/test_workflow_api.py tests/test_post_decision_actions.py tests/test_discrepancy_reports.py tests/test_report_revisions.py tests/test_report_approval.py tests/test_workflow_status.py
~~~

The first run produced 112 passes and three failures, exit 1. Two tests still expected a post-commit exception and the new revision test passed its entire proposal instead of the ID. After correction the next run produced 115 passes, one warning, in 123.51 s, exit 0. The next run added two incomplete JSON variants and a verification detail assertion and passed 117 cases in 110.86 s, exit 0. The final run also exercised restoration of UTF-8 evidence and passed all 117 cases with one existing Starlette TestClient/httpx deprecation warning in 130.17 s, exit 0.

**Browser and frontend scenarios.** From web, run the focused lint, type and build commands. Start the server from the worktree root in a fresh run directory and pass the same path to the Chrome harness. The fixture injects a real pre-commit SQLite failure for the synthetic failing reviewer. The harness elicits a real HTTP 409 by forwarding a flagged approval without its required comment. It also checks a normal authorization, one request from a double click, authoritative recovery after a lost response, and warning persistence on the destination and reload.

~~~powershell
Set-Location web
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit --incremental false
$env:AOD_EXPORT = '1'
npm.cmd run build -- --webpack
Set-Location ..
# First terminal, with $py and PYTHONPATH as above. Pick a fresh $run.
& $py -B scripts/post_approval_demo/serve.py --run-dir $run --web-out web/out --decision-checks
# Second terminal, with the same $run.
node scripts/post_approval_demo/check.mjs $run --decision-checks
~~~

Lint and TypeScript completed with exit 0 and no reported warnings. The first browser run passed normal authorization and exited 1 when Approvals lacked the manager role. The harness now explicitly selects the simulated manager after full-page navigation. The second run exited 1 after the browser loaded the stale export and navigated away on HTTP 409. The preceding build had omitted AOD_EXPORT, so it updated .next rather than web/out. The export command above includes the required environment variable. The first run with the fresh export passed normal authorization and both HTTP error checks. Its recovery assertion exited 1 because the selector used the wrong capitalization, even though the recovered-decision notice was visible. The selector now matches the displayed phrase. The full backend regression and six-checkpoint demo are reserved for later acceptance evidence.

The static export build with AOD_EXPORT=1 exited 0 with no reported warnings. The final focused Chrome run exited 0 with five passing checkpoints covering all six decision criteria. It verified normal authorization, HTTP 409 and genuine HTTP 503 with visible errors and no navigation, recovery from a dropped response with one POST from a double click, and a committed warning on the destination and after reload. The synthetic fixture root was %TEMP%/aod-a38-batch1-b7321b935dc14d4db18d450344474e61.

## A38 review remediation — Batch 2

**Baseline and environment.** Windows, the same Python environment and local Chrome harness as Batch 1. Starting commit 8c73132096789ede725bcb2b987dc1a22e244993 on feature/sara/post-approval-integration, with the 15 Batch 1 files unstaged. The fixtures are synthetic and local.

**Scenarios.** The API tests cover failed and step-limited runs with partial findings, approval refusal, mandatory reasons, procurement refusal, duplicate decisions, and authorized retries of blocked or held payments despite a damaged audit trace. Finished-run cases cover empty, missing, malformed, mismatched and absent recommendation data. They verify REJECTED, INTERNAL_REVIEW, one payment block and no supplier report. The shared renderer refuses empty draft and revision inputs. Migration checks preserve existing history and make undecided older records eligible for review. Existing selectors verify normal authorization, report lifecycle, report revision, duplicate protection, Batch 1 warnings and historical compatibility.

~~~powershell
$py = '<original-checkout>/.venv/Scripts/python.exe'
$env:PYTHONPATH = 'src'
& $py -B -m pytest -p no:cacheprovider -q tests/test_workflow_api.py tests/test_post_decision_actions.py tests/test_discrepancy_reports.py tests/test_report_revisions.py tests/test_report_approval.py tests/test_workflow_status.py tests/test_action_persistence.py tests/test_report_communication.py tests/test_post_approval_integration.py tests/test_report_lifecycle.py
Set-Location web
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit --incremental false
$env:AOD_EXPORT = '1'
npm.cmd run build -- --webpack
Set-Location ..
# Start the server and run Chrome in separate terminals with the same fresh $run.
& $py -B scripts/post_approval_demo/serve.py --run-dir $run --web-out web/out --decision-policy-checks
node scripts/post_approval_demo/check.mjs $run --decision-policy-checks
# Repeat with a second fresh $run to check Batch 1 interactions.
& $py -B scripts/post_approval_demo/serve.py --run-dir $run --web-out web/out --decision-checks
node scripts/post_approval_demo/check.mjs $run --decision-checks
~~~

Previously published historical report versions remain preserved. A legacy empty draft intent cannot render a new PDF or revision. Evidence labels that fail presentation validation on an otherwise eligible draft still surface the existing report action error. The full regression and full browser lifecycle remain reserved for final acceptance.

The first focused backend run exited 1 with 157 passes and one failure in 136.14 s. The revision citation test expected a report from an empty recommendation. Its revised synthetic fixture has an existing saved citation and puts the replacement package file outside that citation list.

Lint, TypeScript and the static export exited 0 with no reported warnings. Chrome passed four decision-policy checkpoints and five Batch 1 checkpoints, both exit 0. The fixture roots were %TEMP%/aod-a38-batch2-3d5ccdc5a142472f9d173af75fd5d05d for the policy and %TEMP%/aod-a38-batch2-3c4c35c9b3cc4017863e969f6ef4c2c8 for Batch 1 interactions.

The final focused backend run passed 161 tests in 131.72 s, exit 0. The only warning was the existing Starlette TestClient/httpx deprecation. It included the finished run without a recommendation and rejection of empty initial and revised PDFs.

## A38 review remediation — Batch 3

**Baseline and scope.** Windows, the same Python environment as Batches 1 and 2. Starting commit 8c73132096789ede725bcb2b987dc1a22e244993, with the confirmed 21 unstaged changes. All database inputs are disposable and synthetic. No real benchmark or full regression was launched.

**Scenarios.** Check explicit fresh initialization and reopening, legacy classification and record preservation, unknown SQLite application IDs, conflicting provenance and workflow schema, role and source gates, moved and renamed benchmark files, reserved tags and case collisions, orphaned benchmark resumes, and OCR metadata. Run the existing targeted action, report, workflow and benchmark-evaluation tests for Batch 1/2 compatibility.

~~~powershell
$py = '<original-checkout>/.venv/Scripts/python.exe'
$env:PYTHONPATH = 'src'
& $py -B -m pytest -p no:cacheprovider -q tests/test_database_identity.py tests/test_action_persistence.py tests/test_hitl.py tests/test_workflow_api.py tests/test_workflow_status.py tests/test_post_decision_actions.py tests/test_discrepancy_reports.py tests/test_report_approval.py tests/test_report_revisions.py tests/test_report_communication.py tests/test_post_approval_integration.py tests/test_report_lifecycle.py tests/test_benchmark_validation.py
# Start the server and run Chrome in separate terminals with the same fresh $run.
& $py -B scripts/post_approval_demo/serve.py --run-dir $run --web-out web/out --decision-policy-checks
node scripts/post_approval_demo/check.mjs $run --decision-policy-checks
~~~

The first compatibility run without the new identity-specific test file passed 176 cases in 131.85 s, exit 0, with one pre-existing Starlette TestClient/httpx deprecation warning. The browser check reuses the unchanged Batch 2 frontend export.

The first run with the identity-specific tests passed 193 cases in 172.08 s, exit 0, with the same warning. The next run added validation of the expected core schema before claiming a legacy store.

The focused Chrome policy check passed four checkpoints, exit 0. It verified ordinary authorization, rejection of a failed verification, override of a step-limited verification, and the block-only outcome for a finished run without findings. The disposable fixture was %TEMP%/aod-a38-batch3-91c7f2c006f444429a34f54d65a254ce.

The final targeted run passed 194 tests in 132.55 s, exit 0. The only warning was the existing Starlette TestClient/httpx deprecation. It included the legacy wrong-schema rejection and all Batch 1/2 compatibility selectors above.

## A38 review remediation — Batch 4 final integration validation

**Snapshot.** Temporary integration worktree on feature/sara/post-approval-integration at 8c73132096789ede725bcb2b987dc1a22e244993. The starting snapshot included the 29 modified files and untracked identity test from the earlier batches. The evidence root is %TEMP%/aod-a38-batch4-0b610cbf152840daa9dba2d020056a42. The original, decision and policy browser modes each use a fresh isolated fixture and Chrome profile.

**Environment.** Windows NT 10.0.26300.0, Python 3.12.10, SQLite 3.49.1, pytest 9.2.0, FastAPI 0.162.0, Starlette 1.10.0, httpx 0.28.1, PyMuPDF 1.28.2, Node 26.13.1, npm 11.20.0, Next.js 16.3.0 and Chrome 158.0.8127.89. The original checkout supplied the existing Python dependencies. The integration worktree supplied application and test sources. Each run uses disposable local test data. Retrieval path and effective mode do not apply to the seeded browser fixtures.

| Check | Result |
| --- | --- |
| Full backend suite | **294 passed in 164.02 s**, exit 0. One existing Starlette TestClient/httpx deprecation warning. |
| EV01–EV12 | **PASS** in the full run. The summary contained 25 distinct scenario selectors and 44 distinct passed cases. Per-scenario case counts, including overlaps, are EV01 3, EV02 2, EV03 9, EV04 2, EV05 5, EV06 3, EV07 3, EV08 3, EV09 5, EV10 12, EV11 4 and EV12 3. |
| Remediation | **PASS** in the full run. Ten mapped Batch 1 cases cover audit projection and punctuation. Twelve mapped Batch 2 cases cover incomplete decisions, no-report rejections and the installed-policy upgrade. Eighteen Batch 3 identity cases cover initialization, legacy classification, conflicts, moves, reserved tags and blocked writes. |
| Calculator, OCR and benchmark compatibility | **PASS** in synthetic tests. Calculator output, source citations and saved OCR metadata survived the workstation rejection and report. Legacy migration preserved evidence and history. The benchmark validation module passed 13 tests, alongside the identity and API isolation cases. |
| Fresh locked frontend | **PASS**, exit 0 for npm install, lint, TypeScript and static webpack build. npm installed 397 packages offline in 42 s. The existing ESLint deprecation and unrs-resolver install-script notice were reported. The 397 installed lock entries matched version, integrity and source. All 32 copied frontend inputs matched the worktree by SHA-256. |
| Original Chrome lifecycle | **PASS**, six checkpoints, exit 0. Clean authorization, rejection and v1 approval, revision and fresh v2 approval, exact attachment and unchanged pre-dispatch status, recovery from lost dispatch response, and persisted attestation with seven transitions. The rejection step also verified lost decision recovery. |
| Chrome remediation | **PASS**, five decision checks and four policy checks, both exit 0. Verified normal authorization, visible HTTP 409 and 503, recovered decisions with one POST from a double click, warning persistence, incomplete-run refusal and reasoned decisions, and the block-only finished rejection. |

### Exact commands

From the integration worktree in PowerShell, with a new temporary directory for the evidence:

~~~powershell
$run = Join-Path $env:TEMP ('aod-a38-batch4-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $run | Out-Null
$py = '<original-checkout>/.venv/Scripts/python.exe'
$env:PYTHONPATH = 'src'
$env:AOD_HOME = Join-Path $run 'backend-home'
& $py -B -m pytest -p no:cacheprovider -rA --basetemp (Join-Path $run 'pytest') *> (Join-Path $run 'backend.log')

$web = Join-Path $run 'web'
New-Item -ItemType Directory -Path $web | Out-Null
Copy-Item -LiteralPath 'web/src','web/public' -Destination $web -Recurse
Copy-Item -LiteralPath 'web/next.config.ts','web/tsconfig.json','web/eslint.config.mjs','web/postcss.config.mjs','web/package.json','web/package-lock.json' -Destination $web
Push-Location $web
npm.cmd ci --offline --no-audit --no-fund
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit --incremental false
$env:AOD_EXPORT = '1'
$env:NEXT_TELEMETRY_DISABLED = '1'
npm.cmd run build -- --webpack
Pop-Location

# Run each server and its checker in separate terminals from the worktree root.
& $py -B scripts/post_approval_demo/serve.py --run-dir (Join-Path $run 'original') --web-out (Join-Path $web 'out')
node scripts/post_approval_demo/check.mjs (Join-Path $run 'original')
& $py -B scripts/post_approval_demo/serve.py --run-dir (Join-Path $run 'decision') --web-out (Join-Path $web 'out') --decision-checks
node scripts/post_approval_demo/check.mjs (Join-Path $run 'decision') --decision-checks
& $py -B scripts/post_approval_demo/serve.py --run-dir (Join-Path $run 'policy') --web-out (Join-Path $web 'out') --decision-policy-checks
node scripts/post_approval_demo/check.mjs (Join-Path $run 'policy') --decision-policy-checks
~~~

The backend summary comparison is recorded in backend-evidence.log. It matches passed pytest node IDs to the existing EV sections and flags any missing selector. Installed frontend inputs and lockfile checks are recorded in frontend-inputs.log. Earlier individual, Stream A and teammate evidence remains separate.

### Artifact and reset verification

Read-only SQLite and MIME checks passed after the original Chrome server shut down. SQLite integrity was valid. The two audit traces, local authorization, payment block, both approved report hashes, exported and downloaded email bytes, decoded v2 attachment and single dispatch attestation matched. Reusing the existing fixture directory failed with the expected FileExistsError and exit 1. Its SQLite SHA-256 stayed unchanged.

~~~powershell
& $py -B (Join-Path $run 'check_backend_evidence.py') $run
$demo = Join-Path $run 'original'
& $py -B (Join-Path $run 'check_demo_artifacts.py') $demo
$db = Join-Path $demo 'home/results/app/aod.sqlite'
$before = (Get-FileHash -LiteralPath $db).Hash
& $py -B scripts/post_approval_demo/serve.py --run-dir $demo --web-out (Join-Path $web 'out')
$resetExit = $LASTEXITCODE
$after = (Get-FileHash -LiteralPath $db).Hash
~~~

Both evidence scripts and their output are in the temporary evidence root. The read-only check recorded SQLite SHA-256 22a11fa95226db8574fef34689998344fb9cfe95c42795845761a74975ba9b8c. The v2 PDF and decoded attachment shared e73873c262dec6e5e4a3d2a826410a5623f917bbf1fa00c29c69370094dcb75b. The local email and downloaded copy shared 924e5571c794e4255c11166210d8b7fe4cb9a6de10637ed7de182daf06538942.

### Acceptance reassessment against the current worktree

| Task IDs | Verdict and evidence |
| --- | --- |
| A01 | **PASS for local preflight.** Confirmed branch, HEAD, index and changed paths. Remote freshness remains backed by the historical publication record and was not rechecked for this local batch. |
| A02, A05 | **Prior VERIFIED evidence retained.** Approved baseline, preservation commits and baseline test evidence remain in the dated progress entries. |
| A03, A04, A06 | **PASS.** Current store, API and UI behavior matches the documented design. The business workflow records incomplete-run policy, report eligibility and synchronization recovery. The architecture records persistent identity and legacy guards. |
| A07–A11 | **PASS.** Verified identity-aware migration, atomic intents, local ledger, audit preservation, downstream action outcomes, named manager retries and concurrent duplicate protection. EV01–EV05 and EV10–EV12 provide scenario evidence. |
| A12–A13 | **PASS.** API role, decision and retry tests plus Chrome confirmed visible errors, authoritative recovery and the expected manager/procurement controls. |
| A14–A17 | **PASS.** Report input fidelity, punctuation, deterministic artifact checks, exact-version approval and revision were verified. Empty or unreliable findings lead to the block-only route. |
| A18–A20 | **PASS.** EV04 and EV06–EV09 plus the connected browser lifecycle verified the exact approved attachment, local export and separate simulated dispatch attestation. |
| A21–A26 | **PASS.** Legacy migration, guarded workflow transitions, append-only history, list/detail/history APIs and connected status persistence passed. Affected internal-review and report paths were verified. |
| A27–A33, A36 | **DEFERRED.** Existing scope and status retained. |
| A34–A35 | **PASS.** Reused the documented scenario selectors and recorded current results from the full regression, locked frontend build and Chrome runs. |
| A37 | **PASS.** Architecture, workflow rules, limits and shared-code coordination are current. |
| A38 / M6 | **IN_PROGRESS at this historical evaluation checkpoint.** Local final integration validation and the demo handover were complete there; Sara's review and teammate coordination were then pending. Current status: VERIFIED for the retained MVP scope; PR #10 merged (see the December 9 current-status section). |

At this historical checkpoint, finished-run OCR warning policy was open. Batch 4B superseded that policy. Live model, OCR and comparative benchmark runs, external dispatch, real payment and the deferred features are outside this acceptance result. Workstation roles remain simulated. Legacy databases with ambiguous provenance require recovery of trusted companion files before initialization. This dated evaluation is not the current B6/B7 acceptance status.

## A38 review remediation — Batch 4B evidence reliability

Started on feature/sara/post-approval-integration at 8c73132096789ede725bcb2b987dc1a22e244993 with the 30 modified files and untracked identity test from the earlier batches. The earlier Batch 4 full regression remains historical evidence.

Focused scenarios distinguish required loss, demonstrated noncritical loss, ambiguous loss, missing metadata, and genuine discrepancies. They exercise typed record completeness, assisted fallback, physical page citations, direct workflow API requests, pending authorization and retry, blocked new report generation, legacy migration and audit JSON loss.

~~~powershell
$py = '<original-checkout>/.venv/Scripts/python.exe'
$env:PYTHONPATH = 'src'
$env:AOD_HOME = Join-Path $run 'backend-home'
& $py -B -m pytest -p no:cacheprovider -q --basetemp (Join-Path $run 'pytest-final') tests/test_evidence_reliability.py tests/test_workflow_api.py tests/test_post_decision_actions.py tests/test_workflow_status.py tests/test_post_approval_integration.py tests/test_discrepancy_reports.py tests/test_report_approval.py tests/test_report_revisions.py tests/test_database_identity.py tests/test_hitl.py tests/test_agent.py tests/test_robustness.py tests/test_path_b.py tests/test_benchmark_validation.py
Set-Location web
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit --incremental false
$env:AOD_EXPORT = '1'
$env:NEXT_TELEMETRY_DISABLED = '1'
npm.cmd run build -- --webpack
Set-Location ..
# Run the server and Chrome in separate terminals with the same fresh fixture directory.
$demo = Join-Path $run 'chrome'
& $py -B scripts/post_approval_demo/serve.py --run-dir $demo --web-out web/out --decision-policy-checks
node scripts/post_approval_demo/check.mjs $demo --decision-policy-checks
~~~

The initial backend run passed 175 cases and failed two, exit 1. Its legacy lifecycle still expected a new revision from an unevaluated historical run, and the existing OCR test double exposed an unnecessary default-argument change. The revised checks keep the historical report accessible, assert that new legacy revisions are blocked, and retain the original default extraction call. Test data and browser fixtures are disposable. No real benchmark was run.

The expanded focused run passed 192 cases and failed one in 179.95 s, exit 1, with the existing Starlette TestClient/httpx deprecation warning. The workstation completeness fallback correctly entered research mode, and its warning omitted the diagnostic detail. After including the detail, rerun the evidence and fallback tests with a separate fixture directory.

~~~powershell
& $py -B -m pytest -p no:cacheprovider -q --basetemp (Join-Path $run 'pytest-retest') tests/test_evidence_reliability.py tests/test_robustness.py::test_assisted_falls_back_when_uncertain
~~~

Frontend lint, TypeScript and the static export exited 0. The policy browser run passed five checkpoints, exit 0. It verified clean authorization, failed rejection, step-limited override, a no-findings payment block, and a finished unreliable run with a persisted document/page reason and internal review without a report.

After the diagnostic fix, all 17 retest cases passed in 76.94 s, exit 0. The only warning was the existing Starlette TestClient/httpx deprecation. The other 192 passing cases are evidence from the broader focused run before the diagnostic-only change. The full broader command was not rerun after that final change.

## A38 Batch 4C final integration regression

Starting snapshot: branch feature/sara/post-approval-integration at 8c73132096789ede725bcb2b987dc1a22e244993 with 35 modified files and three untracked files. Prior Batch 1?4B evidence remains separate. Current validation uses disposable SQLite, source PDFs and browser profiles.

### Commands

From the integration worktree in PowerShell, with a fresh temporary evidence directory $r:

~~~powershell
$py = '<original-checkout>/.venv/Scripts/python.exe'
$env:PYTHONPATH = 'src'
$env:AOD_HOME = Join-Path $r 'backend-home'
& $py -B -m pytest -p no:cacheprovider -rA --basetemp (Join-Path $r 'pytest') *> "$r/backend.log"
Set-Location web
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit --incremental false
$env:AOD_EXPORT = '1'
$env:NEXT_TELEMETRY_DISABLED = '1'
npm.cmd run build -- --webpack
Set-Location ..
# Start each server and run its corresponding Chrome script in a separate terminal.
& $py -B scripts/post_approval_demo/serve.py --run-dir (Join-Path $r 'original') --web-out web/out
node scripts/post_approval_demo/check.mjs (Join-Path $r 'original')
& $py -B scripts/post_approval_demo/serve.py --run-dir (Join-Path $r 'policy') --web-out web/out --decision-policy-checks
node scripts/post_approval_demo/check.mjs (Join-Path $r 'policy') --decision-policy-checks
& $py -B scripts/post_approval_demo/serve.py --run-dir (Join-Path $r 'decision') --web-out web/out --decision-checks
node scripts/post_approval_demo/check.mjs (Join-Path $r 'decision') --decision-checks
~~~

The single full run passed **310 tests in 200.74 s**, exit 0, with one existing Starlette TestClient/httpx deprecation warning. The Batch 4 log checker matched all EV01-EV12 selectors against this run (25 selectors, 44 distinct passed cases). It also matched 10 Batch 1 cases, 12 Batch 2 cases, 18 persistent-identity cases and 13 benchmark validation cases. These sets can overlap. All 16 evidence reliability cases passed, including the previously failing workstation assisted-fallback warning test. Synthetic calculator/OCR persistence, legacy migration and workstation page citations passed.

Current frontend lint, TypeScript and static export each exited 0 with the existing installed dependencies. The earlier Batch 4 fresh locked install remains separate evidence. The first Chrome attempt stopped during fixture startup before making assertions. The retry used separate fresh directories and a longer startup allowance. Logs are retained under %TEMP%/aod-a38-4c-1796684686548.

All three Chrome retries exited 0 against the current static export. The original lifecycle passed six checkpoints, the decision mode passed five, and the policy mode passed five, including the finished unreliable run and persisted evidence warning. The successful logs use the original-retry, decision-retry and policy-retry names. The initial fixture startup timeout produced no assertion results.

**Acceptance reassessment at this dated checkpoint.** A06-A13 pass the current synthetic evidence, authorization, audit and retry checks. A14-A20 pass the report and dispatch lifecycle. A21-A26 pass legacy migration, guarded transitions, history and UI persistence. A34-A35 pass the EV selector mapping and current regression. A37 documentation is current. Earlier baseline and design evidence remains in place. A27-A33 and A36 remain deferred. A38 and M6 were then IN_PROGRESS pending review and coordination; current status is VERIFIED for the retained MVP scope and PR #10 is merged (see current-status cross-reference). Research row/page attribution and structured OCR reconciliation remain Stream B work. Live benchmarking and publication were outside this run.

## A38 Batch 5B publication review findings

The focused run passed 58 tests in 100.07 seconds, exit 0. Lint, TypeScript and the static export exited 0. The backend tests cover uniquely linked, missing, ambiguous and nonrequired agreements, including two distinct sources with the same filename. They check the approval and report outcomes and the status returned for unflagged queue records. Prior Batch 4C evidence remains separate.

Use a fresh disposable run directory $r and the project Python environment. In the integration worktree, run:

~~~powershell
$py = '<original-checkout>/.venv/Scripts/python.exe'
$env:PYTHONPATH = 'src'
$env:AOD_HOME = Join-Path $r 'backend-home'
& $py -B -m pytest -p no:cacheprovider -q --basetemp (Join-Path $r 'focused') tests/test_evidence_reliability.py tests/test_workflow_api.py
& $py -B -m pytest -p no:cacheprovider -rA --basetemp (Join-Path $r 'pytest') *> "$r/backend.log"
Set-Location web
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit --incremental false
$env:AOD_EXPORT = '1'
$env:NEXT_TELEMETRY_DISABLED = '1'
npm.cmd run build -- --webpack
Set-Location ..
# Run the server and matching Chrome checker in separate terminals, on fresh fixtures.
& $py -B scripts/post_approval_demo/serve.py --run-dir (Join-Path $r 'policy') --web-out web/out --decision-policy-checks
node scripts/post_approval_demo/check.mjs (Join-Path $r 'policy') --decision-policy-checks
& $py -B scripts/post_approval_demo/serve.py --run-dir (Join-Path $r 'decision') --web-out web/out --decision-checks
node scripts/post_approval_demo/check.mjs (Join-Path $r 'decision') --decision-checks
~~~

The one final full regression passed **317 tests in 216.16 seconds**, exit 0. The existing Starlette TestClient/httpx deprecation was the only warning. The Batch 4 selector checker confirmed all EV01-EV12 cases (25 selectors, 44 distinct passed cases). The decision and policy Chrome modes each passed five checkpoints, exit 0, including the unflagged available-for-review assertion. The six original lifecycle checkpoints remain Batch 4C evidence. Logs are retained under %TEMP%/aod-a38-5b-1796719325930.

## A38 teammate review follow-up

Baseline af53acd65278f0a18c6e46724544a400b7bec2f8 is the Batch 5C commit published on feature/sara/post-approval-integration for PR #10. Reuse its 317 passing backend tests. The follow-up changes the frontend decision feedback and the synthetic browser driver. Backend policy and the demo fixture are unchanged.

Run from the integration worktree using the existing project environment and a fresh disposable directory $run. Start the server and run the Chrome checker in separate terminals.

~~~powershell
node --check scripts/post_approval_demo/check.mjs
Set-Location web
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit --incremental false
$env:AOD_EXPORT = '1'
$env:NEXT_TELEMETRY_DISABLED = '1'
npm.cmd run build -- --webpack
Set-Location ..
$py = '<original-checkout>/.venv/Scripts/python.exe'
$env:PYTHONPATH = 'src'
& $py -B scripts/post_approval_demo/serve.py --run-dir $run --web-out web/out --decision-checks
node scripts/post_approval_demo/check.mjs $run --decision-checks
~~~

Node syntax check, lint, TypeScript and static export each exited 0.

Chrome decision mode passed **five checkpoints**, exit 0. The clean fixture had saved RELIABLE evidence and one completed local authorization for 102.3000 EUR. HTTP 409 and 503 stayed visible. The committed decision with an injected outcome reload failure stayed on Approvals, showed the refresh warning after the queue poll and sent only one decision POST. A successful outcome reload navigated to verification detail and preserved the audit synchronization warning. Evidence is under %TEMP%/aod-a38-review-1796723309543.

## Stream A closure

Sara approved closure of **A38** and **M6** for the retained MVP scope on 2026-12-08. [PR #10](https://github.com/mohiyudheengulam-lgtm/APMG/pull/10) merged at a419f379eb4476f8026f1ad3fbdea6f18492184f with validated candidate 5861b83d2284b7d5e4e5d1b1fbc7ac9c61a0394a as second parent. Their Git trees are identical at d52a23128d807dfc29df0fb281ef9e09c9823013. Batch 5B passed 317 backend tests and EV01–EV12. The subsequent candidate passed five focused Chrome decision checkpoints plus frontend syntax, lint, type and build checks. The merge reused those results because the merged tree matches the candidate. No post-merge Stream A regression was executed. M5 and A36 remain DEFERRED.

## Batch B1 validation

Worktree baseline a419f379eb4476f8026f1ad3fbdea6f18492184f plus unstaged B1 changes. Ran on Windows, Python 3.12 and pytest 9.2.0 using the original virtual environment dependencies. Verified that agent_on_duty imports from the new worktree. The command uses an isolated AOD_HOME and synthetic temporary inputs.

~~~powershell
$env:PYTHONPATH = Join-Path $PWD 'src'
$run = Join-Path $env:TEMP ('aod-b1-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $run | Out-Null
$env:AOD_HOME = Join-Path $run 'home'
$py = '<original-checkout>/.venv/Scripts/python.exe'
& $py -B -m pytest -p no:cacheprovider -q --basetemp (Join-Path $run 'pytest') tests/test_agent_completion.py `
    tests/test_agent.py `
    tests/test_extraction.py `
    tests/test_ocr_failure_handling.py `
    tests/test_path_a.py `
    tests/test_path_a_scope.py `
    tests/test_path_b.py `
    tests/test_path_b_retrieval.py `
    tests/test_calc.py `
    tests/test_calc_round2.py `
    tests/test_calc_edge_cases.py `
    tests/test_evidence_reliability.py `
    tests/test_post_approval_integration.py `
    tests/test_benchmark_validation.py
~~~

The first agent-completion run passed eight tests and had ten fixture setup errors in 73.62 s because the parent of the pytest temporary directory did not exist. Creating the parent fixed setup. The first targeted suite passed 102 tests in 85.41 s with the existing Starlette TestClient deprecation and four fixture serialization warnings. The fixtures now assign Decimal values, and the final run also checked partial evidence retrieved during the current turn and the explicit authorization error. **Final result: 102 passed in 85.94 s, exit 0**, with only the existing Starlette TestClient deprecation.

The targeted acceptance covers multipage invoice, PO and receipt attribution across both retrieval paths, shared numeric values, ambiguous duplicates, cross-page values, unseen and partial pages, separate invoice-charge and clause references, calculator findings, saved reliability and workflow gates, and assisted-mode compatibility. Live extraction with a model and comparative benchmarking remain unrun. Structured OCR reconciliation remains B2.

## Batch B2 preflight reproduction

On Windows with the existing Python 3.12 environment, set PYTHONPATH to the Stream B worktree's src and ran the original virtual environment's python.exe -B - with a standalone synthetic Path A check on stdin. The fixture used one invoice with a unique row (SKU-100, quantity 2, price 12.00, total 24.00), followed by 1,100 repetitions of unrelated text on the same page. The production chunker produced three chunks. Only the first contained the row. A stub index first returned that chunk alone and then, with a fresh verifier, returned all three. The first call rejected the complete row with the complete-page diagnostic. The second accepted the same row. Both assertions passed in 66.16 s, exit 0. No OCR engine, mock OCR, model, or benchmark was run in this review. B2 acceptance testing awaits review of the B1 evidence rule.

## B1 correction and B2 targeted validation

Windows PowerShell, Python 3.12 and pytest 9.2.0. Application imports resolve from the permanent worktree through PYTHONPATH. Fixtures use a fresh temporary directory. The earlier 66.16-second reproduction is retained above. The initial corrected completion suite passed 19 tests in 68.36 s. An intermediate combined suite passed 113 in 98.62 s. A separate local PDF text inspection found complete geometric row witnesses in a single chunk for all 7 and 8 invoice rows in the two native-text seeds, respectively.

~~~powershell
$env:PYTHONPATH = Join-Path $PWD 'src'
$run = Join-Path $env:TEMP ('aod-b1-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $run | Out-Null
$env:AOD_HOME = Join-Path $run 'home'
$py = '<original-checkout>/.venv/Scripts/python.exe'
& $py -B -m pytest -p no:cacheprovider -q --basetemp (Join-Path $run 'pytest') tests/test_agent_completion.py `
    tests/test_agent.py `
    tests/test_extraction.py `
    tests/test_ocr_failure_handling.py `
    tests/test_path_a.py `
    tests/test_path_a_scope.py `
    tests/test_path_b.py `
    tests/test_path_b_retrieval.py `
    tests/test_calc.py `
    tests/test_calc_round2.py `
    tests/test_calc_edge_cases.py `
    tests/test_evidence_reliability.py `
    tests/test_post_approval_integration.py `
    tests/test_benchmark_validation.py `
    tests/test_workflow_api.py
~~~

**Final result: 149 passed in 95.97 s, exit 0.** The existing Starlette TestClient deprecation was the only warning. No test failures occurred in the correction and B2 runs. OCR tests use synthetic PageText or mocked OCR outcomes. The run exercises citations, mixed native and OCR evidence, missing fields, duplicates, conflicts, unreadable pages, OCR surcharges and controls, saved verdicts, decision/report safeguards and benchmark isolation. No real OCR engine, live model or comparative benchmark was run.


### Proposed B3 commands, pending approval

First rerun the targeted pytest command above with a new run directory. For live workstation validation, use a separate disposable AOD_HOME and copy only the two clean native-text seed directories into its data/packages directory. Use a separate run for the image-based OCR fixture. Record input hashes, model and OCR versions, path, effective mode, physical citations and saved verdict. Start the workstation, then queue one research job per path for each clean package.

~~~powershell
$env:PYTHONPATH = Join-Path $PWD 'src'
$env:AOD_HOME = Join-Path $env:TEMP ('aod-b3-' + [guid]::NewGuid().ToString('N'))
$packageRoot = Join-Path $env:AOD_HOME 'data/packages'
New-Item -ItemType Directory -Path $packageRoot | Out-Null
Copy-Item -Recurse -LiteralPath 'data/seeds/seed_01_packaging_fasteners','data/seeds/seed_02_electronic_components' -Destination $packageRoot
& $py -B -m agent_on_duty.cli --no-browser --port 8014
~~~

In another terminal, queue a job using the following local request. Repeat with path B and with the second seed. Review the saved evidence before any additional assisted or mixed-OCR run.

~~~powershell
$body = @{package='seed_01_packaging_fasteners'; path='A'; assisted=$false} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8014/api/jobs' -ContentType 'application/json' -Body $body
~~~


## Batch B3 integrated regression and workstation smoke tests

Baseline a419f379eb4476f8026f1ad3fbdea6f18492184f plus the 14 unstaged B1/B2 files. Windows PowerShell, Python 3.12 from the existing Drive virtual environment and pytest 9.2.0. The Python package imported from the permanent Stream B worktree. The disposable evidence directory is %TEMP%/aod-b3-14f0a822ccce4cc08fff0fd7909ebe47.

~~~powershell
$env:PYTHONPATH = Join-Path $PWD 'src'
$run = Join-Path $env:TEMP 'aod-b3-14f0a822ccce4cc08fff0fd7909ebe47'
$env:AOD_HOME = Join-Path $run 'home'
$py = '<original-checkout>/.venv/Scripts/python.exe'
& $py -B -m pytest -p no:cacheprovider -rA --basetemp (Join-Path $run 'pytest') *> (Join-Path $run 'backend.log')
~~~

**Backend PASS.** 339 passed in 150.40 s, exit 0. Only the existing Starlette TestClient deprecation was reported. Compared the PASS summary with EV01–EV12 and matched all 25 selectors and 44 distinct passed cases. The suite includes B1/B2, authorization safeguards and benchmark isolation. Reused the prior frontend evidence because web source is unchanged. The separate 149-test suite was not repeated.

**OCR engine BLOCKED.** The installed application uses the Tesseract executable. It was missing from PATH and the standard local install locations checked. A separate disposable fixture appended an image-only page containing a row and printed net to a copy of the clean native invoice. Running the application extraction reported page 1 as native and page 2 as skipped with Tesseract executable not found. The native printed net, VAT and gross stayed 3685.10, 700.17 and 4385.27 EUR. The assessor produced UNRELIABLE with REQUIRED_OCR_LOSS and OCR_RECONCILIATION_UNREADABLE on invoice.pdf page 2. This was the actual missing-engine behavior, with no mocked OCR call in the smoke fixture. Successful recognition and reconciliation on real OCR output remain unverified. The regression exercises mocked OCR and downstream safeguards.

~~~powershell
& $py -B (Join-Path $run 'ocr.py') $run
~~~

**Live environment.** Local Ollama 0.40.3 had qwen3:1.7b and nomic-embed-text installed. Research mode used temperature 0, seed 42, context 16384, prediction limit 2048, the existing step limit 10, and the same retrieval settings for both seeds. Input hashes are in seed-hashes.csv. Initial harness attempts used database locations rejected by the workstation identity guard before agent execution. The final harness uses the canonical results/app path under a dedicated AOD_HOME and preserves the earlier harness artifacts. No application changes were needed for this correction.

~~~powershell
$env:AOD_HOME = Join-Path $run 'workstation'
$env:OLLAMA_HOST = 'http://127.0.0.1:11434'
$env:AOD_MODEL = 'qwen3:1.7b'
$env:AOD_TEMPERATURE = '0'
$env:PYTHONUTF8 = '1'
& $py -B (Join-Path $run 'live-workstation.py')
~~~


The additional OCR-gate smoke used the same mixed PDF in a separate AOD_HOME, actual skipped OCR, and scripted assisted-mode completion. The workstation generated and persisted its own UNRELIABLE verdict with the two page-2 OCR reasons. Approval returned HTTP 409 with the evidence error. Reasoned rejection returned HTTP 200, created exactly one PAYMENT_BLOCKED ledger entry, and created zero supplier report versions. Assertions passed, exit 0.

~~~powershell
$env:PYTHONPATH = (Join-Path $PWD 'src') + ';' + (Join-Path $PWD 'tests')
$env:AOD_HOME = Join-Path $run 'ocr-gates'
& $py -B (Join-Path $run 'ocr-gates.py') $run
~~~


The qwen3:1.7b workstation attempt built the first Path A index but returned no completed case. A separate local four-token chat probe with the same context timed out after 45 seconds. Stopped the stalled test harness only. A matching probe for the installed qwen3.5:0.8b returned in 24.11 s, so the four functional smoke cases use that model consistently in a fresh AOD_HOME with a 100-second client timeout per request. This is a documented smoke-test substitution. Frozen benchmark model and settings were preserved.

~~~powershell
$env:PYTHONPATH = Join-Path $PWD 'src'
$env:AOD_HOME = Join-Path $run 'workstation-fallback'
$env:AOD_MODEL = 'qwen3.5:0.8b'
$env:AOD_TEMPERATURE = '0'
$env:OLLAMA_HOST = 'http://127.0.0.1:11434'
$env:PYTHONUTF8 = '1'
& $py -B (Join-Path $run 'live-fallback.py')
& $py -B (Join-Path $run 'compare-selected.py') $run 'live'
~~~

The extraction comparison verified exact item-and-value multisets for all required records. Each invoice, purchase order and receipt matched all 7 rows in seed 01 and all 8 rows in seed 02. The first comparison script invocation used the Windows default text encoding and failed on UTF-8 input. Rerunning with PYTHONUTF8=1 passed without changing application code.


A separate deterministic calculator invocation on those real extracted records passed with zero findings and zero unmatched lines for both seeds. The printed gross totals were 4385.27 EUR and 12649.11 EUR, respectively. This isolates calculator agreement from whether the live agent reached run_checks.

~~~powershell
$env:PYTHONPATH = Join-Path $PWD 'src'
$env:PYTHONUTF8 = '1'
& $py -B (Join-Path $run 'check-calculator.py') $run
~~~


### Live research matrix verdict

| Seed | Path | Run status | Agent / wall seconds | Retrieved physical references | Saved evidence |
| --- | --- | --- | ---: | ---: | --- |
| 01 packaging | A | ReadTimeout after four search turns | 230.49 / 314.15 | 11 | UNCERTAIN |
| 01 packaging | B | Step limit after repeated malformed read arguments | 84.34 / 143.77 | 0 | UNCERTAIN |
| 02 electronics | A | ReadTimeout after one turn with five searches | 130.84 / 227.74 | 9 | UNCERTAIN |
| 02 electronics | B | Step limit after repeated malformed read arguments | 65.91 / 128.70 | 0 | UNCERTAIN |

The matrix harness completed with exit 0. Each result.json records values, retrieved page references, recommendation and saved verdict. Full step evidence is in workstation-fallback/results/app/audit. Both Path B runs sent a JSON array encoded as a string, which the baseline ReadArgs implementation also treats as a filename. This happened before B1 row validation. The Path A timeouts also happened before submission. No case submitted required records or produced a recommendation, finding citation or live calculator result. Thus live ground-truth recommendation agreement and clean authorization were not established. The four saved cases had zero payment ledger rows and zero supplier report versions. Duplicate protection passed in the full regression. The extracted-input and calculator agreement above is independent of the incomplete live agent runs.

**B4 recommendation.** Confirm a responsive team-supported local model, review the workstation Path B tool input contract separately, and rerun only the live smoke matrix on comparable settings. Run the mixed fixture on a workstation with existing Tesseract. Require a live RELIABLE clean result before exercising authorization and duplicate protection. Keep benchmark settings frozen.

## Batch B4 blocker assessment

### Path B read compatibility proposal

The saved B3 calls pass a JSON array encoded as a string in paths. ReadArgs accepts a list or a plain string. Its existing mapping normalization handles dictionary inputs. all_paths wraps a plain string as one filename and caps the combined paths/path list at five. The bundle therefore receives the entire serialized array as one lookup. Both live cases failed before retrieval coverage or B1 row validation. The same contract exists at the merged baseline.

The smallest proposed change is a compatibility step at workstation PathBTools.call, before the existing ReadArgs validation. Use the existing workstation flag track_pages. For bracket-prefixed string inputs in paths or path, decode JSON once and accept only a nonempty array of nonblank strings. Give a clear tool error for malformed or mixed-type arrays. Keep scalar, actual-list and mapping cases on the existing validation path. Keep the existing five-file cap, bundle resolver, filesystem boundaries and citation checks. The change needs no new field, signature or dependency. Non-workstation calls must still pass their original arguments directly to ReadArgs. Verify that with a regression using the exact saved call. This is a proposal pending team review.

### Ollama evidence and diagnosis limits

The local server responded to inventory calls and contained both configured models. The default qwen3:1.7b attempt built the first Path A index, and its short direct chat probe timed out. The installed fallback qwen3.5:0.8b answered its short probe. The fallback workstation runs used the same 100-second per-request timeout and model options on both paths. Both Path A runs completed searches before reporting ReadTimeout. Both Path B runs obtained model responses and exhausted their turns on the malformed arguments above. Database identity failures belonged to the initial harness setup and were resolved before the live matrix.

These observations establish the point of failure, with no measured root cause for the read timeouts. Cold model loading, CPU or memory pressure, and large retrieved context are hypotheses. No evidence isolates one, and neither a timeout increase nor a model substitution alone establishes correctness. In the next approved matrix, record model digest, host, per-turn timing, request and response token counts and local resource observations. Keep settings matched for the functional runs and keep the benchmark frozen.

### Real OCR acceptance prerequisites

Use an existing Tesseract-enabled workstation. Confirm tesseract resolves from the application's process PATH and record its version and available language data. Use a disposable AOD_HOME and retain the hashed mixed fixture, expected physical pages, expected printed rows and controls, OCR status, and saved verdict. Run the actual application OCR path. Verify recognized values and citations against the PDF, preserve native text and printed totals, and test that partial, conflicting, unreadable or uncorroborated OCR does not permit authorization or a new supplier draft. Reuse the [B3 mixed fixture evidence](#batch-b3-integrated-regression-and-workstation-smoke-tests) for the separate missing-engine outcome.

No tests, live runs, downloads, installations or application changes were performed for B4. The 339-test regression, successful native extraction and calculator checks, incomplete live runs and blocked successful OCR remain separate evidence.
## Batch B5 shared ReadArgs normalization

**Date:** 2026-12-09

**Status:** Local implementation and targeted regression VERIFIED. Live acceptance and publication pending.

### Problem and approved correction

The B3 fallback smoke runs showed that Path B sometimes received a JSON array encoded as a string instead of an actual list of filenames.

The baseline `ReadArgs.all_paths()` treated this input as one filename, preventing the intended document retrieval.

Following team approval on 2026-12-09, the shared normalization correction replaces the workstation-only proposal in B4.

`ReadArgs._normalise()` now attempts JSON decoding for bracket-prefixed strings in both `paths` and `path`. The original value is replaced only when the decoded object is a list containing exclusively strings.

Malformed JSON and mixed-type arrays retain their original scalar representation and follow the existing validation and retrieval behavior.

Existing dictionary normalization, scalar and list handling, combined five-file limit and bundle retrieval safeguards are preserved.

### Test environment

| Parameter | Value |
| --- | --- |
| Date | 2026-12-09 |
| Operating system | Windows |
| Branch | fix/sara/readargs-json-array |
| Baseline commit | a419f379eb4476f8026f1ad3fbdea6f18492184f |
| Python | 3.12.10 |
| Environment | Existing APMG-development virtual environment |
| Application source | Isolated B5 worktree |
| Additional dependencies | None |
| Live LLM inference | Not executed |

The Python import location was explicitly checked before running pytest to confirm that the modified B5 source, rather than the original checkout, was being tested.

### New regression coverage

| Test | Expected behavior | Result |
| --- | --- | --- |
| test_read_args_json_array_string_paths | Decode JSON-array string in paths | PASS |
| test_read_args_json_array_string_path | Decode JSON-array string in path | PASS |
| test_read_args_scalar_and_list_preserved | Preserve existing scalar and list behavior | PASS |
| test_read_args_dictionary_normalisation_preserved | Preserve existing mapping normalization | PASS |
| test_read_args_malformed_json_preserved | Preserve malformed input without a decoding exception | PASS |
| test_read_args_mixed_type_json_preserved | Do not decode mixed-type arrays into filename lists | PASS |
| test_read_args_combined_five_file_limit | Preserve the combined five-file limit | PASS |

### Executed commands

The following reproduces the executed test procedure using portable environment and worktree placeholders. Replace the interpreter placeholder with the existing project Python executable and run from the B5 worktree.

~~~powershell
$python = "<existing-project-venv>\Scripts\python.exe"

& $python --version

$env:PYTHONPATH = Join-Path $PWD 'src'

& $python -B -c "import agent_on_duty.agent.react as r; print(r.__file__)"

$run = Join-Path $env:TEMP ('aod-b5-' + [guid]::NewGuid().ToString('N'))

New-Item -ItemType Directory -Path $run | Out-Null

& $python -B -m pytest -p no:cacheprovider -q --basetemp (Join-Path $run 'pytest') tests/test_agent.py tests/test_agent_completion.py tests/test_path_b_retrieval.py
~~~

### Actual results

~~~text
....................... [100%]
23 passed in 64.83s (0:01:04)
~~~

Seven new regression tests and sixteen existing tests passed.

The final repository checks were:

~~~powershell
git --no-optional-locks status --short --branch
git --no-pager --no-optional-locks diff --check
git --no-pager --no-optional-locks diff --stat
git rev-parse HEAD
~~~

Only the two intended files were modified. The whitespace check produced no errors. The final diff contained 64 insertions and 3 deletions. The baseline commit remained unchanged.

### Benchmark implications

The correction is benchmark-affecting because it changes how the Path B read tool interprets model-generated arguments.

The shared correction applies in research and assisted modes. Path A continues to use its existing search tool.

No benchmark model, temperature, seed, context size, prediction limit, step budget, dataset, ground truth or retrieval algorithm was changed.

The passing regression tests establish deterministic input compatibility and regression coverage. They do not establish improved live retrieval accuracy, recommendation accuracy, latency or token efficiency.

Integrate the reviewed correction before freezing the official comparative benchmark baseline.

### Clarification of B3 live evidence

The earlier B3 matrix used the fallback model `qwen3.5:0.8b` and a test-harness timeout of 100 seconds per request.

The timeout was not an established production agent limit.

The four incomplete runs remain historical fallback-model smoke-test evidence and must not be included as official comparative benchmark results. Their observed 100-second timeout was imposed by the test harness; it was not an established application timeout. The runs do not establish live research acceptance, which remains inconclusive.

The underlying cause of the slow local inference remains unconfirmed. No completed live ground-truth recommendation comparison or reliable clean authorization was established.

### B6 live acceptance requirements

Use the team-supported Mac workstation with:

- Model: `qwen3:1.7b`.
- Embedding model: `nomic-embed-text`.
- Existing `BENCHMARK_MODEL`, `MAX_STEPS` and `RUN_OPTIONS`.
- `OLLAMA_NUM_PARALLEL=1`.
- `OLLAMA_FLASH_ATTENTION=1`.
- `OLLAMA_KV_CACHE_TYPE=q8_0`.
- Research mode.
- No competing model workloads.
- A separate non-bench1 tag.

Run the following functional matrix:

| Seed | Path | Status |
| --- | --- | --- |
| seed_01_packaging_fasteners | A | OPEN |
| seed_01_packaging_fasteners | B | OPEN |
| seed_02_electronic_components | A | OPEN |
| seed_02_electronic_components | B | OPEN |

Retain the model digest, audit JSONs, timings, token counts, retrieved physical references, submitted values, calculator results, recommendations and saved evidence verdicts.

Distinguish a B5-only sanity check from final acceptance of the integrated B1/B2/B5 candidate.

Successful real OCR acceptance also remains OPEN. Reuse the existing mixed-invoice fixture on a Tesseract-enabled workstation and verify recognized values, printed totals, physical-page attribution, reconciliation status and authorization safeguards.

### Limitations

The B5 suite is targeted, not a new full-project regression.

No live LLM verification, successful real OCR recognition or official benchmark run was performed during B5.

The implementation and tests remain local and uncommitted at this checkpoint.

## 2026-12-09 — Local repository migration and development recovery

**Status: VERIFIED, with a documented Codex Python execution limitation.**

### Recovery and integrity evidence

Codex initially failed before command execution with `helper_unknown_error: setup refresh had errors`. Windows sandbox logs recorded repeated `SetSecurityInfo` error 87 while applying access-control permissions to Git worktree metadata on Google Drive (`G:`). Although development worktrees were on `C:`, their shared Git metadata was on `G:`. The immediate sandbox setup failure is established; the deeper filesystem cause and its relationship to the existing `packed-refs.lock` are not confirmed.

An independent repository was created at `%USERPROFILE%\source\APMG-local`. The original repository, worktrees and backups were preserved, and sandbox protection was not disabled or weakened. Backup `%USERPROFILE%\source\APMG-backup-20261209-140510` contains a verified complete-history Git bundle, exact tips for all six local branches, binary patches for uncommitted tracked changes, untracked documentation and a precautionary source-file copy. `git fsck` exited 0; all 19 compared files matched original SHA256 hashes. The original Google Drive repository was not deleted or cleaned up.

The new central repository has `origin` configured with the original URL and standard fetch refspec. No fetch from GitHub, push, commit or merge was performed during migration. Remote connectivity and push permissions remain unverified.

### Executed regression evidence

Independent B5 and Stream B environments were created with:

~~~text
uv sync --locked --offline --python 3.12.10 --group dev
~~~

Environment: Python 3.12.10, pytest 9.2.0 and uv 0.13.1. Existing `pyproject.toml` and `uv.lock` were preserved; no dependencies changed. Workspace-specific imports were verified, and a stale `PYTHONPATH` was cleared in the manual PowerShell session.

On the B5 workspace, the local virtual-environment Python executable ran:

~~~powershell
& $python -E -B -m pytest -p no:cacheprovider -q --basetemp (Join-Path $run "pytest") tests/test_agent.py tests/test_agent_completion.py tests/test_path_b_retrieval.py
~~~

Result: **23 passed in 10.02 seconds.** The previous pre-migration run was 23 passed in 64.83 seconds. These are operational observations, not a controlled benchmark; the timing difference cannot be attributed solely to migration. No tests were run during the subsequent publication step.

On the Stream B workspace, its local virtual-environment Python executable ran:

~~~powershell
& $python -E -B -m pytest -p no:cacheprovider -q --basetemp (Join-Path $run "pytest") tests
~~~

Result: **339 passed, 1 warning in 91.45 seconds.** The warning was the existing `StarletteDeprecationWarning` about `httpx` usage with `starlette.testclient`; no dependency changes were made to address it. Both commands used their respective local environments and unique temporary test directories. Both workspaces retained their expected modified files, and `git diff --check` passed.

### Scope and limits

Codex PowerShell and Git execution were verified in the local B5 workspace. Python through its Microsoft Store-based 3.12.10 virtual environment failed inside Codex but worked in manual PowerShell. Conventional Python 3.12.3 executed through Codex with exit code 0. This suggests an interpreter or launcher compatibility issue with the sandbox; the precise cause is unknown. Preserve the existing 3.12.10 environments. Use manual PowerShell for Python tests and Codex for targeted inspection, implementation and documentation. Further interpreter troubleshooting is deferred to avoid jeopardizing the December 15 deadline.

No live LLM acceptance, successful OCR recognition or fresh browser acceptance was established by these checks. Ignored runtime databases, generated frontend assets and complete demonstration runtime state are not claimed as migrated. Existing A01–A38 and M1–M6 statuses are unchanged.

## 2026-12-09 — B5 commit and branch publication

**B5 local implementation, regression and branch publication: VERIFIED. PR creation: complete. Teammate review, merge, live acceptance and successful OCR recognition: OPEN.**

Commit `30b409e2467cdd8fd26e10d05379b53fb0f33402`, message `fix: normalize JSON-array read tool arguments`, was created on `fix/sara/readargs-json-array`. The commit contains exactly `src/agent_on_duty/agent/react.py` and `tests/test_agent.py`: 64 insertions and 3 deletions. Staged and committed whitespace checks passed. The local working directory was clean after commit.

The authorized push succeeded. The remote feature branch commit matched the local commit, and remote `main` remained at `a419f379eb4476f8026f1ad3fbdea6f18492184f` immediately after the push. PR [#11](https://github.com/mohiyudheengulam-lgtm/APMG/pull/11) was created (user-confirmed).

No new tests were executed during publication. The previous post-migration targeted regression result was **23 passed in 10.02 seconds**, using the existing B5 environment; the earlier pre-migration result was 23 passed in 64.83 seconds. The timings are operational observations, not controlled benchmark results. Publication added no test evidence and does not establish live acceptance, OCR recognition or merge completion.

## 2026-12-09 — Current status cross-reference

This evaluation preserves dated evidence and does not retroactively change earlier statuses. Current status: Stream A A38/M6 VERIFIED for the retained MVP scope; PR #10 merged; A27–A33, A36 and M5 DEFERRED. Stream B B1–B5 implementation, test and publication scopes complete; B5 commit `30b409e2467cdd8fd26e10d05379b53fb0f33402` published and PR #11 created. Review and merge, B6 live research and successful OCR acceptance, and B7 final integration/handover remain OPEN.

Migration evidence remains: independent local Git repository and worktrees verified; original repository and verified backup preserved; B5 post-migration targeted tests 23 passed in 10.02 seconds; Stream B post-migration backend regression 339 passed, one existing Starlette TestClient/httpx deprecation warning, in 91.45 seconds. Codex Git/file operations work; Microsoft Store-based Python execution inside Codex remains unresolved. Run Python tests manually in PowerShell. The B3 100-second observation was a test-harness timeout; fallback-model runs were smoke tests only and live research acceptance remains inconclusive.

No live-model result, successful OCR recognition, real bank payment, external email transmission or live supplier dispatch is established here. Workflow scenarios concern local authorization, local email export and human-confirmed dispatch; synthetic and scripted evidence remains labeled accordingly. For the next task and schedule, see the [end-of-session checkpoint](agent_on_duty_progress.md#2026-12-09--end-of-session-checkpoint).
## Batch B6.1 — Mixed-invoice fixture verification (2026-12-10)

**Fixture integrity: PARTIAL PASS. Successful OCR acceptance: OPEN.**

Targeted PowerShell inspection confirmed the named invoice, PO and goods receipt exist in `%TEMP%\aod-b3-14f0a822ccce4cc08fff0fd7909ebe47\mixed-ocr`. Their sizes are 6,054,536, 44,736 and 43,202 bytes. SHA256 values are recorded in the progress log and handover manifest. PO and receipt exactly match seed copies by SHA256. The invoice differs as expected because it adds a synthetic image-only page to the native invoice. The saved B3 `result.json` records two physical page entries, native page 1, image-only page 2, skipped OCR due to missing Tesseract, printed controls 3685.10/700.17/4385.27 EUR and UNRELIABLE status with page-2 OCR loss. The creation script records the added row TEST-010, quantity 2, unit price 12.00, line total 24.00 and printed net 24.00. The source ground truth identifies RE-2026-10457.

Limitations: the Codex Python launcher could not start the configured Microsoft Store interpreter; fallback Python had no PyMuPDF. Therefore page count, native page text equality and raster appearance were not independently rechecked in this session. Tesseract was not available. No historical matching invoice hash was supplied. These are explicit Navya acceptance checks; no successful recognition is claimed. Existing `ocr-gates.py` is relevant scripted evidence only: it asserted approval blocked, reasoned rejection accepted, one PAYMENT_BLOCKED ledger row and zero reports under missing-engine conditions.

## Batch B6.2 — Reproducible OCR handover (2026-12-10)

Prepared handover artifacts in `%TEMP%\AOD-B6-OCR-Handover`: synthetic fixture copies, hash manifest, ground-truth note, selected B3 creation/gate scripts and saved result, and portable README. The acceptance run is pending on Navya's OCR-enabled workstation. Record OS, branch/commit, Python/Tesseract versions, OCR languages, executable, model configuration and hashes; then preserve raw OCR, structured result, evidence verdict, physical citations and isolated backend ledger/report checks. Scripted model behavior must be labelled separately from actual OCR and live LLM results.

No tests or application execution ran in this batch: PowerShell file/hash inspection only. `Get-Command` found no `pdftotext`, `pdfinfo` or `tesseract`. The targeted Python import failed (`ModuleNotFoundError: No module named 'fitz'`); the project venv launcher failed before startup. Do not spend time on interpreter troubleshooting. No full regression ran. B6 is NOT VERIFIED until successful OCR and required live research acceptance evidence exist. B1/B2 unpublished Stream B functionality must be integrated before claiming full-candidate acceptance; teammate-reported main results are not independently verified.

### Handover finalization — 2026-12-10

Corrected the documented gate invocation and separated prior missing-engine evidence from successful OCR acceptance. Added a PDF integrity/render script and a successful-OCR backend script that requires page-2 OCR success, records the actual saved verdict, fails on unexpected RELIABLE evidence, and checks approval/rejection plus isolated ledger/report outcomes. Its finish-only model is scripted and explicitly not live LLM evidence. Windows/macOS shell instructions point to the same fixture and correct positional arguments. Three scripts passed syntax compilation. The ZIP at `%USERPROFILE%\source\AOD-B6-OCR-Handover.zip` has SHA256 `DF03FAF808D35FCDBAC4CF0CB5741CA252786F622539E2493369DDB61CA0354D`; the archive contains exactly 13 intended entries and no runtime databases/caches/secrets. Python execution was available but PyMuPDF import failed, so page-level PDF inspection/render and actual OCR remain pending; no tests or dependencies were run/installed. Do not mark B6 VERIFIED.

## 2026-12-10 — B7.2–B7.3 integration candidate

The original workspace remains on `feature/sara/extraction-page-refs` at `a419f379eb4476f8026f1ad3fbdea6f18492184f` with the same 14 unstaged files. All 14 SHA256 hashes matched after integration. The verified reverse-applicable patch is `%USERPROFILE%\source\APMG-local-stream-b-B7.1-preserve.patch`, SHA256 `C5393348A8151BAC136725FFAB007EA3ED687731C746DF4751FF30C540BB8E42`.

Fetched main at `0af83e7b0e1aeed60dfef9da5a48ccc56cb2a155`. The uncommitted candidate is in `%USERPROFILE%\source\APMG-local-stream-b-integration` on `feature/sara/stream-b-integration-20261210` at that base. Reviewed hunks for six production files, two test files and six documentation files applied cleanly. The B1/B2 hunks in react.py, extract.py and pipeline.py occupy separate sections from the upstream changes. The preservation patch has no ReadArgs normalization hunk. The single shared B5 normalizer, upstream tests, OCR language selection, document-type fallback and cache version 2 remain in place. Benchmark inputs and settings are unchanged.

The project venv launcher exited 101 before importing Python modules. Targeted tests and full regression are pending. Use the existing original workspace venv from the integration root, set PYTHONPATH to the integration src and verify module paths, then run the B1/B2 targeted validation set above/in the evaluation plus tests/test_ocr_language_and_read_args.py using a fresh temporary AOD_HOME and pytest basetemp. Run the full tests directory only after targeted tests pass, with a second fresh AOD_HOME and basetemp. Retain the output, versions, timings and warnings. The reported upstream 334 tests and 24-package comparison remain teammate evidence.

B6 real OCR and live research acceptance remain pending on the combined candidate. Use the validated B6 archive and record the eventual candidate commit once authorized and created. B7 and publication remain pending. Review implementation and tests together, then review the documentation separately before authorizing commits and a feature branch PR.

## 2026-12-10 — B7.4 candidate review

Implementation and regression are complete for the tested candidate on feature/sara/stream-b-integration-20261210, based on 0af83e7b0e1aeed60dfef9da5a48ccc56cb2a155. The developer ran the suites in the existing PowerShell environment with Python 3.12.10 (64-bit AMD64) and pytest 9.2.0. PYTHONPATH and the verified imports for agent_on_duty, pipeline, evidence, react, check, extract and path_b resolved to integration src. Each suite used a separate temporary AOD_HOME and pytest basetemp.

The saved logs under %TEMP%\aod-b7-ce0fa44d760e410b9c16e792d5c58fc2 corroborate 166 passed in targeted/pytest.log (33.04 s, developer-reported wall time 34.3462973 s) and 356 passed in full/pytest.log (84.20 s, wall time 85.2625543 s). Both exited successfully with zero failures, one skip and one StarletteDeprecationWarning about httpx with starlette.testclient. The warning remains a dependency maintenance item. The 339 passes were the prior Stream B baseline. The 334 passes and unchanged extraction across 24 packages were teammate-reported main evidence. These counts do not measure benchmark accuracy.

The skipped test is test_ocr_language_and_read_args.py::test_mixed_invoice_keeps_native_text_and_ocr_page_evidence. It skips if Tesseract is unavailable or if the German language pack is unavailable. The logs omit the exact reason. Use pytest -rs on that node alone in the original test environment to distinguish the two conditions. Real OCR and live research acceptance remain outstanding.

Final review confirmed the original HEAD and 14 file hashes, the single shared B5 normalization, upstream OCR and cache changes, and unchanged benchmark inputs and settings. The reviewed diff is confined to the six B1/B2 modules, two test files and six documentation files. Publication requires authorization for the implementation and test commit, the documentation commit, and the feature branch push and PR. Supply the published candidate SHA to Navya with the existing B6 handover archive. Overall B6 and B7 remain open.

The executed commands used the original workspace's .venv interpreter. With PATH and PYTHONPATH set as described above, the targeted command was:

~~~powershell
$py = (Join-Path $env:USERPROFILE 'source\APMG-local-stream-b\.venv\Scripts\python.exe')
$run = (Join-Path $env:TEMP 'aod-b7-ce0fa44d760e410b9c16e792d5c58fc2')
$target = Join-Path $run 'targeted'
$full = Join-Path $run 'full'
$env:PYTHONPATH = Join-Path $PWD 'src'
$env:AOD_HOME = Join-Path $target 'home'
& $py -B -m pytest -p no:cacheprovider -q --basetemp (Join-Path $target 'pytest') tests/test_agent_completion.py tests/test_agent.py tests/test_extraction.py tests/test_ocr_failure_handling.py tests/test_ocr_language_and_read_args.py tests/test_path_a.py tests/test_path_a_scope.py tests/test_path_b.py tests/test_path_b_retrieval.py tests/test_calc.py tests/test_calc_round2.py tests/test_calc_edge_cases.py tests/test_evidence_reliability.py tests/test_post_approval_integration.py tests/test_benchmark_validation.py tests/test_workflow_api.py 2>&1 | Tee-Object (Join-Path $target 'pytest.log')
$env:AOD_HOME = Join-Path $full 'home'
& $py -B -m pytest -p no:cacheprovider -q --basetemp (Join-Path $full 'pytest') tests 2>&1 | Tee-Object (Join-Path $full 'pytest.log')
~~~

## B7.4 publication preparation

Implementation commit: 814ab6f3910261bdd7f0bec24b2029d0c3805179. Base: 0af83e7b0e1aeed60dfef9da5a48ccc56cb2a155. Feature branch: feature/sara/stream-b-integration-20261210. The documentation commit is separate. Targeted regression passed 166 tests in 33.04 s and full regression passed 356 tests in 84.20 s, each with zero failures, one skip and the known Starlette httpx warning. One real mixed-invoice OCR test was skipped. The exact runtime skip reason was not captured; the test's documented skip conditions are unavailable Tesseract or unavailable German OCR language data. Publication, team review, successful real OCR and live research acceptance remain outstanding.

## December 10 final publication and handover checkpoint

Stream A's retained implementation scope remains VERIFIED. Stream B implementation, integration, regression and feature branch publication are complete within their tested scope. Git verification confirmed that feature/sara/stream-b-integration-20261210 tracks the published remote feature branch at 9286933bc770fefc5fa4db34aef49afcf6df8c37. The implementation commit is 814ab6f3910261bdd7f0bec24b2029d0c3805179 and the integration base is 0af83e7b0e1aeed60dfef9da5a48ccc56cb2a155. The integration worktree was clean before these local checkpoint edits.

The developer confirmed creation of [PR #12](https://github.com/mohiyudheengulam-lgtm/APMG/pull/12), sending the teammate handover and delivering AOD-B6-OCR-Handover.zip. Team review and an approved merge remain pending. The archive SHA256 is DF03FAF808D35FCDBAC4CF0CB5741CA252786F622539E2493369DDB61CA0354D.

The developer confirmed the expected 14 intentionally preserved tracked modifications in APMG-local-stream-b on feature/sara/extraction-page-refs at a419f379eb4476f8026f1ad3fbdea6f18492184f. These files are a recovery copy. Keep the original workspace and %USERPROFILE%\source\APMG-local-stream-b-B7.1-preserve.patch through the December 22 demonstration. Patch SHA256: C5393348A8151BAC136725FFAB007EA3ED687731C746DF4751FF30C540BB8E42.

The corroborated targeted regression recorded 166 passed in 33.04 seconds. Full regression recorded 356 passed in 84.20 seconds. Each had one skip, zero failures and one known Starlette dependency warning, which remains deferred. Python 3.12.10 and pytest 9.2.0 were used with verified integration workspace imports. The skipped node was test_ocr_language_and_read_args.py::test_mixed_invoice_keeps_native_text_and_ocr_page_evidence. It requires Tesseract and German OCR language data. The exact runtime skip reason remains unresolved.

B6 and overall B7 remain open. On the exact published candidate, complete independent fixture integrity verification and real OCR acceptance. Return workstation and software details, Tesseract version and languages, physical-page OCR and extraction results, native financial controls, the saved reliability verdict, and payment authorization and supplier report gate outcomes. Record live research acceptance separately. Benchmark equivalence, PR review and approved merge, and ChatGPT project documentation synchronization remain pending.

Begin the next session with incoming teammate acceptance evidence and PR review feedback. Investigate new defects, failed acceptance criteria, changed team code or unresolved review findings. Prioritize acceptance, benchmark coordination, handover and demonstration preparation. Reuse the completed repository audit, B1/B2 implementation, B5 normalization, missing-engine investigation, B6 fixture preparation, integration, regression and publication evidence. Additional features require approval.

## 2026-12-12 — B6 teammate OCR evidence

Mohi reported these results for candidate `9286933bc770fefc5fa4db34aef49afcf6df8c37` on macOS with Tesseract 5.5.5, `eng` and `osd` installed, and `deu` absent. Both portable scripts initially failed their status check. Mohi reran with only the expected status changed from `"succeeded"` to `"success"`.

| Check | Teammate-reported result |
| --- | --- |
| Fixture | Hashes and structure passed. The invoice has two physical pages. Page 1 matches the native-text seed and page 2 is image-only. |
| Real OCR | Recognized `OCR row TEST-010 2 12.00 24.00` and `Net 24.00` on physical invoice page 2. Physical-page attribution was correct. |
| Evidence verdict | UNCERTAIN because structured OCR values remain unverified and reconciliation is partial. |
| Backend safeguards | Approval HTTP 409. Reasoned rejection HTTP 200 without a supplier report. Exactly one `PAYMENT_BLOCKED` ledger outcome and zero report versions. The gate used a scripted finish-only model. |
| Regression and benchmark extraction | 356 passed, 1 skipped. Extraction identical to main across 24 packages. Clean merge compatibility reported. |

Local checks confirmed the enum and verified archive contents and fixture SHA256 values. The reported PDF structure, OCR, backend, regression and benchmark results were supplied by Mohi. German OCR on the demo workstation and the live research matrix remain OPEN. The scripted gate provides backend policy evidence. Live LLM acceptance requires its own matrix evidence.

## 2026-12-13 — B6 portable script validation

Sara reported that the full SHA256 comparison for the permanent archive copy returned `True` against `D112605B3A44FBF7CD7CC7B62532DA942549CD60F1B5B36BCA7B3BDC71F94815`. Both `acceptance.py` and `successful_ocr_backend_gate.py` passed manual `py_compile` with exit code 0. No local OCR, live LLM or regression tests were executed during this validation.

The portable acceptance script correction is **VERIFIED** within the status comparison, archive and fixture integrity, and syntax validation scope. Mohi’s December 12 results remain teammate-reported execution evidence. German demo-workstation OCR and the live research matrix remain **OPEN**.

## Post-Benchmark Email Transmission

This feature follows the retained A01-A38 and M1-M6 evidence. By supervisor instruction, OCR, extraction and benchmarking are closed for this assignment. No OCR/extraction/RAG/OKF/model or benchmark source, input, or historical result changed. Earlier unverified OCR acceptance remains unverified.

A manager explicitly clicks **Send Email**. The backend accepts its manager token only in the Authorization header; the UI holds it in component memory for that action and clears it after use. It is not placed in a URL, browser storage, logs, or tracked configuration. The user-entered Gmail app password is read through masked PowerShell input into the API process environment only. SMTP is disabled by default, uses smtp.gmail.com:587 with certificate-verified STARTTLS and a timeout, and requires the exact current approved report/PDF hash, recorded payment block, rejection and confirmed recipient. Benchmark sources are refused by the workflow API; research and benchmark workers have no SMTP send call.

Each transmission has a durable reservation, stable Message-ID for that attempt, PDF SHA-256 and append-only status events. A fresh attempt is possible after definitive SMTP non-acceptance, including an explicit manager reconciliation backed by relay evidence. RESERVED or UNCERTAIN outcomes cannot be resent until a manager records ACCEPTED or NOT_ACCEPTED with a specific evidence reference. ACCEPTED advances the workflow only after acceptance evidence is stored. SMTP acceptance means relay acceptance and does not prove recipient delivery. Existing exported drafts prevent SMTP transmission. Pending/uncertain/accepted transmission records block report revisions and recipient changes.

Targeted test command: `python -m pytest tests/test_report_communication.py -q` (synthetic fake transport; never contacts Gmail). Latest targeted SMTP recovery/authorization/duplicate tests: 23 passed. Full Python regression: 366 passed, 1 skipped. Frontend `npm run build` and `npx tsc --noEmit` passed after `npm ci` installed 397 locked packages. Frontend validation uses `npm ci`, `npm run build`, and `npx tsc --noEmit`. No real email or Mailpit loopback email was sent in this assignment.

### Isolated Gmail demonstration setup (PowerShell)

Use a new temporary `AOD_HOME`; the repository package, results and model configuration remain outside the demo data directory. The generator creates synthetic packages and their contract library only under this isolated home. It does not run a benchmark evaluation. The existing local model service and installed Python virtual environment are reused.

```powershell
Set-Location C:\Users\saray\source\APMG-email
$env:AOD_HOME = Join-Path $env:TEMP ("aod-email-demo-" + [guid]::NewGuid().ToString("N"))
$env:PYTHONPATH = Join-Path (Get-Location) "src"
$python = "C:\Users\saray\source\APMG-final\.venv\Scripts\python.exe"
& $python scripts\dataset_generator.py --out (Join-Path $env:AOD_HOME "data\packages") --seed 83017
$case = Get-ChildItem (Join-Path $env:AOD_HOME "data\packages") -Directory | Where-Object {
  (Get-Content (Join-Path $_.FullName "ground_truth.json") -Raw | ConvertFrom-Json).expected_recommendation -ne "NO_DISCREPANCY"
} | Select-Object -First 1
$case.Name
function Set-MaskedProcessSecret([string]$Name, [switch]$RemoveSpaces) {
  $secure = Read-Host $Name -AsSecureString
  $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
  try {
    $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    if ($RemoveSpaces) { $plain = $plain.Replace(" ", "") }
    [Environment]::SetEnvironmentVariable($Name, $plain, "Process")
  } finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    $plain = $null
    $secure.Dispose()
  }
}
$env:AOD_SMTP_ENABLED = "true"
$env:AOD_SMTP_HOST = "smtp.gmail.com"
$env:AOD_SMTP_PORT = "587"
$env:AOD_SMTP_FROM = "agentonduty.apmg@gmail.com"
$env:AOD_SMTP_USER = "agentonduty.apmg@gmail.com"
$env:AOD_SMTP_TIMEOUT = "20"
Set-MaskedProcessSecret "AOD_SMTP_PASSWORD" -RemoveSpaces
Set-MaskedProcessSecret "AOD_MANAGER_TOKEN"
& $python -m uvicorn agent_on_duty.api:app --host 127.0.0.1 --port 8000
```

In another PowerShell window, launch the frontend on loopback:

```powershell
Set-Location C:\Users\saray\source\APMG-email\web
npm run dev -- --hostname 127.0.0.1
```

### Controlled demonstration steps

1. Open `http://127.0.0.1:3000/verify`, choose the printed generated package whose ground truth is discrepant, and run a verification using the existing local model.
2. In the saved verification, record the manager rejection so the payment block and discrepancy report are created. Open Report Review and approve the exact current report.
3. Confirm a controlled recipient mailbox you can inspect. Do not click **Export local email draft**; SMTP sending is intentionally blocked for previously exported drafts.
4. In Supplier communication, enter the manager name and masked manager token, then click **Send Email** once. Check the Message-ID/status in the app and relay logs. Treat ACCEPTED as Gmail relay acceptance only, not delivered/received.
5. Keep the reservation if the result is uncertain. Use the UI reconciliation only after checking Gmail relay evidence; choose ACCEPTED or NOT_ACCEPTED and enter a specific log/reference. Retry is enabled only after a definitive non-acceptance result.

### Evidence and limitations

`npm ci` installed 397 locked packages. `npm run build` and `npx tsc --noEmit` passed. Python tests use isolated databases and fake SMTP. Definitive failures can be retried only after the send path rechecks current approval, PDF hash, payment block and recipient. Uncertain/reserved cases require explicit evidence-based reconciliation; there is no automated retry. Gmail is not exercised by tests. Delete the temporary demo home after review if it is no longer needed. Keep all credentials out of project files and chat.



## Final SMTP acceptance - 2026-12-25

The controlled Gmail test was successful: delivery to the controlled test recipient, including the professional email and updated PDF, is **user-confirmed**. Separately, read-only inspection of the isolated AOD_HOME database confirmed a recorded SMTP `ACCEPTED` event, Message-ID `<aod-0286db4c7e554716acda3c295cd004ae@local.agent-on-duty>`, and a durable `SUPPLIER_SMTP_ACCEPTED` transition from `REPORT_APPROVED_AWAITING_DISPATCH` to `AWAITING_CORRECTED_INVOICE`. The transmission report hash matched the exact approved report hash; recipient confirmation was recorded for that same hash. The recipient address is intentionally omitted. Database evidence proves relay acceptance, while recipient delivery remains user-confirmed evidence rather than a conclusion from SMTP status alone.

The inspected synthetic case was PKG-002, verification `df86f5f8f85a`, Path B/OKF assisted. Per user-provided run evidence it used Qwen3:1.7B, finished in 19 seconds with 744 input tokens, 40 output tokens, 1/10 steps and zero invalid tool calls. The saved recommendation was a quantity discrepancy for BF-SK-M8x30 (expected 18, invoiced 20, impact 36.80; no currency is asserted here). The manager rejection and reason were recorded; `BLOCK_PAYMENT` and `DRAFT_DISCREPANCY_REPORT` each completed in one attempt. Report `DR-03de6b6aab6cb972ac07c295788aee8d` version 1 was approved at 16:07 Europe/Berlin (15:07 UTC in SQLite); the final workflow status is `AWAITING_CORRECTED_INVOICE`. All SQLite inspection was read-only. The verification JSON audit sidecar was not readable under the current filesystem permissions; therefore the detailed run metrics above remain user-provided and were not independently rechecked from that file. No email was resent. Existing duplicate-dispatch evidence includes `test_smtp_send_reserves_and_records_success`, `test_smtp_definitive_failure_allows_fresh_checked_retry`, and `test_smtp_uncertain_requires_evidence_reconciliation_before_retry`; full regression evidence is 367 passed, 1 skipped.

The runtime incident is resolved. Sara confirmed that stale backend PID 18124 was terminated and port 8000 released, then verified all four imports against the APMG-email worktree. Follow-up inspection found no listener on port 8000. The earlier stale-backend explanation is therefore confirmed; no presentation implementation change was needed for that incident. The report ID and exact import-path/runtime synthetic proof are recorded in the progress log.

Remaining limitations: the UI role selector is simulated and does not provide named-account authentication; SMTP actions additionally require the separate manager token. Supplier, invoice, purchase-order and currency fields remain unverified when absent from manager-published report evidence. Rejection comments are optional. A specific corrective action is not currently included in this PDF because none was entered in the report. SMTP `ACCEPTED` means relay acceptance and not confirmed recipient delivery. External transmission requires explicit manager authorization and a click on **Send Email**. No live mail was sent during this acceptance inspection.
