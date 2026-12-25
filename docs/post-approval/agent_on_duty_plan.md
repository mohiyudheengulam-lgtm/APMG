# Agent on Duty --- Individual development plan

**Version:** 1.3 | **Updated:** 2026-12-13 | **Owner:** Sara | **Status:** Stream A retained MVP scope verified through A38/M6 and PR #10 merged. Stream B candidate published for review in PR #12. The B6 portable script correction is VERIFIED within its correction and validation scope. B6 remains OPEN for German demo-workstation OCR and the live research matrix. Overall B7 remains OPEN for PR #12 review and approved merge, benchmark baseline agreement and final handover closeout. See the [December 13 checkpoint](agent_on_duty_progress.md#2026-12-13--b6-portable-correction-validation-and-handover).

## Objective and scope

Deliver a human-supervised local workflow from verification and manager decision through durable downstream actions, approved supplier report export and separate human dispatch confirmation. Preserve the existing RAG/OKF experiment. The individual implementation, testing and handover deadline is **15 December 2026**. The final demonstration is **22 December 2026**.

The December 6 team feedback retains local ledger and audit, deterministic PDF, separate report approval, local email draft, manual dispatch confirmation and controlled verification workflow status. Use a self-declared manager/procurement role picker and reviewer name with backend operation checks. Defer real login, payment execution, automated email, corrected invoice processing and KPI measurement. Keep uploads, queue, pipeline.py, extraction and retrieval outside this change. An optional link from a new verification to an earlier one may be evaluated after essential implementation and testing. It provides provenance only.

## Task register

See the progress log for current task status. IDs are permanent. Dependencies indicate prerequisites, not a requirement to serialize unrelated work. Completion requires recorded evidence in progress.

| ID | Task | Acceptance criteria / evidence | Depends on |
| --- | --- | --- | --- |
| **M1 --- Baseline and design** | | | |
| A01 | Reuse repository audit; check only changed facts | Current branch, HEAD, remote freshness and clean/dirty status recorded; prior audit referenced | — |
| A02 | Record approved baseline and preserve contributions | Record exact branch/base, confirm all three commits on preservation branch, and record separate publication and integration order | A01 |
| A03 | Inspect relevant current integration points | Decision writers, API, UI, schema, cache and package storage mapped; identify already implemented features | A01 |
| A04 | Record retained business policy | Record decision consequences, simulated roles, human confirmation, exact-version report approval, dispatch, retry and fail-closed transition rules | A03 |
| A05 | Create feature branch and run baseline tests | After Sara authorizes branch creation/switch, branch from pinned base and record exact test command, commit, environment and results | A02 |
| A06 | Specify verification-based workflow architecture | Map existing decision/API/UI/store to durable immediate actions, ledger, report versions, workflow status and append-only events. Record transaction, retry, legacy and benchmark guards | A03,A04 |
| **M2 --- Post-decision actions** | | | |
| A07 | Add compatible action persistence | Existing DB migrates safely; action identity unique; decision foreign key/guard; no action before human decision | A05,A06 |
| A08 | Implement deterministic action runner | Run immediately after the decision commits. Read recorded evidence and decision locally. Surface missing fields and apply block/hold policy | A07 |
| A09 | Implement local payment ledger | Record authorize/block/hold outcomes. Confirm uncertain fields and payable amount as required. Enforce action and invoice uniqueness and fail closed on ambiguous conflicts | A08 |
| A10 | Record action and audit outcomes | Append-only events, timestamps, actor, output references; prior audit preserved | A08 |
| A11 | Handle retries and failures | Keep committed decision. Persist FAILED and visible error. Permit controlled manual retry of failed or interrupted pending actions and prevent concurrent duplicate ledger rows or report outputs | A09,A10 |
| A12 | Integrate decision entry points | Validate simulated role, reviewer name, operation permission and workload eligibility server-side. Guard or disable legacy Streamlit mutations. Label approval Authorize payment (local) and describe distinct reject/override effects | A11 |
| A13 | Test actions and show action panel | Positive/negative/override/failure/retry tests pass; UI shows actual outcomes | A12 |
| **M3 --- Supplier report and approval** | | | |
| A14 | Define report data and template | Every finding, source, expected/actual and known impact represented; missing values labelled; internal-only data excluded | A08 |
| A15 | Generate local PDF draft | Use existing PyMuPDF for deterministic multi-page report, stable reference/version and synthetic fixture check | A14 |
| A16 | Add report approval persistence | Human approval bound to exact report version/hash; edit invalidates approval; identity and timestamp recorded | A15 |
| A17 | Implement preview and approve/revise UI | Require manager role and exact current version/hash approval server-side. New version requires fresh approval | A16 |
| A18 | Generate local email draft | Use standard email module for local .eml with exact approved PDF, human-verified recipient and export event | A16 |
| A19 | Record manual dispatch confirmation | Separate human confirmation of actual dispatch against the current approved report. Record timestamp, reviewer and version/hash | A18 |
| A20 | Test report lifecycle | Finding fidelity, missing fields, revisions, approval gate, attachment and dispatch tests pass | A17,A19 |
| **M4 --- Verification workflow status** | | | |
| A21 | Persist verification workflow status | Add status to existing verification/workflow record. Preserve legacy rows and original evidence | A06,A07 |
| A22 | Implement controlled status transitions | Enforce documented roles and transitions server-side. Block correction, reopening and authorization replacement | A21 |
| A23 | Record workflow history | Use one append-only workflow_events table with verification, actor, time, reason, previous/new state and operation reference | A22 |
| A24 | Expose workflow APIs | List/detail/history keyed by existing verification ID. Guard downloads and disallow arbitrary status edits | A23 |
| A25 | Implement workflow list and controls | Filter verification workflows, show status, next action, outcome/errors and permitted controls | A24 |
| A26 | Test workflow lifecycle | Check persistence, invalid roles/transitions, status consistency with decision and report/dispatch, and correction/replacement guards | A20,A25 |
| **M5 --- Corrected invoice and re-verification (DEFERRED)** | | | |
| A27 | Define corrected invoice upload validation | DEFERRED. Original scope: PDF validation, size/path safety, document type, supplier/PO linkage; uncertain identity requires human review | — |
| A28 | Implement immutable revision storage | DEFERRED. Original scope: Original invoice and source files preserved; new revision references unchanged PO/GR/contracts; one active invoice per revision | — |
| A29 | Ensure fresh retrieval artifacts | DEFERRED. Original scope: Revision-specific or content-keyed indexes; old invoice excluded from both paths; old evidence still accessible | — |
| A30 | Integrate re-verification | DEFERRED. Original scope: Existing job queue reused; new verification ID and effective mode recorded; failure retryable | — |
| A31 | Require new manager decision | DEFERRED. Original scope: Old approval never authorizes new revision; payment hold maintained until valid new authorization | — |
| A32 | Add correction upload and version history UI | DEFERRED. Original scope: Upload only new invoice; display revision history, findings and new review link | — |
| A33 | Test corrected invoice lifecycle | DEFERRED. Original scope: Wrong supplier/PO, duplicate upload, failed verification, stale cache, multiple revisions and concurrent updates covered | — |
| **M6 --- Evaluation and delivery** | | | |
| A34 | Define reproducible evaluation scenarios | Fix synthetic expected outcomes for clean and flagged approval, rejection, override, report revision/export/dispatch, failure/retry, duplicate protection and benchmark write isolation. Label correction scenarios deferred | A06 |
| A35 | Run end-to-end and regression tests | Record existing and new checks, frontend results, local demo outcome, commit and environment. Primary implementation evidence | A13,A26,A34 |
| A36 | Measure workflow KPIs | DEFERRED. No dedicated workflow KPI study in MVP | — |
| A37 | Document architecture and limitations | Update Section 5 contribution and workflow docs with simulated roles, local authorization, export and dispatch, duplicate detection limits and deferred scenarios | A35 |
| A38 | Prepare demo and PR | Synthetic demo script, reviewed diff, actual test evidence and known issues. PR requires approval | A37 |

## Delivery and benchmark handover

- By 15 December 2026: complete essential implementation, regression and end-to-end checks, documentation and a review-ready handover with an agreed commit, setup instructions, known limitations and test evidence. Coordinate integration with the team.
- 16–21 December: proposed team benchmarking and integration window; freeze the agreed benchmark commit, and coordinate any fixes and reruns.
- 22 December: final demonstration (existing stated date).
- Prioritize the retained decision, action, report and dispatch workflow. Complete authorization safeguards, audit history and essential tests. Record any unfinished acceptance criteria explicitly.

## Milestone exit criteria

M1 requires documented baseline and policies plus the A05 runtime baseline. M2 requires durable local actions. M3 requires approved report export and recorded manual dispatch. A20 verified this exit criterion through a synthetic local lifecycle with a separate simulated dispatch attestation. See the [progress log](agent_on_duty_progress.md) for results. M4 requires persistent verification status and workflow history. A26 verified both through the full backend regression and a connected browser lifecycle. See the [A26 evidence](agent_on_duty_progress.md#2026-12-07--a26-and-m4-exit-verification). M5 is deferred. M6 is **VERIFIED** for the retained MVP scope. A38 is **VERIFIED**. The regression, demo and merged PR evidence is recorded in the [evaluation](agent_on_duty_evaluation.md#stream-a-closure). A36 remains **DEFERRED**.

## Evaluation protocol

Use synthetic cases with fixed expected outcomes. Record commit, environment, input hashes, retrieval path and effective mode. The benchmark baseline is main after Area 5 and Navya’s OCR changes merge. The demo baseline is that main with the post-approval PR merged. Preserve benchmark conditions and isolate benchmark runs from workflow writes. Benchmark compatibility requires test evidence. A35 provides the primary implementation evidence. The KPI study and correction scenarios remain deferred.

## Change control

Do not renumber A01--A38 or M1--M6. Add approved scope changes with new IDs and log rationale. If deadline pressure arises, defer optional polish rather than authorization, history, or tests.

## Git and documentation handover

Start feature/sara/post-approval-actions from `7e8e9a91be6faf44eeb8f07bc2708a75d01def6c` after Sara authorizes A05. Preserve fix/incomplete-verification and its three commits. Review those commits after Navya’s OCR merge and publish separately through feature/sara/extraction-page-refs only with Sara’s authorization. Coordinate any post-approval rebase after both Area 5 and Navya merge and obtain separate authorization for it.

The shared destination is `docs/post-approval/`. The plan, progress and business workflow belong in one separate documentation commit. Keep agent_on_duty_instructions.md local and untracked. The M2 checkpoint moved the three shared documents here. The local instructions remain in `docs/discrepancy_resolution/`.

## Current status — 2026-12-09

This status supersedes earlier plan-header and milestone-summary snapshots where they describe later work as pending. Stream A A38 and M6 are VERIFIED for the retained MVP scope; PR #10 is merged. A27–A33, A36 and M5 remain DEFERRED. Stream B B1–B5 are completed within their documented implementation, testing and publication scopes. B5 commit `30b409e2467cdd8fd26e10d05379b53fb0f33402` is published on `fix/sara/readargs-json-array`; PR #11 was created. PR review and merge, B6 live acceptance and successful OCR recognition, and B7 final integration and handover remain OPEN. Integrated live research acceptance is inconclusive; B3 fallback-model runs were smoke tests, and the 100-second timeout was a test-harness limit, not an established application timeout.

The December 9 migration checkpoint records independent local Git/worktree recovery, preserved original and backup, B5 post-migration targeted results (23 passed in 10.02 s), Stream B backend results (339 passed, one warning, in 91.45 s), and the Codex limitation: Git/file operations work, while Microsoft Store-based Python execution in Codex remains unresolved. Run Python tests manually in PowerShell. Section 5 review target: December 10; individual handover deadline: December 15; final demonstration: December 22. Synchronization of the updated documents to the ChatGPT project remains pending upload.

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
