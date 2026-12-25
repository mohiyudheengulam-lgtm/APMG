# Agent on Duty — Section 5 architecture and limitations

**Individual contribution:** Post-verification workflow, extraction provenance and evidence integration | **Updated:** 2026-12-13

**Historical checkpoint (2026-12-09):** Stream A A38/M6 remains VERIFIED for the retained MVP scope and PR #10 is merged. Stream B B1–B5 implementation, testing and publication scopes are complete; B5 commit `30b409e2467cdd8fd26e10d05379b53fb0f33402` is published and PR #11 was created. Review/merge, B6 live acceptance and successful OCR recognition, and B7 final integration/handover remain OPEN. Earlier “remaining Stream B work” and pending coordination statements below are dated technical context, not a newer status. See the [end-of-session checkpoint](agent_on_duty_progress.md#2026-12-09--end-of-session-checkpoint).

**Current status (2026-12-13):** Stream A is VERIFIED through A38/M6 for the retained scope and PR #10 is merged. Stream B is published in PR #12 and its portable OCR script correction is VERIFIED within its correction and validation scope. B6 remains OPEN for German demo-workstation OCR and live research acceptance. Overall B7 remains OPEN for PR review, approved merge, benchmark baseline agreement and handover closeout. See [integrated validation](#integrated-validation--2026-12-13).

## 5.1 System boundary

The existing team pipeline reads procurement PDFs, links relevant contracts, and produces an audited recommendation. The Stream A workflow begins when that recommendation is saved under a workstation verification ID. Section 5.6 describes the Area 2 contribution at the extraction and evidence boundary. A named human manager makes the decision. Deterministic local services then record the financial outcome and, for rejected invoices, manage the supplier report through a separate human dispatch attestation. Downstream execution uses stored findings, references, decisions and confirmations. It makes no retrieval or model calls.

```mermaid
flowchart LR
  subgraph Team["Existing team verification"]
    P["Invoice, PO and goods receipt PDFs"] --> E["PyMuPDF extraction and optional OCR"]
    C["MSA and guideline library"] --> R["Path A FAISS RAG or Path B OKF"]
    E --> R
    R --> V["Local Ollama verifier"]
    V -->|"Workstation run"| W["Saved recommendation and verification ID"]
  end
  subgraph Local["Individual post-verification workflow"]
    W --> API["FastAPI workstation guards"]
    UI["Next.js manager and procurement controls"] <-->|"Read state and submit human actions"| API
    API --> S["Deterministic actions, report and communication services"]
    S --> DB["SQLite decisions, ledger, versions and history"]
    S --> F["Local PDF and unsent EML"]
    F --> H["Human mail client"]
    H -->|"Separate human attestation"| UI
  end
  B["Existing benchmark runner"] -->|"Path A and Path B"| R
  V -->|"Benchmark run"| T["Separate results, audit and manifest"]
```

| Responsibility | Implementation reference |
| --- | --- |
| Existing ingestion and verification | [`api.py`](../../src/agent_on_duty/api.py) `upload()`, `create_job()` and `_worker()` feed [`pipeline.py`](../../src/agent_on_duty/pipeline.py) `verify()`. [`extraction/extract.py`](../../src/agent_on_duty/extraction/extract.py) `extract_package()` uses PyMuPDF and optional Tesseract fallback. [`contracts.py`](../../src/agent_on_duty/contracts.py) `matching()` and `pipeline.linked_contracts()` supply referenced agreements or guidelines when the package lacks that kind of document. |
| Existing retrieval and recommendation | `pipeline.prepare()` and `retrieval_for()` select [`PathAIndex`](../../src/agent_on_duty/retrieval/path_a.py) (FAISS and local `nomic-embed-text`) or [`PathBBundle`](../../src/agent_on_duty/retrieval/path_b.py) (OKF bundles and navigation). [`agent/react.py`](../../src/agent_on_duty/agent/react.py) `Verifier.verify()` produces the recommendation, and [`audit/store.py`](../../src/agent_on_duty/audit/store.py) `RecommendationWriter.save()` persists verification metadata and the JSON audit trace. |
| Human decision and ledger | `store.approve()` persists sign-off and intended actions. [`audit/actions.py`](../../src/agent_on_duty/audit/actions.py) `decide_and_run()`, `run_pending_actions()`, `confirm_missing_payment()` and `retry_action()` execute and recover the committed actions. |
| Report and supplier communication | [`audit/reports.py`](../../src/agent_on_duty/audit/reports.py) `create_draft()`, `render_pdf()`, `preview_report()` and `approve_report()` manage exact PDF bytes. [`audit/revisions.py`](../../src/agent_on_duty/audit/revisions.py) `request_revision()`, `prepare_revision()` and `publish_revision()` create version history. [`audit/communication.py`](../../src/agent_on_duty/audit/communication.py) `confirm_recipient()`, `export_email_draft()`, `download_email_draft()` and `confirm_dispatch()` track local export and attestation. |
| Durable status and migration | `store.connect()` installs the workstation schema. [`audit/workflow.py`](../../src/agent_on_duty/audit/workflow.py) `require()`, `record_event()` and `migrate()` enforce transitions and preserve legacy evidence. |

## 5.2 Decision, report and dispatch lifecycle

A saved workstation verification in manager review is eligible for one final invoice decision. Approval requires a finished verification, a recommendation and a saved RELIABLE evidence verdict. Failed and step-limited runs support reasoned rejection or override. A manager supplies a reviewer name and selects approval, rejection or override. Authorization requires manager-confirmed supplier, invoice, exact decimal payable amount, currency and an evidence reference. A flagged approval and an override require written justification. Rejection records a payment block. A finished verification with a consistent stored recommendation containing at least one schema-valid finding follows the report path. Other rejections retain the REJECTED decision and enter INTERNAL_REVIEW with only a block intent. Override records a payment hold on the internal review path. Block and hold carry no payable amount.

```mermaid
stateDiagram-v2
  [*] --> PENDING_MANAGER_REVIEW
  PENDING_MANAGER_REVIEW --> PAYMENT_AUTHORIZATION_PENDING: Manager approves
  PAYMENT_AUTHORIZATION_PENDING --> RESOLVED: Unique local authorization recorded
  PENDING_MANAGER_REVIEW --> INTERNAL_REVIEW: Manager overrides or rejects without reliable findings
  PENDING_MANAGER_REVIEW --> REPORT_DRAFT_PENDING: Manager rejects with reliable findings
  REPORT_DRAFT_PENDING --> REPORT_AWAITING_APPROVAL: Block and draft ready or revision published
  REPORT_AWAITING_APPROVAL --> REPORT_APPROVED_AWAITING_DISPATCH: Manager approves current PDF
  REPORT_AWAITING_APPROVAL --> REPORT_DRAFT_PENDING: Manager requests revision
  REPORT_APPROVED_AWAITING_DISPATCH --> REPORT_DRAFT_PENDING: Manager requests revision
  REPORT_APPROVED_AWAITING_DISPATCH --> AWAITING_CORRECTED_INVOICE: Human confirms dispatch
```

An override or rejection without a draft intent enters `INTERNAL_REVIEW` when the decision commits. The hold or block is tracked as a durable action. Action failure is visible on the action record. Recipient confirmation and export leave the workflow status unchanged.

The PyMuPDF renderer projects saved findings and source coordinates into a PDF with a stable report ID, version and SHA-256. It preserves recorded decimal precision, identifies missing values and excludes internal rationale and reviewer details. The manager previews and approves the exact current `report_id`, `version` and `sha256`. A manager can request revision, either named role can prepare allowed supplier-facing edits and a manager publishes a new immutable version. Earlier bytes and approvals remain in history. Publication returns the workflow to report approval, and an open revision blocks supplier communication.

After approval, a named manager or procurement reviewer confirms one recipient and exports an unsent local `.eml` with the exact approved PDF attached. Guards recheck the payment block, current approval, artifact hashes and revision/dispatch state. A separate human action records the dispatch attestation against that version, recipient and export hash. It closes revisions and advances to `AWAITING_CORRECTED_INVOICE`.

## 5.3 Persistence and workstation integration

- **Transactions and recovery.** The decision transaction commits sign-off, any supplied first payment confirmation, the initial transition and pending action intents. Actions run after commit. Rejection attempts the block in a separate transaction before the draft. SQLite write locks serialize mutations. Each successful durable operation commits its outcome, event and applicable status transition together. A recoverable failure can leave a visible `FAILED` action. An interrupted or rolled-back attempt can leave `PENDING`. A named manager can retry the same action ID, including a failed block or hold on an incomplete verification. The workstation decision transaction also marks its JSON projection pending. After commit, the store projects the decision onto the matching original trace and replaces the file atomically. Missing, unreadable or invalid traces leave the pending marker in SQLite. The decision service still runs eligible actions, and both the write response and workflow detail expose the persistent warning. The local repair helper reuses the saved decision and clears the marker only after successful projection. See the [repair procedure](agent_on_duty_business_workflow.md#repair-an-audit-json-projection).
- **History and artifact integrity.** `results/app/aod.sqlite` stores decisions, action states, confirmations, ledger rows, report versions, approvals, supplier communication and append-only `workflow_events`. Events capture actor, selected role, time, reason, operation reference and applicable old/new status. Migration preserves historical evidence and derives status from durable records where possible without creating historical actions. The Batch 2 upgrade puts eligible undecided records into manager review, installs updated transition guards and preserves recorded decisions and events. It also installs the Batch 1 audit synchronization marker table when opening an older workstation store that lacks it. PDF and email publication stages bytes and refuses overwrite. If a file survived a database rollback, retry adopts it only on a hash match. A conflicting or changed artifact blocks the affected operation.
- **Report labels and artifact paths.** Draft and revision rendering share display-label validation and accept business punctuation such as slash and section sign. The rendering layer checks glyph coverage. Artifact coordinates use a generated report ID and version, independent of evidence labels, with existing path and hash checks.
- **Duplicate protection.** A logical action is unique for its verification and action type. Authorization is also unique across the local workstation ledger for the normalized supplier and invoice pair. Completed operations return the recorded result where replay is supported. Report versions, exports and dispatch have their own uniqueness and integrity checks.
- **HTTP and UI.** [`api.py`](../../src/agent_on_duty/api.py) gates workstation scope, identity fields, role and state. `GET /api/workflows`, `/{vid}` and `/{vid}/history` under that prefix provide filtered list, detail and history. Under `/api/verifications/{vid}`, the API exposes actions, decision, payment confirmation, action retry and guarded report preview, approval, revision and communication. The Next.js [list](../../web/src/app/verifications/page.tsx) and [detail](../../web/src/app/verifications/view/page.tsx) pages use persisted workflow state. [`DecisionForm`](../../web/src/components/decision.tsx) and [`ReportReview`](../../web/src/components/report-review.tsx) integrate [revision](../../web/src/components/report-revision.tsx) and [communication](../../web/src/components/report-communication.tsx) controls. [`useWorkflowRole()`](../../web/src/components/shell.tsx) provides the simulated role. Legacy Streamlit directs decision writers to the web workstation.

## 5.4 Local setup and launch

From the repository root, use Python 3.12 or later, uv, and Node/npm. A35 used Python 3.12.10 and Node 26.13.1. Install the existing locked project dependencies once per checkout. These commands were checked against [`pyproject.toml`](../../pyproject.toml), [`web/package.json`](../../web/package.json), [`web/next.config.ts`](../../web/next.config.ts), [`scripts/dev.sh`](../../scripts/dev.sh) and the [team setup guide](../../SETUP.md). A37 performed documentation checks only. The A35 browser run used the separate loopback fixture and hash-matched static build.

```powershell
# Repository root, once per checkout
uv sync --locked
Push-Location web
npm.cmd ci
Pop-Location

# Terminal 1, repository root
uv run uvicorn agent_on_duty.api:app --host 127.0.0.1 --port 8000 --timeout-keep-alive 75

# Terminal 2, repository root
Set-Location web
npm.cmd run dev -- --port 3100
```

Open `http://localhost:3100`. Next.js proxies `/api` to `http://127.0.0.1:8000` by default. In Bash, use `npm ci` in `web/`, then `bash scripts/dev.sh` from the root after Python setup. Run in development mode with `AOD_EXPORT` unset. [`paths.py`](../../src/agent_on_duty/paths.py) defaults to checkout-local `data/` and `results/`. Set `AOD_HOME` before starting the API if using an isolated data root. Workstation audit and report files live under `results/app/audit/` and `results/app/reports/` within that root.

For live verification, start local Ollama and make `qwen3:1.7b` and `nomic-embed-text` available using `ollama pull`. Tesseract on PATH enables the optional OCR fallback. Use synthetic packages supplied to the workstation for demonstrations. For a model-free reproduction of the post-verification workflow, the [A35 evaluation record](agent_on_duty_evaluation.md#common-a35-evaluation-record) gives the existing fixture selectors, commands, browser provenance and hashes. The packaged alternative uses the repository's [`scripts/build_app.sh`](../../scripts/build_app.sh) and the [`agent-on-duty` CLI](../../src/agent_on_duty/cli.py) to serve the bundled static UI and API on loopback port 8000.

## 5.5 Evidence, integration and limitations

**A35 verified the individual workflow.** At `02f8e15da804b5f44d3826b36ca36ba38dd26301` with the uncommitted clean-approval assertion, **192 backend tests passed**, **EV01–EV12 passed**, and **six connected Chrome checkpoints passed**. The browser demo verified the exact approved attachment and a separate simulated dispatch attestation using local artifacts. Retrieval path and effective mode were **NOT APPLICABLE** to those workflow fixtures. Historical M1–M4 evidence and new A35 results are recorded separately. [Evaluation and evidence](agent_on_duty_evaluation.md)

**Database identity and benchmark boundary.** The audit store records a workstation or benchmark identity in SQLite's application ID. The workstation identity also requires the configured results/app/aod.sqlite location without a benchmark manifest. Workflow connections require both. The benchmark identity persists after a move or rename, and the store rejects a benchmark with workflow tables or a marker that conflicts with its location. Benchmark evidence and evaluation use read-only connections. Only the explicit benchmark recommendation writer inserts verification records, and it uses the core schema without workflow migrations.

**Initialization and legacy classification.** Workstation verification setup and the benchmark runner explicitly request the intended identity before writing. A legacy workstation needs a matching saved app trace and no conflicting benchmark provenance. A legacy benchmark needs its original benchmark manifest, compatible audit evidence and no workstation workflow storage. Classification precedes marking or migration. Unknown or conflicting stores require the original database and trusted companion evidence to be recovered. The migration preserves verification, decision, report and audit data, including OCR metadata. Benchmark migration records the identity only. Existing benchmark settings and scoring are unchanged.

**Shared-code coordination before merge.** Review the new audit-store connection contract and API/Streamlit source routing with the workstation owners. Coordinate with the benchmark and OCR owners on the shared runner, evaluator and OCR sensitivity entry points. Confirm each existing run keeps its database and original manifest together and verify the tag reservation and legacy reopening in their disposable copies. The shared benchmark and OCR settings, measurement conditions and retrieval remain as recorded in prior evidence. The integrated comparative benchmark still requires an agreed frozen baseline and matched Path A and Path B conditions. Historical A35 and A38 results remain in the evaluation record.

| Limitation | Scope |
| --- | --- |
| Identity and money movement | Roles and reviewer names are self-declared. Backend role checks model workflow permissions. The ledger records local authorization, block or hold. Real login, access control and payment execution are outside the MVP. |
| Supplier communication | The app produces a local draft. The reviewer sends through a separate mail client and attests to dispatch. Delivery is unverified. The first confirmed recipient is fixed per report version. Recipient replacement and resending await policy. |
| Duplicate matching | Matching uses Unicode normalization, case folding and alphanumeric supplier/invoice keys in one workstation database. It may group punctuation variants and miss aliases, differently entered IDs, incomplete legacy evidence and authorizations on other workstations. Conflicts require human review. |
| Source documents | Report versions pin saved evidence and generated output. Upstream package and contract files remain mutable. Reviewers must check cited claims against the source documents. Revision-specific source storage and retrieval invalidation are deferred. |
| Deferred work | Corrected invoice processing and re-verification (A27–A33) and workflow KPI measurement (A36) are deferred. `AWAITING_CORRECTED_INVOICE` is a stopping point. |

[Business rules and transition reference](agent_on_duty_business_workflow.md) · [Task and evidence log](agent_on_duty_progress.md)

### Batch 4 final integration evidence

The [Batch 4 validation](agent_on_duty_evaluation.md#a38-review-remediation--batch-4-final-integration-validation) exercises the calculator-to-report path, saved OCR evidence, legacy migration and isolation of moved benchmark databases. It also verifies the original Chrome lifecycle and remediation checks against a fresh locked static export. Shared store, workstation and benchmark entry points require the teammate coordination described above before merge.

### Workstation evidence reliability

The workstation writes a structured evidence verdict with reason codes and available document/page references in the verification row. A separate workstation-only schema upgrade adds the column. Old or unreadable verdict values resolve to UNCERTAIN. The audit JSON mirrors a new verdict for inspection, and the decision, payment confirmation, runner, retry and report generation guards use the SQLite snapshot.

The pipeline adapts Stream B's typed record completeness and assisted fallback, physical row and surcharge citations, and Path B text fallback and source-page display. Workstation indexes use a separate namespace. The normal benchmark runner keeps its existing cache namespace, OCR measurements and retrieval settings. Research submission still lacks independent per-row page attribution. The verdict conservatively checks research submissions against extracted rows and rejects unsupported multipage finding citations. OCR text retrieval does not by itself establish structured OCR row fidelity.

Coordinate the extraction and citation behavior with the extraction, calculator and retrieval owners, and coordinate the new SQLite and API fields with workstation owners. Validate future benchmark use on its own agreed snapshot.

### Batch 4C handoff

Batch 4C retains the workstation-only evidence verdict and index namespace. Remaining Stream B work is trusted per-row provenance in research submissions and structured OCR reconciliation. Keep the integrated OCR metadata and existing benchmark settings when coordinating those changes. [Final regression record](agent_on_duty_evaluation.md#a38-batch-4c-final-integration-regression)

### Batch 5B review findings

The workstation evidence assessor uses existing package and library linkage plus recorded OCR provenance. Required missing or ambiguous agreement evidence leaves the verdict uncertain. It does not change benchmark selection or retrieval settings. The verification list exposes the saved evidence status so the default Approvals filter can include unflagged cases that need review.

### Stream B research-mode provenance

The workstation verifies each submitted item identifier and its quantity, price and total against one structured row in the identified document. Surcharges match by printed label and amount. Path A requires all native text chunks for the matched physical page to have been retrieved. Path B uses the physical page metadata of the rendered structured rows. Coverage from the current model response becomes eligible on the next response. Ambiguous matches and uncovered pages fail submission. Research records carry row and charge pages through calculator inputs and saved submission evidence. Disallowed surcharge findings cite the invoice charge page and the separately retrieved contract clause page.

The workstation verdict verifies the submitted references against the structured records and retrieval evidence before the existing workflow gates use it. Partial Path A pages and records lacking structured evidence can require internal review. OCR reconciliation remains B2. The benchmark submission path and corpus retain their existing behavior.

### B1 review before B2

Path A's full-page chunk check conflates missing row evidence with missing unrelated page content. Path B exposes row fields together in one structured concept. Both use a private extracted package to validate submissions. That package can corroborate or veto a match, including by detecting duplicates on unretrieved pages. It cannot itself satisfy the retrieval coverage gate. Review a common row-level acceptance rule grounded in retrieved text or structured rows, with offline extraction reserved for corroboration and ambiguity checks. Keep benchmark settings frozen.

### B1 correction and B2 OCR cross-check

Both workstation paths now require complete row evidence on the matched physical page. Path A looks for a geometric native-row witness, or an explicit same-line row, in a retrieved chunk. Path B requires the rendered citation with the complete matching row or charge. Page metadata by itself supplies no row coverage. Private extraction ties the row to typed values and can veto ambiguous attribution. The benchmark entry point retains its existing behavior.

B2 compares explicit OCR item-and-value rows, surcharge labels and amounts, and applicable printed net, VAT and gross against structured evidence and control checks. Reconciliation reasons identify the physical page and classify it as reconciled, partial, conflicting or unreadable. An ambiguous number, duplicate row, split association or missing corroboration keeps the evidence partial. Printed totals are used as controls and are never filled from arithmetic. OCR-only PDFs without independently usable structured rows remain partial. Even agreement leaves successful OCR uncertain because text agreement does not independently establish accuracy. Assisted preloading and research retrieval keep their separate roles.

## 5.6 Area 2 extraction and evidence architecture

### Extraction and physical provenance

The workstation starts with procurement PDFs and any linked agreement or purchasing guideline. PyMuPDF reads the native word layer and page text. Document classification identifies the invoice, purchase order and goods receipt. Table extraction uses physical word positions and column labels to associate item identifiers with quantities, prices and line totals. The printed-total check reads labeled values and compares them with the structured lines, surcharges and applicable VAT arithmetic. Totals absent from the source remain absent. The typed records retain original document filenames and one-based physical pages for rows and charges. Record order and concept filenames do not determine citation pages.

### Pipeline and retrieval integration

The workstation pipeline checks for one usable typed record of each required kind. Assisted mode preloads those records when the extraction checks pass. If they fail, verification falls back to research with a diagnostic. In research mode the verifier requires row-level evidence from prior retrieval. Path A searches physical-page chunks in a FAISS index. The full row must be visible within a returned fragment, supported by a native geometric-row witness or an explicit same-line row. The rest of the physical page can be omitted. Path B reads OKF concepts and requires the returned rendering to show the matching item and values or surcharge and amount with its physical page. Concept page metadata alone cannot support a submission. Private extraction can corroborate a match or expose duplicates and conflicts. The retrieved row remains necessary. The calculator carries those references into findings, with separate invoice and governing-clause citations for surcharges.

### Shared read-tool argument normalization

A model can emit valid outer tool-call JSON while serializing the inner filename array as a JSON string. Path B previously treated the whole string as one filename. At the shared tool-call validation boundary, `ReadArgs._normalise()` tries JSON decoding for bracket-prefixed strings in `paths` and `path`. It substitutes the decoded list only when every element is a string. Malformed JSON and mixed-type arrays retain their original scalar representation and follow the existing validation and retrieval behavior. Native lists, scalar filenames and supported dictionary inputs retain their existing handling. The combined five-file limit and bundle retrieval safeguards still apply.

B5 lets Path B resolve each intended filename when the model serializes the array as a string. B1 then requires retrieved evidence of the matching row or charge on its physical page before the workstation accepts a research submission. B2 records whether OCR evidence reconciles with structured values and printed controls. The Stream A workflow uses the saved workstation verdict to gate local payment authorization and new supplier drafts. The shared B5 parser also applies to benchmark tool calls that use `ReadArgs`. Workstation row checks, reconciliation and authorization gates remain workstation-specific. Benchmark inputs, retrieval settings, scoring, index namespace and store identity retain their existing behavior. B5 fixes argument interpretation. Any improvement in live retrieval accuracy requires measured evidence from completed runs.


### OCR reconciliation and reliability

Pages without native text enter the local OCR fallback when image or drawing content is present. Tesseract runs on a 300 DPI raster using page segmentation mode 6. The pipeline retains physical page, text and explicit OCR status. It distinguishes engine failure or unavailability from a blank page. The workstation compares explicit same-line OCR item/value rows, surcharge labels and amounts, and applicable printed controls with same-page structured evidence and document-level arithmetic where applicable. It records reconciled, partial, conflicting or unreadable results. Plain OCR text may lack column geometry or independent structured corroboration. OCR-only rows in that condition remain partial. Missing or ambiguous values are not manufactured, and successful recognition or matching values alone cannot establish source accuracy.

The workstation persists the recommendation, references, OCR diagnostics and reliability verdict through its dedicated writer. Required unreadable OCR is unreliable. Required successful OCR stays uncertain without independent accuracy evidence. Ambiguous contract applicability, unsupported submissions or citations, and missing evidence continue to prevent a reliable verdict. The persisted verdict gates payment authorization and creation of new supplier drafts. Reasoned human review remains available. The frozen benchmark retains its own retrieval behavior, index namespace and store identity.

### Historical validation limits — B3/B4

The B3 backend suite and deterministic extraction and calculator checks passed. The live research matrix did not establish recommendation or authorization acceptance. The observed 100-second timeout was imposed by the test harness, not an established application timeout. Fallback-model runs were smoke tests only: Path A stopped before submission and Path B exhausted its turns on malformed read arguments. Live research acceptance remains inconclusive. Successful OCR-engine recognition remains unverified because Tesseract was unavailable. The existing mixed fixture demonstrated the application's missing-engine behavior and saved safeguards. Source geometry, repeated rows, unsupported layouts and lack of independent OCR corroboration can all limit automation. See the [B3 evidence](agent_on_duty_evaluation.md#batch-b3-integrated-regression-and-workstation-smoke-tests) and [B4 blocker assessment](agent_on_duty_evaluation.md#batch-b4-blocker-assessment).

The existing mixed-invoice fixture root for teammate testing is `%TEMP%\aod-b3-14f0a822ccce4cc08fff0fd7909ebe47`; locating and verifying the fixture is the next unfinished task. Do not infer successful OCR recognition from the prior missing-engine safeguard.

### Integrated validation — 2026-12-13

- **Stream A.** The retained workflow is VERIFIED through A38/M6 and PR #10 merged at `a419f379eb4476f8026f1ad3fbdea6f18492184f`.
- **Stream B candidate.** Implementation commit `814ab6f3910261bdd7f0bec24b2029d0c3805179` is included in published acceptance candidate `9286933bc770fefc5fa4db34aef49afcf6df8c37`. December 10 targeted regression recorded 166 passed and one skipped. Full regression recorded 356 passed and one skipped. [Candidate review](agent_on_duty_evaluation.md#2026-12-10--b74-candidate-review)
- **December 12 teammate evidence.** Mohi reported English OCR recognition of the expected row and net amount on physical invoice page 2 on macOS, with correct page attribution and an UNCERTAIN verdict because structured values were unverified and reconciliation was partial. The scripted backend gate blocked approval with HTTP 409, allowed reasoned rejection with HTTP 200 without a supplier report, and recorded one PAYMENT_BLOCKED outcome and zero report versions. [Teammate evaluation](agent_on_duty_evaluation.md#2026-12-12--b6-teammate-ocr-evidence)
- **December 13 portable package validation.** The two status comparisons use `"success"`. Archive comparison confirmed the two intended changes and all fixture hashes. Sara reported a matching SHA256 for the permanent copy and exit code 0 from `py_compile` for both scripts. The acceptance script correction is VERIFIED within this scope. [Manual validation](agent_on_duty_evaluation.md#2026-12-13--b6-portable-script-validation)

German OCR on the demo workstation and the four-run live research matrix are pending. The historical B3/B4 limits above and the macOS and scripted results describe distinct runs. Overall B6 and B7 remain OPEN.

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

The inspected synthetic case was PKG-002, verification `df86f5f8f85a`, Path B/OKF assisted. Per user-provided run evidence it used Qwen3:1.7B, finished in 19 seconds with 744 input tokens, 40 output tokens, 1/10 steps and zero invalid tool calls. The saved recommendation was a quantity discrepancy for BF-SK-M8x30 (expected 18, invoiced 20, impact 36.80; no currency is asserted here). The manager rejection and reason were recorded; `BLOCK_PAYMENT` and `DRAFT_DISCREPANCY_REPORT` each completed in one attempt. Report `DR-03de6b6aab6cb972ac07c295788aee8d` version 1 was approved at 16:07 Europe/Berlin (15:07 UTC in SQLite); the final workflow status is `AWAITING_CORRECTED_INVOICE`. All SQLite inspection was read-only. No email was resent. Existing duplicate-dispatch evidence includes `test_smtp_send_reserves_and_records_success`, `test_smtp_definitive_failure_allows_fresh_checked_retry`, and `test_smtp_uncertain_requires_evidence_reconciliation_before_retry`; full regression evidence is 367 passed, 1 skipped.

The runtime incident is resolved. Sara confirmed that stale backend PID 18124 was terminated and port 8000 released, then verified all four imports against the APMG-email worktree. Follow-up inspection found no listener on port 8000. The earlier stale-backend explanation is therefore confirmed; no presentation implementation change was needed for that incident. The report ID and exact import-path/runtime synthetic proof are recorded in the progress log.

Remaining limitations: the UI role selector is simulated and does not provide named-account authentication; SMTP actions additionally require the separate manager token. Supplier, invoice, purchase-order and currency fields remain unverified when absent from manager-published report evidence. Rejection comments are optional. A specific corrective action is not currently included in this PDF because none was entered in the report. SMTP `ACCEPTED` means relay acceptance and not confirmed recipient delivery. External transmission requires explicit manager authorization and a click on **Send Email**. No live mail was sent during this acceptance inspection.
