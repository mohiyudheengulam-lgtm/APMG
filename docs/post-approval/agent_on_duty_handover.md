# Agent on Duty — synthetic demo and handover

**A38 IN_PROGRESS · 2026-12-07**

Feature branch `feature/sara/post-approval-actions`. Published M4 checkpoint `02f8e15da804b5f44d3826b36ca36ba38dd26301`. The A35 assertion, initial evaluation, architecture and demo were published in the individual candidate. The integration snapshot is recorded below.

## Setup and launch

Use Windows PowerShell from the checkout root. The focused run used Python 3.12.10, Node 26.13.1, Next.js 16.3.0 and Chrome 158.0.8127.89. The scripts use the existing Python and frontend dependencies. Chrome is needed for the automated check. The manual demo can use a local browser with PDF preview support. Install the existing Python lock from the repository root if the checkout lacks its project environment.

```powershell
uv sync --locked
```

Build the existing static UI in a fresh directory. On machines with a populated npm cache, `npm.cmd ci --offline --no-audit --no-fund` is the tested install command. For a first setup without that cache, omit `--offline` to resolve the existing lockfile through the configured npm registry. The demo itself runs on loopback.

```powershell
$build = Join-Path $env:TEMP ('aod-a38-build-' + [guid]::NewGuid().ToString('N'))
$web = Join-Path $build 'web'
New-Item -ItemType Directory -Path $web -Force | Out-Null
Copy-Item -LiteralPath 'web/src','web/public' -Destination $web -Recurse
Copy-Item -LiteralPath 'web/next.config.ts','web/tsconfig.json','web/eslint.config.mjs','web/postcss.config.mjs','web/package.json','web/package-lock.json' -Destination $web
Push-Location $web
try {
    npm.cmd ci --offline --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency setup failed' }
    $env:AOD_EXPORT = '1'
    $env:NEXT_TELEMETRY_DISABLED = '1'
    npm.cmd run build -- --webpack
    if ($LASTEXITCODE -ne 0) { throw 'Static build failed' }
} finally {
    Pop-Location
}
```

Start the isolated fixture server. It prints two links and binds a free loopback port. It creates `$run` itself and refuses an existing path. It sets `AOD_HOME` to `$run/home` before importing the app and seeds two existing synthetic recommendations plus generated source PDFs. The demo uses its own SQLite, JSON audit, reports, downloads and browser profile. Benchmark and business records are outside that data root.

```powershell
$run = Join-Path $env:TEMP ('aod-a38-demo-' + [guid]::NewGuid().ToString('N'))
Write-Output $run
.\.venv\Scripts\python.exe -B scripts/post_approval_demo/serve.py --run-dir $run --web-out (Join-Path $web 'out')
```

For the automated demo, open a second PowerShell terminal at the checkout root. Substitute the printed path for the run directory. The optional second argument is the Chrome executable if it differs from the default Windows installation.

```powershell
$run = '<printed run directory>'
node scripts/post_approval_demo/check.mjs $run
# Alternative Chrome installation
# node scripts/post_approval_demo/check.mjs $run 'C:/path/to/chrome.exe'
```

For a manual demo, open the printed links and follow the steps below. The automated and manual versions each consume pending records. To reset, stop the fixture server with Ctrl+C and start it again with a new `$run`. The same static export can be reused. Retain the old run for evidence or discard its generated data after review. The Chrome check launches a fresh profile each time.

## How to demo in 5 minutes


**Clean authorization fixture.** Use the supplied clean, digitally generated PDF with native selectable text. For a live verification, use a complete, digitally generated invoice, purchase order and goods receipt with readable structured values and reliable evidence. The demo seeds the SQLite verdict as RELIABLE and displays synthetic PDFs. It verifies the decision and local ledger workflow, while live extraction and OCR are outside this fixture.

**OCR restriction.** If the workstation records OCR_STRUCTURED_VALUES_UNVERIFIED on a required page, the evidence is UNCERTAIN and payment authorization remains unavailable. Use a reasoned rejection or override for internal review, or verify a fresh reliable source. Keep the evidence safeguard active during the demo.

Before the demo, complete the setup and locked build above. Start an isolated server for the original lifecycle. Run the Chrome checker once against it and keep the server running so the recorded lifecycle is ready to show. For the remediation examples, prepare separate runs with `--decision-checks` and `--decision-policy-checks` on both the server and checker. Use the printed fixture links or open their verification IDs from `fixture.json`.

| Time | Show |
| --- | --- |
| 0:00–0:45 | Open the clean verification. Show the manager decision, one local ledger authorization for 102.3000 EUR and the transition to **Local payment authorized**. |
| 0:45–2:00 | Open the lifecycle verification. Expand **Workflow history** and show the payment block, v1 approval, revision and fresh v2 approval. Point out that the manager approved the version that was previewed. |
| 2:00–3:15 | Open the downloaded local `.eml` draft and its v2 PDF attachment. On the verification show the separate dispatch attestation and **Awaiting corrected invoice**. The demonstration uses a simulated attestation and no email is sent. |
| 3:15–4:15 | Open the warning fixture, reload and show the persisted audit synchronization warning alongside the stored decision. Open the failed verification from the policy run and show the reasoned rejection, payment block and **Internal review** without a supplier report. |
| 4:15–5:00 | Summarize the boundaries. Role and reviewer name are self-declared. The ledger records local authorization. A benchmark database keeps its identity after a move, so the workstation refuses workflow writes to it. |

For a live click-through, start with a fresh original fixture and use the detailed steps below. The staged walkthrough above leaves time to discuss the outcomes.

## Demonstration script

### 1. Clean invoice and local authorization

1. Open the `clean` link. Select **Manager** under **Simulated role**. Verify that the recommendation has no discrepancies and is pending manager review.
2. Enter reviewer `Demo approving manager`. Select **Approve — authorize payment** in the decision field. Enter supplier `Demo Supplier`, invoice `A38-CLEAN-001`, amount `102.3000`, currency `EUR` and evidence `Invoice.pdf page 1`. The generated PDF contains those payment details. Tick the confirmation checkbox and click **Approve — authorize payment**.
3. Expect **Local payment authorized** (`RESOLVED`), one completed action with one attempt and one ledger outcome for `102.3000 EUR`. Expand **Workflow history** and show the decision event, the transition to local authorization pending and the successful action transition to resolved. Reload to view saved state.

### 2. Rejection, revision, export and separate dispatch attestation

1. Open the `lifecycle` link. As Manager `Lifecycle rejecting manager`, choose **Reject — block payment and request a report** and submit. Show the payment block, completed draft and **Report awaiting approval**. Preview v1, then approve the previewed version as `Lifecycle first approver`.
2. As Manager `Lifecycle requesting manager`, request a revision with reason `Add the checked synthetic invoice identifier`. Expect supplier communication to be blocked while revision is open. As Procurement `Lifecycle buyer`, propose invoice number `SYN-INV-204` with citation `Receipt.pdf`, page 12, and corrective action `Please review the listed discrepancies.` Save the proposal.
3. Switch to Manager `Lifecycle publisher` and publish v2. Show that it starts unapproved. Preview v2 and approve it as `Lifecycle fresh approver`. The v1 PDF and approval remain in history.
4. Switch to Procurement `Lifecycle dispatch buyer`. Enter `synthetic.supplier@example.test`, tick the verification checkbox and confirm the recipient. Export and download the local `.eml`. Show the unsent draft and its approved v2 attachment. The workflow stays **Report approved, awaiting dispatch**.
5. For this synthetic exercise, leave the draft local. Use the dispatch checkbox to simulate a human attestation and record reference `Synthetic A38 attestation` with **Record actual dispatch**. Expect **Awaiting corrected invoice** (`AWAITING_CORRECTED_INVOICE`). Expand **Workflow history** to show the dispatch event and retained timeline. Reload, confirm the attestation is still recorded and show that revisions are closed.

## Batch 4 validation and handoff

The integration worktree at 8c73132096789ede725bcb2b987dc1a22e244993 passed 294 backend tests, all EV01–EV12, the fresh locked frontend build and 15 Chrome checkpoints across the original and remediation modes. The full command record and acceptance reassessment are in the [Batch 4 evaluation](agent_on_duty_evaluation.md#a38-review-remediation--batch-4-final-integration-validation). The historical results below remain evidence for their own snapshots.

Before merge, coordinate the audit-store initialization and workflow connection contract with the API and Streamlit owners. Review the shared runner, evaluator and OCR sensitivity entry points with the benchmark and OCR owners. Confirm that existing benchmark databases retain their original manifest and that reserved tag handling and reopening are verified on disposable copies. Finished-run OCR warning policy was open at this checkpoint and was addressed in Batch 4B. No publication or integrated live benchmark was part of Batch 4. A38 and M6 remain **IN_PROGRESS**.

## Historical evidence and scope

| Check | Result |
| --- | --- |
| A35 historical evidence | **192 backend tests passed**, **EV01–EV12 passed**, **six Chrome checkpoints passed**. See the [evaluation record](agent_on_duty_evaluation.md) for the tested snapshot and hashes. |
| A38 static build | PASS. Fresh copy of current frontend sources, 397 locked npm packages installed offline from cache, static webpack build and TypeScript phase completed. npm reported the existing ESLint deprecation and install-script coverage notice for `unrs-resolver`. |
| A38 durable Chrome demo | PASS, exit 0. Six checkpoints covered clean approval and history, rejection and v1 approval, revision and fresh v2 approval, exact attachment and unchanged status at export, recovery from lost dispatch response, and persisted attestation with seven history transitions. The rejection step also simulated a lost decision response. |
| A38 persistence and reset | PASS. Read-only SQLite and MIME inspection found two verifications, the two expected ledger outcomes, two immutable approved PDF versions, a canonical and downloaded draft with the exact v2 bytes, one attestation and both JSON audit traces. The running server initially held a Windows file lock during the reset hash check. After shutdown the duplicate run-directory launch was rejected and SQLite bytes were unchanged. |

The focused run used the commands above with the existing Python environment. Temporary evidence is in `%TEMP%/aod-a38-demo-1e235881c39c4cd5a1110f96795adcd2`, including `browser.log`, `fixture.json`, the download, and the synthetic workspace. The demo scripts and build inputs are durable in the checkout. The temporary outputs are disposable. Retrieval path and effective mode are **NOT APPLICABLE** to this seeded workflow. The full backend regression and separate frontend lint were reused as historical evidence.

| A38 file or output | SHA-256 |
| --- | --- |
| `serve.py` | `d1d8166728cd35322acbb5fd23dd47ac9ef1d270ece916ffb70785168627a7f2` |
| `check.mjs` | `aa93095e749a08f7f2ab7ed9932ceef7a1a60e64960ce2eb3b276e565101542b` |
| v1 PDF | `427aaa81fe712e5491ad0b8c0a9e5ba85a69fc6091fc86add561c86380ed72e5` |
| v2 PDF and decoded attachment | `59f096d09705d6acdfd6c88077add7613cc08a0e9b0cfe3d7f24658aecdf52b6` |
| Canonical and downloaded .eml | `7d324852127635dc39c196301aa639ebde695511d65be5ad602151b98ea25387` |

## Historical diff review and integration

Reviewed against approved feature base `7e8e9a91be6faf44eeb8f07bc2708a75d01def6c` and the published M4 checkpoint. The feature delta consists of the previously verified API, SQLite services, workflow UI and tests, plus the workflow documentation and synthetic demo. Beyond the published checkpoint, the application has no content changes. `communication.py` has a pre-existing worktree status entry with zero content diff. The individual candidate includes the four-line A35 persisted-status assertion. New review candidates are the evaluation and architecture documents, this handover and the two demo scripts, alongside the existing plan, workflow and progress updates.

No SQLite, PDF, .eml, browser profile, build output or dependency artifacts appeared in the candidate diff. Review of changed text and fixture contents found no confidential business inputs, and a targeted scan found no common credential signatures. The personal `docs/discrepancy_resolution/agent_on_duty_instructions.md` is untracked and excluded from the intended change. The index is empty of staged changes.

A38 remains **IN_PROGRESS** pending final PR readiness approval. Stream A merged confirmed main `92341f2c31bbc9ee8fb9c36cd3e95a9781b6ccb1` and published candidate `f6b5eb001d2d8843bd88899b126d3d8e5892573a` in that parent order at local commit `a72f842cf2251ac845735364b7958e474ff9694a` on `feature/sara/post-approval-integration`. Integrated validation covered 257 backend tests in 165.09 s, including EV01–EV12, the focused synthetic calculator-to-report/OCR audit check and benchmark isolation. Lint, TypeScript, a fresh locked static build and all six Chrome checkpoints passed. The [integrated evaluation record](agent_on_duty_evaluation.md#a38-stream-a--integrated-validation-2026-12-07) identifies the unstaged test and exact commands. At this historical checkpoint the OCR warning policy was open. See Batch 4B for the implemented policy. The team's comparative Path A/Path B run remains separate on its agreed frozen baseline.

Known limits include self-declared identities, workstation-only duplicate matching, mutable source files and a fixed recipient per report version. Ledger entries are local. Dispatch is a human attestation. Delivery, real payment, live extraction, live Ollama and integrated RAG/OKF compatibility were outside this demo. Correction processing (A27–A33) and workflow KPI measurement (A36) are deferred. See the [architecture](agent_on_duty_architecture.md), [workflow rules](agent_on_duty_business_workflow.md), [plan](agent_on_duty_plan.md) and [progress log](agent_on_duty_progress.md).

## Draft PR description

**Title** — Add a human-supervised local post-verification workflow

**Summary** — Add manager decision actions, an audit-backed local payment ledger, and controlled workstation status and history. Rejection generates a discrepancy PDF. Supplier communication requires exact-version report approval, confirmed recipient, local draft export and separate human dispatch attestation. Use the included synthetic demo to exercise authorization and rejection through dispatch without running verification models.

**Validation** — On merge `a72f842cf2251ac845735364b7958e474ff9694a` with the focused synthetic test, 257 backend tests passed, including EV01–EV12, merged calculator-to-report and OCR audit persistence, and benchmark isolation. Frontend lint, TypeScript, fresh locked static build and six Chrome demo checkpoints passed. The historical individual run recorded 192 backend passes. Review the shared store for the two added OCR audit fields and preserved workstation transaction guards.

**Scope** — Workstation workflow only. Benchmark workflow-write isolation is covered by synthetic tests. Integrated RAG/OKF evaluation, corrected invoice processing, payment execution and email delivery are outside this evidence.

## Batch 4B handover

Use a fresh synthetic fixture and pass --decision-policy-checks to both the server and Chrome checker. In the five-minute demo's remediation segment, open the unreliable fixture. It is a finished run whose required PO page is unreadable. Show the persisted verdict and page number, the available reasoned rejection or override, and the resulting internal-review status without a new supplier report. Reload to show that the verdict remains visible. The clean and reliable discrepancy paths keep their existing controls.

Prior records and report versions remain available for inspection. Legacy pending authorizations without a verdict stay blocked. Coordinate the shared extraction, retrieval and workflow integration described in the architecture before any publication.

### Batch 4C handoff

Use the original lifecycle and the evidence reliability fixture for the five-minute walkthrough. In the policy fixture, show the finished unreliable run, its saved page reason, the unavailable approval and the durable internal-review outcome. The demonstration uses synthetic records. Teammate review of extraction, retrieval and the workstation database contract remains pending. [Final regression record](agent_on_duty_evaluation.md#a38-batch-4c-final-integration-regression)

The Batch 4C original and remediation browser modes passed 16 checkpoints against the current export. The full backend run passed 310 tests, including all EV01-EV12 selectors and the assisted-fallback warning regression. Use the existing five-minute walkthrough and the policy fixture's finished unreliable case.

### Batch 5B reviewer walkthrough

In the policy fixture, open Approvals on its default filter. The finished unreliable validation case is listed even though its recommendation says NO_DISCREPANCY. Open it to see the durable evidence warning and internal-review options. For required surcharge evidence, multiple linked agreements remain a reason for internal review until applicability can be established. The report restriction and remaining Stream B limits still apply.

### Batch 5B staging allowlist for a separately authorized publication

~~~text
docs/post-approval/agent_on_duty_architecture.md
docs/post-approval/agent_on_duty_business_workflow.md
docs/post-approval/agent_on_duty_evaluation.md
docs/post-approval/agent_on_duty_handover.md
docs/post-approval/agent_on_duty_progress.md
scripts/evaluate.py
scripts/post_approval_demo/check.mjs
scripts/post_approval_demo/serve.py
scripts/run_benchmark.py
scripts/run_ocr_sensitivity.py
src/agent_on_duty/api.py
src/agent_on_duty/audit/actions.py
src/agent_on_duty/audit/reports.py
src/agent_on_duty/audit/revisions.py
src/agent_on_duty/audit/store.py
src/agent_on_duty/audit/workflow.py
src/agent_on_duty/evidence.py
src/agent_on_duty/extraction/check.py
src/agent_on_duty/extraction/extract.py
src/agent_on_duty/pipeline.py
src/agent_on_duty/retrieval/path_b.py
src/agent_on_duty/ui/app.py
tests/test_action_persistence.py
tests/test_benchmark_validation.py
tests/test_database_identity.py
tests/test_discrepancy_reports.py
tests/test_evidence_reliability.py
tests/test_hitl.py
tests/test_post_approval_integration.py
tests/test_post_decision_actions.py
tests/test_report_approval.py
tests/test_report_communication.py
tests/test_report_revisions.py
tests/test_workflow_api.py
tests/test_workflow_status.py
web/src/app/approvals/page.tsx
web/src/components/decision.tsx
web/src/lib/api.ts
~~~

### Draft PR #10 update

Batch 5B closes the local contract-applicability and queue findings. Required evidence with multiple or missing linked agreement candidates stays uncertain, so payment authorization and new supplier reports remain blocked. Finished unreliable or uncertain reviews are visible even without discrepancy flags. Backend regression passed 317 tests, including all EV01-EV12 selectors. Both affected Chrome modes passed. Shared-code review is pending. Research row/page attribution and structured OCR reconciliation remain Stream B work.

### Published candidate and teammate follow-up

Batch 5C published commit af53acd65278f0a18c6e46724544a400b7bec2f8 as the head of open PR #10. The local follow-up addresses the Approvals refresh-warning comment and clarifies the clean demo in the five-minute guide. If the outcomes reload fails after a commitment, remain on Approvals and follow the refresh warning or the verification link. The existing decision and ledger/report actions remain saved. See the [follow-up evaluation](agent_on_duty_evaluation.md#a38-teammate-review-follow-up) for commands and results. A38 and M6 remain IN_PROGRESS.
