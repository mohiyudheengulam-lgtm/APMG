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
| A38 / M6 | **IN_PROGRESS.** Local final integration validation and the demo handover are complete. Sara's review and teammate coordination are pending before any publication work. |

At this historical checkpoint, finished-run OCR warning policy was open. Batch 4B superseded that policy. Live model, OCR and comparative benchmark runs, external dispatch, real payment and the deferred features are outside this acceptance result. Workstation roles remain simulated. Legacy databases with ambiguous provenance require recovery of trusted companion files before initialization.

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

**Acceptance reassessment.** A06-A13 pass the current synthetic evidence, authorization, audit and retry checks. A14-A20 pass the report and dispatch lifecycle. A21-A26 pass legacy migration, guarded transitions, history and UI persistence. A34-A35 pass the EV selector mapping and current regression. A37 documentation is current. Earlier baseline and design evidence remains in place. A27-A33 and A36 remain deferred. A38 and M6 remain IN_PROGRESS pending review and coordination. Research row/page attribution and structured OCR reconciliation remain Stream B work. Live benchmarking and publication were outside this run.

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
