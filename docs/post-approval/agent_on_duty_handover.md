# Agent on Duty — synthetic demo and handover

**A38 VERIFIED · M6 VERIFIED for the retained MVP scope · 2026-12-08**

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

Batch 5C published commit af53acd65278f0a18c6e46724544a400b7bec2f8 as the head of open PR #10. The local follow-up addresses the Approvals refresh-warning comment and clarifies the clean demo in the five-minute guide. If the outcomes reload fails after a commitment, remain on Approvals and follow the refresh warning or the verification link. The existing decision and ledger/report actions remain saved. See the [follow-up evaluation](agent_on_duty_evaluation.md#a38-teammate-review-follow-up) for commands and results. At that checkpoint, A38 and M6 were IN_PROGRESS.

### Stream A closure and Stream B handover

PR #10 merged at a419f379eb4476f8026f1ad3fbdea6f18492184f. Use that commit for the integrated Stream A demo. The [evaluation](agent_on_duty_evaluation.md#stream-a-closure) records the source-tree comparison and separate test snapshots. Stream B starts on feature/sara/extraction-page-refs from this merge. M5 and A36 remain DEFERRED.

## Stream B team meeting summary

The regression is green and the two native-text seeds match ground truth on extraction and independent calculator checks. Live research acceptance is open. The saved four-case matrix produced no recommendation or reliable clean case. Successful real OCR recognition is blocked on the B3 workstation. The missing-engine safeguard passed. [Evidence and diagnosis](agent_on_duty_evaluation.md#batch-b4-blocker-assessment)

| Owner | Decision needed | Acceptance still to run |
| --- | --- | --- |
| Mohi and Navya | Approve or revise the workstation-only Path B JSON-array compatibility proposal. | Replay the saved call and cover scalar, list, mapping, invalid input, file cap, path resolution and unchanged non-workstation behavior. Confirm correct physical citations. |
| Allen and Rishiktha | Agree on an existing responsive local Ollama host and matched model and retrieval settings for the next workstation matrix. | Finish both seeds on both paths and compare citations, calculator, recommendation and saved verdict against ground truth. For a live RELIABLE clean case, verify one exact local authorization and duplicate protection. |
| Navya and Sara | Identify an existing workstation with usable Tesseract and language data. | Run real OCR on the isolated mixed invoice. Verify text and control totals against the PDF, physical page and reconciliation status, and retained authorization and report safeguards. |

The [report architecture](agent_on_duty_architecture.md#56-area-2-extraction-and-evidence-architecture) is ready for Section 5 review. A38 and M6 remain VERIFIED for merged Stream A. M5 and A36 remain DEFERRED. Shared changes and publication await review.
## 2026-12-09 — Stream B team decisions and B5 handover

### Updated team agreement

The workstation-only Path B JSON-array compatibility proposal from B4 is superseded by the team-approved shared correction in `ReadArgs._normalise()`.

Mohi and Navya agreed that the correction should apply to the Path B read tool in research and assisted modes and be reviewed through a separate small PR against main before the official benchmark freeze.

### B5 delivery status

| Item | Status |
| --- | --- |
| Shared normalization implementation | VERIFIED locally |
| Seven new regression tests | VERIFIED |
| Targeted regression suite | 23 passed in 64.83 s |
| Final Git scope and whitespace review | VERIFIED |
| Commit and branch publication | VERIFIED — `30b409e2467cdd8fd26e10d05379b53fb0f33402`; remote branch matched |
| Pull request creation | COMPLETE — [PR #11](https://github.com/mohiyudheengulam-lgtm/APMG/pull/11) |
| Teammate PR review | OPEN |
| Merge | OPEN |
| Integrated Stream B live acceptance | OPEN |
| Successful real OCR acceptance | OPEN |

Branch: `fix/sara/readargs-json-array`

Baseline: `a419f379eb4476f8026f1ad3fbdea6f18492184f`

The separate B5 PR is restricted to:

- `src/agent_on_duty/agent/react.py`
- `tests/test_agent.py`

The commit message is `fix: normalize JSON-array read tool arguments`. It contains exactly two files, 64 insertions and 3 deletions. Staged and committed whitespace checks passed; the local working directory was clean after commit. The authorized push succeeded, the remote feature branch matched the local commit, and remote `main` remained at `a419f379eb4476f8026f1ad3fbdea6f18492184f` immediately after push. No tests were run during publication. The existing post-migration targeted regression evidence is 23 passed in 10.02 s.

The correction handles JSON arrays encoded as strings in both `paths` and `path`, while preserving existing normalization and the combined five-file limit.

No additional dependencies or benchmark configuration changes were introduced.

Detailed test evidence is available in the [B5 evaluation](agent_on_duty_evaluation.md#batch-b5-shared-readargs-normalization).

### Remaining responsibilities

| Owner | Next action |
| --- | --- |
| Sara | Coordinate review and integration of published PR #11; provide the existing mixed OCR fixture and complete Stream B documentation. |
| Mohi and Navya | Review the shared normalization correction and coordinate integration before benchmark freeze. |
| Team Mac workstation operator | Run the agreed four-case live sanity matrix with the benchmark model and matched settings. Return audit JSONs and timings. |
| Navya and Sara | Coordinate successful real OCR validation using Tesseract and the existing mixed-invoice fixture. |
| Rishiktha | Coordinate Path A evidence and calculator citation review. |
| Allen | Coordinate benchmark isolation, evidence review and the final agreed main commit for official bench1. |

### Live verification handoff

The agreed functional matrix uses `seed_01_packaging_fasteners` and `seed_02_electronic_components` through both Path A and Path B in research mode.

Use `qwen3:1.7b`, `nomic-embed-text`, the existing benchmark options and the agreed Mac environment settings.

Use a separate non-bench1 tag. These sanity checks are not the official comparative benchmark.

The previous fallback smoke runs did not establish completed recommendations or reliable clean cases. Their test-harness timeouts and fallback model substitution must not be interpreted as official benchmark outcomes.

Final Stream B acceptance requires testing the integrated B1/B2/B5 candidate, not only the isolated B5 correction.

### Known blockers

- Codex Git and file command execution in the restored local workspace is available. The Microsoft Store-based Python environment still fails when launched through Codex; use manual PowerShell for Python tests.
- B5 was completed manually in VS Code and PowerShell.
- The existing shared Git maintenance lock remains untouched.
- Teammate review and merge of B5 PR #11 remain pending.
- Successful live verification and real OCR recognition remain pending.

### Handover and benchmark freeze

Complete individual development, integration testing and handover by 2026-12-15.

Coordinate benchmark-affecting changes before Allen starts official bench1. Freeze one agreed main commit and preserve the benchmark configuration and dataset.

Do not claim live acceptance based only on deterministic regression results.

The report architecture in Section 5.6 remains ready for team review.

A38 and M6 remain VERIFIED for the merged Stream A scope. M5 and A36 remain DEFERRED. B5 local implementation, regression and branch publication are VERIFIED; PR creation is complete. Teammate review, merge, Stream B live acceptance and successful OCR recognition remain OPEN.

## 2026-12-09 — Local repository migration handover

**Migration and development recovery: VERIFIED, with a documented Codex Python execution limitation.**

### Workspaces

All new locations are under `%USERPROFILE%\source`:

| Location | Purpose | Branch |
| --- | --- | --- |
| `APMG-local` | Central Git repository; not a development workspace | — |
| `APMG-local-readargs-fix` | Isolated B5 fix | `fix/sara/readargs-json-array` |
| `APMG-local-stream-b` | Stream B development | `feature/sara/extraction-page-refs` |
| `APMG-local-post-approval` | Preserved older development work | `feature/sara/post-approval-actions` |

B5 and Stream B retain HEAD `a419f379eb4476f8026f1ad3fbdea6f18492184f`. Work in the matching development workspace; do not use the central repository as a worktree.

### Environment setup and Codex workaround

B5 and Stream B have independent Python environments. Their setup command was:

~~~powershell
uv sync --locked --offline --python 3.12.10 --group dev
~~~

This uses Python 3.12.10, pytest 9.2.0 and uv 0.13.1. `pyproject.toml` and `uv.lock` are unchanged. Workspace-specific imports were verified. A stale `PYTHONPATH` was cleared from the manual PowerShell session.

Codex PowerShell and Git commands work in the new local B5 workspace. Python execution through the Microsoft Store-based 3.12.10 environment fails in Codex but works from manual PowerShell. Conventional Python 3.12.3 ran through Codex with exit code 0. The exact launcher/sandbox cause is not confirmed. Preserve the existing 3.12.10 environments. Use manual PowerShell for Python tests and Codex for targeted inspection, implementation and documentation. Defer further interpreter troubleshooting until after the December 15 deadline.

The migration regression results are recorded in the [evaluation](agent_on_duty_evaluation.md#2026-12-09--local-repository-migration-and-development-recovery): B5 23 passed in 10.02 seconds; Stream B 339 passed with one existing Starlette deprecation warning in 91.45 seconds. Both workspaces passed `git diff --check`. Timing differences are operational observations, not controlled benchmark results.

### Preservation and remaining work

The verified backup is `%USERPROFILE%\source\APMG-backup-20261209-140510`. It contains a complete-history Git bundle, all six local branch tips, tracked-change binary patches, untracked documentation and a precautionary source copy. `git fsck` passed and all 19 compared files matched original SHA256 hashes. The original repository, worktrees and backups remain preserved; sandbox protection was not weakened. Do not delete or clean the original Google Drive repository or backup as part of this handover.

The central repository's `origin` URL and standard fetch refspec match the original. No GitHub fetch, push, commit or merge was performed; remote access and push permission remain unverified. Ignored runtime databases, generated frontend assets and complete demonstration runtime state are not claimed as migrated.

Next: coordinate teammate review and merge of B5 PR #11, complete B6 live verification and successful real OCR recognition, then finish B7 integration regression, documentation and handover. B5 local implementation, targeted regression and branch publication are VERIFIED; PR creation is complete. Review, merge, B6 live acceptance, successful OCR recognition and B7 integration/handover remain OPEN. Existing A01–A38 and M1–M6 statuses are unchanged. Keep the December 15 deadline in view.

## 2026-12-09 — End-of-session handover checkpoint

This checkpoint supersedes earlier summary statements in this handover that say B5 publication is pending or Codex command execution is blocked. Those statements remain historical; dated work and test evidence above are preserved.

Current cross-document status: Stream A A38/M6 VERIFIED for the retained MVP scope; PR #10 merged. A27–A33, A36 and M5 remain DEFERRED. Stream B B1–B5 implementation, testing and publication scopes are complete. B6 live research and successful OCR acceptance, and B7 final integration and handover remain OPEN. The B3 live matrix is inconclusive; its 100-second timeout was a test-harness setting and fallback-model runs were smoke tests only.

### Current refs, publication and completion

| Work | Workspace | Branch and commit | Status |
| --- | --- | --- | --- |
| Stream B working tree | `%USERPROFILE%\source\APMG-local-stream-b` | `feature/sara/extraction-page-refs` at `a419f379eb4476f8026f1ad3fbdea6f18492184f` | Current unpublished Stream B changes preserved locally |
| B5 fix | `%USERPROFILE%\source\APMG-local-readargs-fix` | `fix/sara/readargs-json-array` at `30b409e2467cdd8fd26e10d05379b53fb0f33402` | Published; PR #11 created; review and merge OPEN |
| Central Git repository | `%USERPROFILE%\source\APMG-local` | Central repository, not a development workspace | Local repository/worktrees verified |
| Older development work | `%USERPROFILE%\source\APMG-local-post-approval` | `feature/sara/post-approval-actions` | Preserved |

Stream A A38/M6 remains VERIFIED for the retained MVP scope; PR #10 merged. A27–A33, A36 and M5 remain DEFERRED. Stream B B1–B5 implementation, test and publication scopes are complete. B5 commit `30b409e2467cdd8fd26e10d05379b53fb0f33402` contains exactly `react.py` and `test_agent.py`, 64 insertions and 3 deletions; checks passed, the working directory was clean after commit, push succeeded and remote feature ref matched. PR [#11](https://github.com/mohiyudheengulam-lgtm/APMG/pull/11) was created. Stream B working-tree changes have not been published.

### Evidence and limitations

- B5 post-migration targeted regression: 23 passed in 10.02 seconds. No tests were run during publication.
- Stream B post-migration backend regression: 339 passed, one existing Starlette TestClient/httpx deprecation warning, in 91.45 seconds.
- The independent local Git repository and restored worktrees were verified. The original repository and backup remain preserved.
- Codex Git and file operations work. Microsoft Store-based Python execution inside Codex remains unresolved; run Python tests manually in PowerShell.
- B3 live research acceptance is inconclusive. The 100-second timeout was set by the test harness, not the application. Fallback-model runs were smoke tests only.
- Successful real OCR recognition, B6 live acceptance and B7 final integration/regression remain OPEN. No actual bank payment, email transmission or supplier dispatch is claimed; documented workflow evidence is local authorization/export and a separate human-confirmed dispatch simulation.

### Resume here

**Next unfinished task: locate and verify the existing synthetic B3 mixed-invoice OCR fixture for teammate testing.** Fixture root: `%TEMP%\aod-b3-14f0a822ccce4cc08fff0fd7909ebe47`.

After that, coordinate PR #11 review and merge, integrate the approved fix with Stream B, perform live research and OCR acceptance, then complete final regression and handover. Teammate help is needed for PR review/merge, the agreed Mac research matrix and access to a Tesseract-enabled OCR workstation.

Section 5 review target: December 10. Individual handover deadline: December 15. Final demonstration: December 22. ChatGPT project documentation synchronization is pending until these updated files are uploaded.
## 2026-12-10 — B6 fixture and OCR handover

### Fixture and saved evidence

The synthetic mixed invoice is at `%TEMP%\aod-b3-14f0a822ccce4cc08fff0fd7909ebe47\mixed-ocr`. Its PDF copies are included in `%TEMP%\AOD-B6-OCR-Handover\fixtures`. See `SHA256SUMS.txt`, `GROUND_TRUTH.md` and `README.md` in that package. The PO and goods receipt match the seed documents exactly by hash. The invoice is augmented, so it intentionally differs from the original seed. Expected added page content: `OCR row TEST-010 2 12.00 24.00`, `Net 24.00`. Native invoice controls remain RE-2026-10457, net 3685.10, VAT 700.17, gross 4385.27 EUR.

The saved B3 result identifies page 1 native and page 2 image-only; Tesseract was absent and page 2 was skipped, producing UNRELIABLE evidence. The relevant prior gate script/result are copied as historical scripted evidence. This verifies the missing-engine safeguard only. The current session did not independently verify PDF structure or page-2 appearance because the Python interpreter/PyMuPDF were unavailable; Navya must confirm these on the OCR workstation as part of the run. No OCR success is claimed.

### Navya acceptance run and return package

Use the exact commands and disposable-storage setup in the package README from the repository root on the same OCR-enabled machine used for demo/rehearsal. Record OS, branch and exact commit, Python, Tesseract version/languages/executable, model configuration and all three hashes. Run actual application extraction and preserve raw OCR, structured extraction, page provenance/status, printed totals, reconciliation reasons and saved evidence verdict. Exercise the real backend authorization/report guards with isolated storage; successful OCR must not itself authorize payment. Confirm reasoned rejection remains possible and unauthorized supplier report creation is blocked. Label any scripted model separately from real OCR and live LLM results. Return the complete output folder and any failure trace; do not send confidential material (fixtures are synthetic).

### Integration and remaining status

The teammate-reported main commit `0af83e7` and 334-test / 24-package results are not independently verified. B1/B2 functionality remains unpublished in the Stream B feature branch, so main alone cannot establish complete Stream B acceptance. Coordinate integration before final candidate acceptance. B6 successful OCR and live research matrix remain OPEN; B7 final integration, regression and handover remain OPEN. Do not mark B6 VERIFIED until both acceptance evidence sets are collected.

### Finalized portable archive — 2026-12-10

Transfer the reviewed package as `%USERPROFILE%\source\AOD-B6-OCR-Handover.zip` (SHA256 `DF03FAF808D35FCDBAC4CF0CB5741CA252786F622539E2493369DDB61CA0354D`). Archive inspection found exactly 13 entries: three synthetic PDFs; README, ground truth and fixture manifest; three portable scripts; and selected historical B3 creation/gate scripts and results. No credentials, confidential documents, databases, caches or environments are included. The README now distinguishes missing-engine history from successful-OCR acceptance and gives Windows/macOS commands with isolated output, index and database homes. `fixture_integrity.py` checks the two-page/native-text/image conditions and writes a local page-2 render. `successful_ocr_backend_gate.py` evaluates the actual current verdict after requiring successful physical page-2 OCR, then verifies backend safeguards using a scripted finish-only model; it is not live LLM evidence.

The scripts passed syntax compilation. Local PDF inspection and rendering remain pending because the available Python lacks PyMuPDF; no installation or OCR run was attempted. Navya should run the fixture-integrity, extraction and backend commands on the OCR-enabled demo workstation and return environment details, rendered page 2, structured/raw outputs, verdict and isolated ledger/report outcomes. Successful OCR and live research acceptance remain outstanding; B6 is not VERIFIED. B1/B2 integration is still needed for full Stream B acceptance.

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

## B7.4 publication preparation

Implementation commit: 814ab6f3910261bdd7f0bec24b2029d0c3805179. Base: 0af83e7b0e1aeed60dfef9da5a48ccc56cb2a155. Feature branch: feature/sara/stream-b-integration-20261210. The documentation commit is separate. Targeted regression passed 166 tests in 33.04 s and full regression passed 356 tests in 84.20 s, each with zero failures, one skip and the known Starlette httpx warning. One real mixed-invoice OCR test was skipped. The exact runtime skip reason was not captured; the test's documented skip conditions are unavailable Tesseract or unavailable German OCR language data. Publication, team review, successful real OCR and live research acceptance remain outstanding.

## December 10 final publication and handover checkpoint

Stream A's retained implementation scope remains VERIFIED. Stream B implementation, integration, regression and feature branch publication are complete within their tested scope. Git verification confirmed that feature/sara/stream-b-integration-20261210 tracks the published remote feature branch at 9286933bc770fefc5fa4db34aef49afcf6df8c37. The implementation commit is 814ab6f3910261bdd7f0bec24b2029d0c3805179 and the integration base is 0af83e7b0e1aeed60dfef9da5a48ccc56cb2a155. The integration worktree was clean before these local checkpoint edits.

The developer confirmed creation of [PR #12](https://github.com/mohiyudheengulam-lgtm/APMG/pull/12), sending the teammate handover and delivering AOD-B6-OCR-Handover.zip. Team review and an approved merge remain pending. The archive SHA256 is DF03FAF808D35FCDBAC4CF0CB5741CA252786F622539E2493369DDB61CA0354D.

The developer confirmed the expected 14 intentionally preserved tracked modifications in APMG-local-stream-b on feature/sara/extraction-page-refs at a419f379eb4476f8026f1ad3fbdea6f18492184f. These files are a recovery copy. Keep the original workspace and %USERPROFILE%\source\APMG-local-stream-b-B7.1-preserve.patch through the December 22 demonstration. Patch SHA256: C5393348A8151BAC136725FFAB007EA3ED687731C746DF4751FF30C540BB8E42.

The corroborated targeted regression recorded 166 passed in 33.04 seconds. Full regression recorded 356 passed in 84.20 seconds. Each had one skip, zero failures and one known Starlette dependency warning, which remains deferred. Python 3.12.10 and pytest 9.2.0 were used with verified integration workspace imports. The skipped node was test_ocr_language_and_read_args.py::test_mixed_invoice_keeps_native_text_and_ocr_page_evidence. It requires Tesseract and German OCR language data. The exact runtime skip reason remains unresolved.

B6 and overall B7 remain open. On the exact published candidate, complete independent fixture integrity verification and real OCR acceptance. Return workstation and software details, Tesseract version and languages, physical-page OCR and extraction results, native financial controls, the saved reliability verdict, and payment authorization and supplier report gate outcomes. Record live research acceptance separately. Benchmark equivalence, PR review and approved merge, and ChatGPT project documentation synchronization remain pending.

Begin the next session with incoming teammate acceptance evidence and PR review feedback. Investigate new defects, failed acceptance criteria, changed team code or unresolved review findings. Prioritize acceptance, benchmark coordination, handover and demonstration preparation. Reuse the completed repository audit, B1/B2 implementation, B5 normalization, missing-engine investigation, B6 fixture preparation, integration, regression and publication evidence. Additional features require approval.

## 2026-12-12 — Corrected B6 portable package

The original archive remains at `%USERPROFILE%\source\AOD-B6-OCR-Handover.zip`, SHA256 `DF03FAF808D35FCDBAC4CF0CB5741CA252786F622539E2493369DDB61CA0354D`. The corrected local archive is `%TEMP%\AOD-B6-OCR-Handover-corrected-20261212.zip`, SHA256 `D112605B3A44FBF7CD7CC7B62532DA942549CD60F1B5B36BCA7B3BDC71F94815`.

The two scripts are portable archive entries. In `acceptance.py`, the `page2.ocr_status.value` check now expects `"success"`. In `successful_ocr_backend_gate.py`, the `page2.get("ocr_status")` check expects the same value. Archive comparison confirmed the same 13 entries and exact content equality for the other 11, including the README, fixture manifest and historical B3 evidence. All three PDFs matched the manifest. The README describes the checks without embedding a status literal, and the manifest contains fixture hashes only.

[Mohi's macOS results](agent_on_duty_evaluation.md#2026-12-12--b6-teammate-ocr-evidence) cover fixture structure, English OCR on the image-only page, the UNCERTAIN verdict and the scripted backend safeguard. Mohi also reported 356 passes, one skip, identical benchmark extraction to main across 24 packages and clean merge compatibility.

Use the corrected archive for the demo workstation run. After extraction, set the README's `$handover` variable to the corrected package's extraction directory. Run Python syntax validation manually in the existing PowerShell environment because Microsoft Store Python execution inside Codex remains unresolved. Run the fixture, OCR and scripted backend checks with German OCR language data and return environment details, native financial controls, physical-page outputs, verdict and gate results. Complete the agreed live research matrix separately and retain its audit JSONs and timings. B6 and overall B7 remain OPEN. Close PR #12 review and approved merge, capture benchmark equivalence evidence for the agreed baseline, and finish the handover and documentation synchronization.

## 2026-12-13 — Validated package delivery

The permanent corrected archive is `C:\Users\saray\source\AOD-B6-OCR-Handover-corrected-20261212.zip`. Sara’s manual SHA256 comparison returned `True` against `D112605B3A44FBF7CD7CC7B62532DA942549CD60F1B5B36BCA7B3BDC71F94815`. Both corrected scripts passed manual `py_compile` with exit code 0. The portable script correction is **VERIFIED** within its correction and validation scope.

Sara sent the corrected package and PR #12 link to Mohi and Navya, and requested German-enabled demo workstation acceptance from Navya. Use the permanent copy for the workstation checks described above. B6 and overall B7 remain **OPEN**. German OCR, the live research matrix, PR #12 review and approved merge, benchmark baseline agreement and final handover closeout are pending.

## 2026-12-13 — Individual handover checkpoint

Individual handover is due **December 15, 2026**. The final demonstration is **December 22, 2026**. This checkpoint is ready for review with the team-dependent acceptance items listed below.

| Item | Current record |
| --- | --- |
| Stream A | Retained A38/M6 scope VERIFIED. PR #10 merged at `a419f379eb4476f8026f1ad3fbdea6f18492184f`. |
| Stream B | Implementation `814ab6f3910261bdd7f0bec24b2029d0c3805179`. Published acceptance candidate `9286933bc770fefc5fa4db34aef49afcf6df8c37` is the candidate Mohi tested on December 12. [PR #12](https://github.com/mohiyudheengulam-lgtm/APMG/pull/12) is on `feature/sara/stream-b-integration-20261210` and awaits review and approved merge. |
| Documentation | Latest published documentation checkpoint `707001fdae7b15260d4abdea49e7f5736ef7c4d6` follows the tested candidate. Sara confirmed ChatGPT project documentation synchronization completed after that publication. |
| OCR package | The corrected archive and PR #12 link were delivered to Mohi and Navya. The permanent copy is `C:\Users\saray\source\AOD-B6-OCR-Handover-corrected-20261212.zip`. SHA256 `D112605B3A44FBF7CD7CC7B62532DA942549CD60F1B5B36BCA7B3BDC71F94815` matched. All three fixture hashes were preserved and both corrected scripts passed syntax validation. |
| Navya | German OCR acceptance on the demo workstation requested. Results pending. |
| Mohi | Sara confirmed sending the request for the four-run Mac research matrix covering both seeds on both paths. Results pending. [Run and evidence requirements](agent_on_duty_evaluation.md#b6-live-acceptance-requirements) |
| Benchmark | Agree on the frozen baseline before official bench1. Mohi’s 24-package extraction comparison is teammate-reported. |

The retained Stream A demo, integrated regression evidence and portable script correction are ready to hand over. **B6 remains OPEN** for both teammate results. **Overall B7 remains OPEN** for review, approved merge, benchmark baseline agreement and acceptance closeout. Record any results received before December 15 and carry pending items forward explicitly.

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
