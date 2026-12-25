# Agent on Duty — Business workflow and architecture reference

**Version:** 2.3 | **Updated:** 2026-12-13 | **Status:** Retained Stream A workflow verified through A38/M6. Stream B candidate published in PR #12. B6 and overall B7 remain OPEN. See the [December 13 implementation status](#current-implementation-status--2026-12-13).

## 1. Scope and existing integration

The existing workflow takes a document package through extraction, RAG or OKF retrieval, verification and an audited recommendation. PO means purchase order, GR means goods receipt, and MSA means master service agreement. The new workflow starts from a saved workstation verification and ends at local payment authorization, internal review or confirmed supplier dispatch. Existing verification ID identifies the workflow record.

A03 mapped `audit/store.py` and its human-only `approve()` decision writer, `api.py` and the Next.js decision surfaces, legacy Streamlit's direct call to `approve()`, and `schemas.py` finding and source evidence. The implementation reuses these interfaces and keeps benchmark runs and benchmark databases outside downstream workflow writes. Uploads, queue, pipeline.py, extraction and retrieval remain existing team functionality. See the [Section 5 architecture and limitations](agent_on_duty_architecture.md) for the component map and local launch procedure.

## 2. Human decisions and permissions

Use a manager/procurement role picker and a required reviewer name. Both are simulated, self-declared and unauthenticated. The backend validates role values and operation permissions on every consequential request. These checks enforce the demo workflow and provide no identity or user access guarantees. Next.js is the primary workflow UI. Legacy Streamlit directs manager decisions, payment confirmation and retries to the guarded web workstation. The agent can only recommend.

| Operation | Manager | Procurement |
| --- | --- | --- |
| Authorize, reject or override invoice | Yes | |
| Confirm payment identity, amount and currency | Yes | |
| Approve exact report version and hash or request and publish revisions | Yes | |
| View workstation workflow, submit evidence or prepare proposed report edits | Yes | Yes |
| Confirm recipient, export approved artifacts and confirm actual dispatch | Yes | Yes |
| Retry a failed or interrupted post-decision action | Yes | |

The manager-only retry and report-change request are conservative MVP defaults. Preparing an edit never grants report approval. Keep initial verification entry points as they are.

| Decision | UI action and effect |
| --- | --- |
| APPROVED | **Authorize payment (local)** records local payment authorization. Bank payment is outside scope. A flagged approval requires written justification and confirmed payment amount. |
| REJECTED | **Reject and draft discrepancy report** records a local payment block. A finished run with reliable saved findings also creates a draft report. Other rejections route to internal review. |
| OVERRIDDEN | **Override and hold for internal review** requires a reason, holds payment and routes to internal review. |

A manager can decide a saved workstation verification that is pending human review. Approval requires a finished run with a recommendation. A failed or step-limited verification permits only rejection or override, both with a written reason. Partial findings from those runs cannot authorize payment or feed a supplier report. Keep superseded when known, benchmark and already-decided runs ineligible. Require human confirmation of missing or unreliable supplier, invoice identifier, currency, payable total and recipient when the operation depends on them. Preserve original values and confirmation provenance. Treat source defaults and filename-derived identifiers as unverified. Keep discrepancy impact separate from invoice amount.

## 3. Persistence and action execution

### Database initialization and recovery

The workstation writes decisions only to its identified database under results/app/aod.sqlite. The identity is stored in the database itself. Moving a benchmark database or removing its neighboring manifest cannot make it a workstation database. Benchmark evidence can be viewed through its benchmark source, and the benchmark runner writes only verification records under the selected benchmark tag. The tag app is reserved for the workstation.

Initialize a new database through the normal workstation verification entry point or the benchmark runner. For a legacy workstation, keep the original database and audit directory together so the store can verify the saved app provenance. For a legacy benchmark, keep the original manifest and any audit evidence together with the database. The store refuses ambiguous or conflicting files. Preserve the affected files and recover their trusted companions before retrying initialization. The historical decisions and OCR metadata remain available after a verified migration.


Use additive changes to the workstation SQLite schema. Keep legacy verification and decision records readable. Legacy undecided records are subject to the same eligibility checks and historical decisions produce no implicit downstream actions.

| Record | Purpose and guards |
| --- | --- |
| Existing verification/workflow and decision | Hold workflow status on the existing record. Keep the existing unique final decision per verification, with reviewer, selected role, time and rationale. |
| Actions | Persist a unique key based on verification/decision and action kind, status, attempts, timestamps, output and error. |
| Local ledger | Store authorization, block or hold outcomes with unique action key, confirmed invoice identity and payment evidence as applicable. |
| Report versions and approvals | An immutable version records the hash, output reference and original rejection provenance. The approval links to that version and records its exact hash, the selected manager role, reviewer and timestamp. |
| Supplier communications | Preserve exact-version recipient confirmations, local email exports and human dispatch confirmations. Each record links its report hash, named actor, role and timestamp to the append-only workflow history. |
| workflow_events | One append-only table for transitions, confirmation, action, report and dispatch history. Store verification ID, event type, actor and role where applicable, time, reason, previous/new state when applicable and related output reference. Deduplicate retryable events. |

Inside the decision transaction validate eligibility, persist the decision and status, and create pending action records. Execute actions immediately after commit from durable rows. A failed action retains its decision and records FAILED with a visible error. A controlled human retry may recover a failed action or pending action interrupted before completion. There is no background worker, automatic scheduler or claim timeout for downstream actions.

Use SQLite write transactions and uniqueness checks to serialize result publication. Give each action's report version a stable identity and file reference. Stage output and reconcile interrupted publication by checking the existing file and hash before reuse. Recheck state and commit outcome, transition and event together where they share SQLite. Concurrent requests must converge on one ledger row and one report version per logical action. Retain the original audit trace. Treat SQLite as authoritative if projecting the committed decision to JSON fails and surface that error for repair.

For authorization, also check a verified supplier/invoice identity across workstation verifications within the same write transaction. Treat currency and amount mismatches for the same identity as conflicts. Block ambiguous identity or credible conflicting authorization evidence and surface it for human review. Detection is limited to available, reliably matched workstation records. It cannot guarantee detection across workstations, inconsistent identifiers, supplier aliases or incomplete legacy records. Replacement, cancellation and authorization retirement are outside this workflow.

### A08–A10 service integration

The workstation service takes an explicit simulated manager role and reviewer name. It records the decision and pending intents before executing supported actions from SQLite. The workstation API uses this service for financial writes. Legacy Streamlit shows review information and directs managers to the web workstation for financial controls. Every rejection creates a payment block intent. A finished run with reliable saved findings also creates a draft intent. The runner commits the block attempt first and records any draft attempt in a separate transaction. When no draft is planned, the rejection routes directly to internal review and the action panel shows the actual block outcome and any retry. Override decisions produce a local hold for internal review.

Every local payment authorization requires a manager confirmation tied to that verification. The confirmation supplies the supplier identifier, invoice number, exact decimal payable amount, currency and an evidence reference. The ledger records the confirming actor, role and time separately from the original audit trace and sign-off. The store compares normalized confirmed supplier and invoice identifiers within the workstation. A match with an existing authorization fails closed, including when amount or currency conflicts. The comparison can miss supplier aliases or differently identified invoices, and can group identifiers that differ only by punctuation. A manager must review conflicts. The evidence reference is part of the demo confirmation contract and does not provide independent validation of a source document.

SQLite is authoritative for the decision, action outcomes and local ledger. When audit JSON synchronization fails, the decision and its actions still proceed from SQLite. The successful decision response shows the committed decision, actual action outcomes and a synchronization warning. The warning remains on verification detail after reload and is available through the workflow API. A downstream action failure has its own status, error and manager retry controls.

### Repair an audit JSON projection

1. Identify the verification and its recorded audit path in the workstation database. Keep a copy of the database and preserve any damaged file separately for inspection.
2. Recover the original audit trace from a trusted backup and verify that it belongs to the same verification. Restore it to the recorded path when the workstation is idle. If no verified copy is available, retain the warning and use the persisted decision and actions for review.
3. In the local project Python environment, call the repair helper with the workstation database and verification ID. It projects only the saved review and decision fields and clears the pending marker after replacing the JSON successfully.

   ```python
   from pathlib import Path
   from agent_on_duty.audit.store import repair_decision_audit

   repair_decision_audit(Path(r"<workstation aod.sqlite path>"), "<verification ID>")
   ```

4. Reload verification detail and confirm the warning clears and the decision and action outcomes still match SQLite.

### A11 manual recovery

A named, self-declared manager can retry one failed or pending ledger or draft action by its verification and action IDs. A pending action can be recovered as soon as the decision commits. SQLite serializes the first execution and any recovery request. A completed draft returns its stored result after checking the canonical PDF against its recorded hash. The retrying reviewer appears in the attempt event. The decision, ledger and report version retain the original sign-off.

For an approval submitted through `decide_and_run()`, SQLite saves the supplied manager payment confirmation in the same transaction as the decision and action. This captures the original amount, currency, identifiers, evidence, actor and confirmation time even when JSON projection or execution is interrupted. The lower-level first-run interface can also record the first supplied confirmation during execution. Manual retry accepts only the target IDs, reviewer and role.

When confirmation is absent, a retry records a failed attempt and the ledger stays empty. This also applies to older open actions without a durable confirmation. A manager can check the original source, explicitly record the first confirmation using `confirm_missing_payment()`, then request a retry. If evidence is insufficient or contradicts an existing confirmation, the authorization stays unresolved for human review. Replacing a recorded confirmation or authorization is outside the MVP.

The service obtains a SQLite write lock before reading eligibility and releases it after committing the outcome and event. A busy database can raise a lock error to the caller. A lock timeout creates no attempt. If storing the event fails, the whole transaction rolls back and the caller receives the storage error. The manager can inspect SQLite before retrying. Each committed execution has one attempt event. Reading a completed result adds none.

### A12–A13 workstation controls

Next.js offers a self-declared Manager or Procurement role. Managers can approve for local authorization, reject to block payment and request a report, or override to hold for internal review. The manager confirms supplier, invoice, payable amount, currency and an evidence reference. The amount travels as decimal text. An approval with findings or an override requires a written justification.

The API requires the manager role and a reviewer name for decision, first confirmation and retry requests. It checks workstation scope and action ownership. Procurement can upload documents, verify packages, inspect evidence and view outcomes. M3 and M4 introduce the agreed procurement operations for report drafts, supplier communication, approved exports, manual dispatch and permitted case management.

The Approvals page links to recorded outcomes. Verification detail shows the committed decision, action status, attempt count, applicable ledger outcome and display-safe errors. If a submission response fails, the interface reads the stored state again and keeps the error visible. If an interrupted response or HTTP 503 leaves the outcome uncertain, the panel shows a recovery notice only when the persisted decision, reviewer and reason match the submission. HTTP 409 remains an error. A manager can enter missing first-time confirmation and retry an eligible action. The action panel shows the persisted draft state and any artifact integrity error.

## 4. Report, export and dispatch

Drafts and revisions retain business punctuation in finding and evidence labels, such as item 10/20 and contract MSA §4.2. The report renderer checks supported characters and glyphs. The workstation generates artifact paths from the action and version identifiers and independently checks path containment and the artifact hash.

### A14 field mapping

| Draft field | Stored evidence and display rule |
| --- | --- |
| Report reference, version and draft label | Stable reference derived from the durable draft action ID. The initial version is 1. Every page states that the draft is pending approval for distribution. |
| Discrepancy type and item | One section per saved finding in original order. The flag supplies the heading and `item_no` supplies the item identifier. |
| Expected, actual and discrepancy impact | `expected`, `actual` and `amount` are carried through as decimal text. Zero and trailing precision are preserved. Missing values read “Not recorded.” Currency is labelled unverified. Each impact belongs to its finding. |
| Source references | Every saved `evidence` reference contributes its document label and recorded page, in order. References come from the stored recommendation. |
| Supplier identifier, invoice number and purchase order number | “Unverified in saved evidence.” The current saved recommendation and rejection records do not pin independently verified values for these fields. Filenames, package labels and defaults provide no identity confirmation. |

The draft is projected from the saved recommendation linked to the committed rejection. The document omits calculation formulas, manager identity and rationale, audit traces and unrelated fields. The runner uses no live source PDFs. The decision writer checks the saved recommendation identity and schema and requires at least one finding from a finished run before creating a draft intent. Empty, missing, malformed or mismatched recommendation data leaves the payment block as the only rejection action. An unsafe display label or unsupported glyph on an otherwise eligible draft produces a visible report action failure. Saved historical decisions and report versions remain in history.

### A15 local artifact and recovery

`results/app/reports/DR-<stable ID>-v1.pdf` is the canonical local artifact, relative to the configured workstation home. The built-in PyMuPDF font is embedded. The layout wraps long values and repeats the reference, page number and draft label. The PDF has no variable timestamps or generated document ID. The comparison of identical bytes applies to the tested PyMuPDF environment.

Once a draft action exists, SQLite protects the recommendation fields used to render it. A write transaction serializes attempts. The runner stages and flushes complete PDF bytes beside the final path, then publishes atomically with an operation that refuses an existing file. If publication succeeded before a SQLite rollback or interruption, a retry renders the pinned evidence again and reuses the canonical file only when its hash matches. A conflict leaves the existing file intact. SQLite commits the immutable report version, action outcome and attempt event together. The version records the action and verification links, report ID, version, relative output reference, SHA-256 and original decision provenance. Completed actions retain their recorded outcome and flag missing or changed artifacts for local review. A failed or interrupted action can be retried by a named manager. A historical decision without a draft intent acquires no report during migration.

### A16 exact-version report approval

The workstation API exposes `GET /api/verifications/{vid}/report` for current report metadata and `POST /api/verifications/{vid}/report/approval` for manager sign-off. The write requires `report_id`, integer `version`, `sha256`, `reviewer` and `role`. Both operations check the canonical PDF against SQLite and return the exact version, hash, original rejection provenance and current approval details. A missing, stale or changed report fails the operation. The report approval is a separate record linked to the immutable report version. It leaves the original invoice decision, payment ledger and draft action attempts intact.

The approval transaction acquires SQLite's write lock before reading the current version or checking the PDF. SQLite binds the approval to the current report version and hash and records one append-only `REPORT_APPROVED` event in the same transaction. The event uses the next slot on the completed draft action and leaves that action's attempt count intact. Repeated or concurrent requests for the same valid version return the first sign-off. The additive workstation migration preserves historical rows and creates no approvals automatically. A later version has its own approval key and the prior version's approval remains in history. Roles and reviewer names use the existing self-declared workstation model. The approval names a particular hash of the PDF bytes. Each subsequent operation using the artifact must check its bytes again because SQLite cannot lock out filesystem edits.

### A17 workstation preview and approval

The verification decision panel shows the current report version, approval state, approver and timestamp. Workstation readers can preview the PDF. The panel loads metadata from A16, then requests `GET /api/verifications/{vid}/report/preview` with that exact `report_id`, `version` and `sha256`. The backend checks workstation scope and the current report tuple, reads the canonical file, and hashes the same bytes it serves inline with caching disabled. The endpoint accepts report identifiers and derives the artifact location on the server.

A named manager can submit the exact loaded version through the A16 approval endpoint. The interface disables approval until the PDF loads and disables the controls while saving. A failed approval clears the preview and reloads current metadata. This handles stale versions and uncertain responses. Generation failures stay visible in the action panel, and preview or integrity failures surface in the report panel. The inline preview uses the browser's PDF viewer.

### A17 report revisions

Sara approved six editable fields on December 7. These are supplier name, invoice number, PO number, currency, supplier-facing explanatory notes and requested corrective actions. The original findings, item identifiers, expected and actual values, monetary impacts, original source references and manager decisions stay immutable. Add explanatory or action text only when it is suitable for the supplier. Factual assertions require supporting document and page references from the pinned verification findings. The editor checks those references against the original evidence. The workstation stores the original citation coordinates and cannot independently verify the asserted fact against original PDF bytes. Revision processing uses those pinned coordinates and never opens current package documents. A fact can be cleared to unverified. If an assertion has no saved supporting citation, it stays unverified.

A named manager requests a revision against the exact current version and hash and records a reason. A named manager or procurement editor can then save proposed edits. Each saved proposal records its parent version, editor, role, time, changed fields and citations. A newer proposal keeps its predecessors in history. Only a named manager can publish the latest proposal. Publication creates the next immutable PDF version and SHA-256, preserves previous files and approvals, and records the publisher and an audit event. The manager must preview and approve the new version separately.

The workstation API exposes a revision read and separate request, proposal and publish operations beneath `/api/verifications/{vid}/report/revision`. SQLite serializes mutations and rejects stale versions or superseded proposals. Publishing reuses the staged, no-overwrite PDF writer. When publication places the file before a database rollback, the saved proposal is pinned by that file until a manager retries and the expected SHA-256 matches. A conflicting file stays intact for local review. Revision failures preserve the previous report, rejection and payment block.

An open revision request disables fresh approval of its parent and makes the report ineligible for supplier communication, including when a prior approval is still in history. Communication operations check the exact report tuple inside their transaction. A successful `SUPPLIER_DISPATCH_CONFIRMED` workflow event for the verification closes requests, proposals and publication.

### A18 local supplier email draft

The report panel accepts a supplier email address that a named manager or procurement reviewer explicitly confirms. The workstation validates one plain ASCII email address, records the first confirmation against the current approved report version and hash, and preserves the confirming reviewer, role and time. The address comes from the human reviewer. A new report version requires a fresh confirmation. Recipient replacement and resending await a separate business policy.

Either named role can export and download the local `.eml` after confirming the recipient. The backend checks the recorded payment block, current report version, approval, PDF bytes and hash, and the absence of a pending revision or confirmed dispatch. The standard email module writes a short supplier-facing message with the exact approved PDF attached. The message carries an unsent draft marker. The sender is supplied in the human's mail application. The workstation stores the email draft under `reports/DR-<stable ID>-v<version>.eml` within the workstation output directory, with its SHA-256, recipient and export provenance. Download uses a guarded in-app operation and serves the recorded bytes.

Each version has one canonical export. The writer stages the file without overwriting an existing artifact. When file publication precedes a database rollback, a retry verifies the expected bytes and adopts the matching file. A missing or changed recorded file blocks download and confirmation. Export records a local artifact and audit event while leaving invoice, payment and workflow status records intact.

### A19 manual external dispatch confirmation

The reviewer uses their mail application to send the draft. A named manager or procurement reviewer then explicitly attests to actual external dispatch against the confirmed recipient and recorded export. The panel collects an optional dispatch reference. The backend rechecks the approved current PDF, recipient and exact email draft hash, then saves the actor, role, time, report version and hash, recipient, export identity and reference in the same SQLite transaction as the append-only dispatch event. An exact repeated confirmation returns the recorded result. The event closes revision and communication writes for that verification. The record is a human attestation of sending. Delivery is outside its scope.

The workstation migration preserves the existing workflow event rows, keys and audit protections. It allows procurement on the three supplier communication event types.

### A20 local lifecycle evaluation

M3 is verified for the local workflow. A connected synthetic verification progressed through rejection, payment block and automatic PDF generation, revision and fresh approval, confirmed recipient, local email export with the exact approved PDF, and separate simulated dispatch confirmation. Both PDF versions and approvals remained available in history. Dispatch prevented further revisions. The full backend regression passed 180 tests in 189.47 seconds, and all four connected Chrome checkpoints passed. The [progress log](agent_on_duty_progress.md) records exact commands, supporting cases and the frontend build match.

The test used local artifacts and exercised the attestation control without sending email. Reviewer identities remain self-declared. The first confirmed recipient is fixed per report version. Recipient replacement and resending remain unresolved outside A20.

## 5. Controlled workflow transitions

| Current state | Event and guard | Next state |
| --- | --- | --- |
| PENDING_MANAGER_REVIEW | Recorded APPROVED decision | PAYMENT_AUTHORIZATION_PENDING |
| PAYMENT_AUTHORIZATION_PENDING | Unique local authorization recorded | RESOLVED |
| PENDING_MANAGER_REVIEW | Recorded REJECTED decision with reliable findings and block and draft intents | REPORT_DRAFT_PENDING |
| PENDING_MANAGER_REVIEW | Recorded REJECTED decision with a block intent and no supplier report | INTERNAL_REVIEW |
| REPORT_DRAFT_PENDING | Block and initial draft actions succeed, or the manager publishes the requested revision with the block and initial draft already recorded | REPORT_AWAITING_APPROVAL |
| PENDING_MANAGER_REVIEW | Recorded OVERRIDDEN decision | INTERNAL_REVIEW |
| REPORT_AWAITING_APPROVAL | Manager approves current version and hash | REPORT_APPROVED_AWAITING_DISPATCH |
| REPORT_AWAITING_APPROVAL or REPORT_APPROVED_AWAITING_DISPATCH | Report revision initiated under workflow guards | REPORT_DRAFT_PENDING |
| REPORT_APPROVED_AWAITING_DISPATCH | Human confirms actual dispatch of approved version | AWAITING_CORRECTED_INVOICE |

Export leaves the current status intact. Action failures surface through action status while leaving the decision-driven workflow status intact. If recording an action's outcome or transition fails, the transaction rolls back and the action remains available for retry. The status shows local progress. RESOLVED means authorization was recorded. AWAITING_CORRECTED_INVOICE and INTERNAL_REVIEW are stopping points for the MVP. An exact repeated dispatch confirmation returns the existing record. Conflicting confirmations, arbitrary status changes, edits after dispatch, closure, correction and authorization replacement are rejected.

The workstation migration initializes eligible undecided records to PENDING_MANAGER_REVIEW. It derives status for existing signed workstation decisions from the committed sign-off and available ledger, action, report, revision, approval and dispatch evidence. Prior history stays as recorded, with transition fields unset. Historical decisions without workstation sign-off and ineligible verifications have an unset workflow status. Migration preserves the original evidence and creates no historical transition events or downstream operations.

M3 could record report approval before the payment block. If the block is still outstanding during migration, the workflow remains REPORT_DRAFT_PENDING. Completing the block with a saved draft and no open revision makes the workflow ready for report review. The earlier approval remains in history. A manager can request a revision, publish a new version and approve that version to enable dispatch. There is no policy for retroactively applying the earlier sign-off as a new transition.

A transition is recorded on the append-only event for its durable operation. The event stores the verification ID, previous and new status, actor, role, UTC timestamp, reason and operation reference. A database write transaction commits the operation, event and status together. Report approval and dispatch continue to reference the exact validated report and export records.

### A24–A25 workstation workflow views

The existing verification pages use the workstation workflow list, detail and history read endpoints. The list can filter by persisted status, including unset status. Detail and history share the verification ID with the decision and report controls. They expose saved results and display-safe errors. Report preview and email draft download continue through the existing guarded artifact endpoints. Manager and procurement users see the same saved history, with operations available according to their selected role and current workflow state.

## 6. Evaluation and scope history

A35 passed EV01–EV12, the 192-test backend regression and six connected Chrome checkpoints. The synthetic lifecycle verified the local workflow through separate dispatch attestation. The [evaluation record](agent_on_duty_evaluation.md) gives the tested commit, commands, results and limits. Integrated RAG/OKF evaluation remains NOT RUN. The benchmark baseline is main after Area 5 and Navya OCR merge. The integrated demo baseline adds the merged post-approval PR.

The December 3 design considered authenticated accounts, a separate case and immutable invoice revision model, scheduled action recovery and correction-specific retrieval. December 6 team feedback supersedes those proposals. A27–A33 and A36 are deferred. Correction upload validation, immutable input revisions, new queue jobs, correction-specific retrieval, stale-cache isolation across corrections and new correction decisions are outside the retained test scope. An optional link between verification records may follow essential tests and provides provenance only. Preserve original evidence, decisions, report versions and workflow events within the retained scope.

## Final integration evidence

The [Batch 4 evaluation](agent_on_duty_evaluation.md#a38-review-remediation--batch-4-final-integration-validation) verifies the completed and incomplete decision paths, report lifecycle, audit warning recovery and persistent database boundary using disposable data. At this historical checkpoint, finished-run OCR warning handling was open. See the current evidence reliability policy below. The checks cover local authorization, local email export and simulated human dispatch attestation.

## Evidence reliability before a financial decision

Workstation verifications carry a saved SQLite evidence verdict. A finished run can be approved only with RELIABLE evidence and the existing payment and manager safeguards. UNCERTAIN or UNRELIABLE evidence permits a reasoned rejection or override for internal review. The rejection still records a payment block, and override records a hold. A new supplier draft or revision requires reliable support for the findings. The workstation blocks the whole draft when missing evidence could change it.

A failed or skipped OCR page in an invoice, PO or goods receipt blocks approval. The same applies to a master agreement needed for surcharge matching. An unread master agreement outside the calculation can be noncritical when the required records are complete, the invoice has no surcharge, and retrieval, clauses and findings do not use that agreement. Other ambiguous loss stays uncertain. A real discrepancy in readable records may still be reliable. Successful OCR on a required page stays uncertain when the structured extraction cannot reconcile that text with the required values.

Legacy rows without a verdict are treated as UNCERTAIN. Existing decisions, ledger rows, published report versions and audit events are retained. The pending-action, confirmation and retry guards continue to block authorization even if its decision already committed. A fresh verification can provide new evidence for human review.

### Batch 4C handoff

The current reliability policy remains conservative when OCR text cannot be reconciled with structured data or required evidence is ambiguous. Managers can record reasoned internal-review decisions. Existing reports, decisions and ledger entries remain available in history. [Final regression record](agent_on_duty_evaluation.md#a38-batch-4c-final-integration-regression)

### Contract applicability and the Approvals queue

When the invoice has a surcharge, the workstation requires one applicable agreement from existing linkage and verified clause evidence. Multiple candidate agreements or missing linkage evidence keep the verification uncertain for authorization and new report generation. A citation alone does not choose the governing agreement. Reasoned rejection or override remains available for internal review. The default Approvals queue includes pending finished runs with uncertain or unreliable evidence, even when the recommendation contains no discrepancy flags.

### Research citation verification

Research-mode workstation reviews require uniquely supported invoice, purchase order and receipt rows on physical pages the agent retrieved. An unsupported submission leaves required evidence incomplete. A surcharge finding shows the charge on the invoice and the governing clause separately. The saved verdict continues to control local authorization and supplier report generation. A38 and M6 are verified for the retained Stream A workflow. Stream B continues separately, including structured OCR reconciliation.

### Batch B2 review hold

The current workstation may require internal review when Path A has retrieved a complete row but some other text from that page is missing. This is a retrieval coverage limitation. The existing authorization and supplier report safeguards continue to apply while the evidence rule is reviewed.

### B1 correction and B2 evidence policy

A complete row can now support a workstation research submission even when unrelated text from that page was omitted by retrieval. Required OCR pages expose a reconciliation outcome and page reference. A reconciled page records agreement with structured evidence while the existing accuracy restriction still requires internal review. Failed OCR and ambiguous contract applicability continue to block authorization and new supplier drafts where required evidence is unresolved.


### B3 mixed-invoice safeguard

The workstation classified the image-only second page as unreadable when Tesseract was unavailable. The saved verdict prevented manager approval. A reasoned rejection produced one local payment block and zero supplier reports. Native printed totals remained available from page 1. This verified the missing-engine policy with scripted assisted verification. Successful OCR-engine recognition remains pending.

### Current implementation status — 2026-12-09

The Stream A MVP remains verified for its retained scope: A38 and M6 VERIFIED, PR #10 merged. A27–A33, A36 and M5 remain deferred. Stream B B1–B5 implementation, testing and publication scopes are complete; B5 commit `30b409e2467cdd8fd26e10d05379b53fb0f33402` is published and PR #11 was created. Teammate review and merge, B6 live acceptance and successful OCR recognition, and B7 final integration/handover remain open. B3 live research is inconclusive: the 100-second timeout was imposed by the test harness, and fallback-model runs are smoke-test evidence only. Do not treat either as an application timeout or live acceptance.

The workflow records **local payment authorization**, not actual bank payment. Email work records a local draft/export, not actual email transmission. Dispatch is a separate human-confirmed simulated workflow event; scripted and synthetic results are not live vendor or payment actions. See the progress checkpoint and handover for current workspace, migration, test evidence, deadlines and next task.

### Current implementation status — 2026-12-13

The retained Stream A workflow remains VERIFIED through A38/M6 and merged PR #10. The integrated Stream B candidate is published in PR #12. The portable OCR script correction is VERIFIED within its correction and validation scope. German demo-workstation OCR and live research acceptance remain OPEN under B6. PR review, approved merge, benchmark baseline agreement and handover closeout remain OPEN under overall B7. [Current handover checkpoint](agent_on_duty_handover.md#2026-12-13--individual-handover-checkpoint)

Successful OCR can supply readable text and physical-page evidence. Reliable structured evidence still requires corroboration. Mohi reported successful English OCR with partial reconciliation and unverified structured values, so the saved verdict stayed UNCERTAIN and approval was blocked. The manager could record a reasoned rejection and local payment block without generating a supplier report. The human decision, local ledger, exact-version report approval, local export and separate dispatch confirmation continue to follow the policies above. [Teammate evaluation](agent_on_duty_evaluation.md#2026-12-12--b6-teammate-ocr-evidence)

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
