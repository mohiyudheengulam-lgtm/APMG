# Agent on Duty — Business workflow and architecture reference

**Version:** 1.5 | **Updated:** 2026-12-06 | **Status:** MVP design based on December 6 team feedback. See the progress log for historical proposals and implementation evidence.

## 1. Scope and existing integration

The existing workflow takes a document package through extraction, RAG or OKF retrieval, verification and an audited recommendation. PO means purchase order, GR means goods receipt, and MSA means master service agreement. The new workflow starts from a saved workstation verification and ends at local payment authorization, internal review or confirmed supplier dispatch. Existing verification ID identifies the workflow record.

A03 mapped `audit/store.py` and its human-only `approve()` decision writer, `api.py` and the Next.js decision surfaces, legacy Streamlit's direct call to `approve()`, and `schemas.py` finding and source evidence. Reuse these interfaces. Keep benchmark runs and benchmark databases outside downstream workflow writes. Uploads, queue, pipeline.py, extraction and retrieval stay outside MVP changes.

## 2. Human decisions and permissions

Use a manager/procurement role picker and a required reviewer name. Both are simulated, self-declared and unauthenticated. The backend validates role values and operation permissions on every consequential request. These checks enforce the demo workflow and provide no identity or user access guarantees. Next.js is the primary workflow UI. Legacy Streamlit must use the same guards or disable consequential controls. The agent can only recommend.

| Operation | Manager | Procurement |
| --- | --- | --- |
| Authorize, reject or override invoice | Yes | |
| Confirm payment identity, amount and currency | Yes | |
| Approve exact report version and hash or request changes | Yes | |
| View workstation workflow; submit evidence or prepare report edits | Yes | Yes |
| Confirm recipient, export approved artifacts and confirm actual dispatch | Yes | Yes |
| Retry a failed or interrupted post-decision action | Yes | |

The manager-only retry and report-change request are conservative MVP defaults. Preparing an edit never grants report approval. Keep initial verification entry points as they are.

| Decision | UI action and effect |
| --- | --- |
| APPROVED | **Authorize payment (local)** records local payment authorization. Bank payment is outside scope. A flagged approval requires written justification and confirmed payment amount. |
| REJECTED | **Reject and draft discrepancy report** blocks authorization immediately and creates a draft report. |
| OVERRIDDEN | **Override and hold for internal review** requires a reason, holds payment and routes to internal review. |

Allow decisions only for eligible saved workstation verifications with successful results and pending human review. Keep failed, superseded when known, benchmark and already-decided runs ineligible. Require human confirmation of missing or unreliable supplier, invoice identifier, currency, payable total and recipient when the operation depends on them. Preserve original values and confirmation provenance. Treat source defaults and filename-derived identifiers as unverified. Keep discrepancy impact separate from invoice amount.

## 3. Persistence and action execution

Use additive changes to the workstation SQLite schema. Keep legacy verification and decision records readable. Legacy undecided records are subject to the same eligibility checks and historical decisions produce no implicit downstream actions.

| Record | Purpose and guards |
| --- | --- |
| Existing verification/workflow and decision | Hold workflow status on the existing record. Keep the existing unique final decision per verification, with reviewer, selected role, time and rationale. |
| Actions | Persist a unique key based on verification/decision and action kind, status, attempts, timestamps, output and error. |
| Local ledger | Store authorization, block or hold outcomes with unique action key, confirmed invoice identity and payment evidence as applicable. |
| Report versions | Store immutable version, hash, output reference and decision provenance. Approval records exact hash/version, selected manager role, reviewer and timestamp. |
| workflow_events | One append-only table for transitions, confirmation, action, report and dispatch history. Store verification ID, event type, actor and role where applicable, time, reason, previous/new state when applicable and related output reference. Deduplicate retryable events. |

Inside the decision transaction validate eligibility, persist the decision and status, and create pending action records. Execute actions immediately after commit from durable rows. A failed action retains its decision and records FAILED with a visible error. A controlled human retry may recover a failed action or pending action interrupted before completion. There is no background worker, automatic scheduler or claim timeout for downstream actions.

Use SQLite write transactions and uniqueness checks to serialize result publication. Give each action's report version a stable identity and file reference. Stage output and reconcile interrupted publication by checking the existing file and hash before reuse. Recheck state and commit outcome, transition and event together where they share SQLite. Concurrent requests must converge on one ledger row and one report version per logical action. Retain the original audit trace. Treat SQLite as authoritative if projecting the committed decision to JSON fails and surface that error for repair.

For authorization, also check a verified supplier/invoice identity across workstation verifications within the same write transaction. Treat currency and amount mismatches for the same identity as conflicts. Block ambiguous identity or credible conflicting authorization evidence and surface it for human review. Detection is limited to available, reliably matched workstation records. It cannot guarantee detection across workstations, inconsistent identifiers, supplier aliases or incomplete legacy records. Replacement, cancellation and authorization retirement are outside this workflow.

### A08–A10 service integration

The workstation service takes an explicit simulated manager role and reviewer name. It records the decision and pending intents before executing supported actions from SQLite. The workstation API uses this service for financial writes. Legacy Streamlit shows review information and directs managers to the web workstation for financial controls. Reject decisions save a draft intent that stays PENDING until M3 supplies a report handler. Override decisions produce a local hold for internal review. M4 supplies the workflow status transitions.

Every local payment authorization requires a manager confirmation tied to that verification. The confirmation supplies the supplier identifier, invoice number, exact decimal payable amount, currency and an evidence reference. The ledger records the confirming actor, role and time separately from the original audit trace and sign-off. The store compares normalized confirmed supplier and invoice identifiers within the workstation. A match with an existing authorization fails closed, including when amount or currency conflicts. The comparison can miss supplier aliases or differently identified invoices, and can group identifiers that differ only by punctuation. A manager must review conflicts. The evidence reference is part of the demo confirmation contract and does not provide independent validation of a source document.

SQLite is authoritative for the decision, action outcomes and local ledger. The existing decision JSON projection reports write or parse failures to its caller. To repair it, read the verification's audit path and committed decision in SQLite. Preserve or recover the original trace from a trusted copy, then refresh just the review state and manager decision fields from SQLite. Write a validated replacement beside the original before publishing it. A committed decision is already final during repair. The ledger and action events remain available in SQLite.

### A11 manual recovery

A named, self-declared manager can retry one failed or pending ledger action by its verification and action IDs. A pending action can be recovered as soon as the decision commits. SQLite serializes the first execution and any recovery request. A completed action returns its stored result, including after a lost response. Report drafting stays pending until M3 provides a handler. The retrying reviewer appears in the attempt event. The decision and ledger retain the original sign-off.

For an approval submitted through `decide_and_run()`, SQLite saves the supplied manager payment confirmation in the same transaction as the decision and action. This captures the original amount, currency, identifiers, evidence, actor and confirmation time even when JSON projection or execution is interrupted. The lower-level first-run interface can also record the first supplied confirmation during execution. Manual retry accepts only the target IDs, reviewer and role.

When confirmation is absent, a retry records a failed attempt and the ledger stays empty. This also applies to older open actions without a durable confirmation. A manager can check the original source, explicitly record the first confirmation using `confirm_missing_payment()`, then request a retry. If evidence is insufficient or contradicts an existing confirmation, the authorization stays unresolved for human review. Replacing a recorded confirmation or authorization is outside the MVP.

The service obtains a SQLite write lock before reading eligibility and releases it after committing the outcome and event. A busy database can raise a lock error to the caller. A lock timeout creates no attempt. If storing the event fails, the whole transaction rolls back and the caller receives the storage error. The manager can inspect SQLite before retrying. Each committed execution has one attempt event. Reading a completed result adds none.

### A12–A13 workstation controls

Next.js offers a self-declared Manager or Procurement role. Managers can approve for local authorization, reject to block payment and request a report, or override to hold for internal review. The manager confirms supplier, invoice, payable amount, currency and an evidence reference. The amount travels as decimal text. An approval with findings or an override requires a written justification.

The API requires the manager role and a reviewer name for decision, first confirmation and retry requests. It checks workstation scope and action ownership. Procurement can upload documents, verify packages, inspect evidence and view outcomes. M3 and M4 introduce the agreed procurement operations for report drafts, supplier communication, approved exports, manual dispatch and permitted case management.

The Approvals page links to recorded outcomes. Verification detail shows the committed decision, action status, attempt count, applicable ledger outcome and display-safe errors. If a submission response fails, the interface reads the stored state again. A manager can enter missing first-time confirmation and retry a supported action. Report draft actions stay pending until M3 supplies a handler.

## 4. Report, export and dispatch

Render deterministic PDFs with existing PyMuPDF from stored findings and available original evidence. Include expected and actual values, source references and known impact. Label missing data and omit internal traces or unrelated confidential content. Use the standard Python email module for local .eml with the approved PDF attached. No new dependencies are required by the design.

A separate manager operation approves the current exact version and hash. An edit creates a new version, retains the previous version and approval in history, and requires fresh approval. Recheck version, hash and current approval at export and dispatch confirmation. Human recipient confirmation precedes .eml export. Export creates a local artifact and event. A human separately confirms actual external dispatch against that report version and hash. Timestamp and record reviewer, role and dispatch reference where supplied.

## 5. Controlled workflow transitions

| Current state | Event and guard | Next state |
| --- | --- | --- |
| PENDING_MANAGER_REVIEW | Recorded APPROVED decision | PAYMENT_AUTHORIZATION_PENDING |
| PAYMENT_AUTHORIZATION_PENDING | Unique local authorization recorded | RESOLVED |
| PENDING_MANAGER_REVIEW | Recorded REJECTED decision | REPORT_DRAFT_PENDING |
| REPORT_DRAFT_PENDING | Block and draft actions succeed | REPORT_AWAITING_APPROVAL |
| PENDING_MANAGER_REVIEW | Recorded OVERRIDDEN decision | INTERNAL_REVIEW |
| REPORT_AWAITING_APPROVAL | Manager approves current version and hash | REPORT_APPROVED_AWAITING_DISPATCH |
| REPORT_AWAITING_APPROVAL or REPORT_APPROVED_AWAITING_DISPATCH | Report revision initiated under workflow guards | REPORT_DRAFT_PENDING |
| REPORT_APPROVED_AWAITING_DISPATCH | Human confirms actual dispatch of approved version | AWAITING_CORRECTED_INVOICE |

Export leaves the current status intact. Action failures surface through action status while leaving the decision-driven workflow status intact. The status shows local progress. RESOLVED means authorization was recorded. AWAITING_CORRECTED_INVOICE and INTERNAL_REVIEW are stopping points for the MVP. Reject arbitrary status changes, repeated dispatch confirmation, edits after dispatch, closure, correction and authorization replacement. Keep verification details, action errors and event history linked through existing verification IDs.

## 6. Evaluation and scope history

A35 should cover clean and flagged approval, missing or unreliable invoice data, rejection with draft, override hold, report edits and fresh approval, export and separate dispatch, invalid roles/transitions, partial failure and concurrent retries, duplicate authorization checks, legacy compatibility and benchmark write isolation. Record actual outcomes on the tested commits. The benchmark baseline is main after Area 5 and Navya OCR merge. The demo baseline adds the merged post-approval PR. Keep benchmark conditions fixed and validate before claiming compatibility.

The December 3 design considered authenticated accounts, a separate case and immutable invoice revision model, scheduled action recovery and correction-specific retrieval. December 6 team feedback supersedes those proposals. A27–A33 and A36 are deferred. Correction upload validation, immutable input revisions, new queue jobs, correction-specific retrieval, stale-cache isolation across corrections and new correction decisions are outside the retained test scope. An optional link between verification records may follow essential tests and provides provenance only. Preserve original evidence, decisions, report versions and workflow events within the retained scope.
