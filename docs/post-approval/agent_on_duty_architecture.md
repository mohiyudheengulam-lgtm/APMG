# Agent on Duty — Section 5 architecture and limitations

**Individual contribution:** Human-supervised post-verification workflow | **Status:** Implemented and verified on synthetic workstation cases through A35 | **Updated:** 2026-12-07

## 5.1 System boundary

The existing team pipeline reads procurement PDFs, links relevant contracts, and produces an audited recommendation. The individual contribution begins when that recommendation is saved under a workstation verification ID. A named human manager makes the decision. Deterministic local services then record the financial outcome and, for rejected invoices, manage the supplier report through a separate human dispatch attestation. Downstream execution uses stored findings, references, decisions and confirmations. It makes no retrieval or model calls.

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

A saved workstation verification in manager review is eligible for one final invoice decision. Approval requires a finished verification and a recommendation. Failed and step-limited runs support reasoned rejection or override. A manager supplies a reviewer name and selects approval, rejection or override. Authorization requires manager-confirmed supplier, invoice, exact decimal payable amount, currency and an evidence reference. A flagged approval and an override require written justification. Rejection records a payment block. A finished verification with a consistent stored recommendation containing at least one schema-valid finding follows the report path. Other rejections retain the REJECTED decision and enter INTERNAL_REVIEW with only a block intent. Override records a payment hold on the internal review path. Block and hold carry no payable amount.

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
