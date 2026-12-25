# Agent on Duty --- Progress and evidence log

**Updated:** 2026-12-08. **Current checkpoint:** Stream B Batch B1. **A38:** VERIFIED. **M6:** VERIFIED for the retained MVP scope.

## Status summary

| Milestone | Status |
| --- | --- |
| M1 | VERIFIED — design decisions recorded and pinned baseline passed. |
| M2 | VERIFIED — A07–A13 complete |
| M3 | VERIFIED — approved report export and manual dispatch attestation tested end to end |
| M4 | VERIFIED — persistent status and append-only history verified end to end |
| M5 | DEFERRED |
| M6 | VERIFIED for the retained MVP scope — A36 deferred |

## Evidence already available (do not repeat without reason)

  ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Evidence ID       Source/date                                                              Finding                                                                                                                                                                                                  Confidence / limitation
  ----------------- ------------------------------------------------------------------------ -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- -----------------------------------------------------------------------------------------------
  E01               Codex Area 2 investigation, Dec 1 (`Pasted text(20261201-112922).txt`)   HEAD `81c51df64cd10e04f84a58f0d36ba4d166831afd`, branch `fix/incomplete-verification`, clean; upstream `85f1c4a`, 3 ahead; fetched main `fd437e9`, 24 commits absent from HEAD and 3 HEAD-only commits   Reported by Codex, historical snapshot; refresh current Git facts only

  E02               Same report, §6                                                          38 tests passed in 140.06 s using `python -B -m pytest -p no:cacheprovider -rA`; scripted agent responses; main tests inspected not executed                                                             Reported execution on HEAD only; not independently rerun

  E03               Same report, §3--4                                                       Existing local FastAPI/Next.js and Streamlit, SQLite review, JSON audit, PyMuPDF extraction, RAG/OKF, local Ollama; `approve()` decision boundary                                                        Reported code inspection; check relevant current interfaces only

  E04               Same report, §4.8                                                        Cache reuse may not check PDF content; extraction repeated; multiple same-role docs may conflict                                                                                                         Reported implementation behavior; correction-specific runtime impact unverified

  E05               `sara_post_approval_prompt.md`, goal/rules                               Meeting 6 downstream actions requirement; demo 2026-12-22; proposed actions, ledger, notes, trigger, API/UI and tests                                                                                    User-provided specification; not evidence of implementation or independent meeting transcript

  E06               Dec 1 discussion                                                         User selected report approval, supplier communication, case status and corrected invoice workflow                                                                                                        Agreed direction; detailed semantics still pending
  ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## Existing contributions to preserve

Codex reported Git authorship under `sara84`: `e5f7a2e` completion guard and `85f1c4a` Windows/Unicode fixes (reached main at audit time); `378010c`, `c19d890`, `81c51df` assisted completeness and physical page/OKF citation improvements (three unique local commits at audit time). Authorship metadata does not independently establish personal implementation. Do not discard these commits or claim unverified work.

## Historical decision log (December 3 and earlier)

  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  ID                      Decision                                                                          Status
  ----------------------- --------------------------------------------------------------------------------- ---------------------------------------------------------------------
  D01                     Prioritize discrepancy resolution over OCR                                        Agreed direction

  D02                     Keep core processing local; export PDF and .eml, human sends externally           Recommended MVP, confirm with team

  D03                     Ledger records authorization, not actual payment                                  Proposed safety/correctness requirement

  D04                     Separate invoice decision from report approval; bind approval to report version   Proposed design

  D05                     Stable case with immutable invoice revisions and new verification/decision        Proposed design

  D06                     Override meaning, roles and payment policy                                        OPEN; fail closed until clarified

  D07                     Feature branch `feature/sara/post-approval-actions`                               Proposed in uploaded prompt; base and branch creation not confirmed

  D08                     38 task IDs and six milestones                                                    Documentation baseline proposed in this session
  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## Deadline decision (D09 — user approved, 2026-12-03)

Individual implementation, testing, documentation and handover deadline: **15 December 2026**. Final demonstration remains **22 December 2026**. Proposed team benchmark window: 16–21 December, subject to team coordination. Handover must identify the agreed commit, test evidence, setup and known limitations. No task completion status changed. The 38 tasks and six milestones remain unchanged.

## Current task status and dependencies

| Task | Status |
| --- | --- |
| A01 | VERIFIED |
| A02 | VERIFIED — approved base and preservation evidence recorded |
| A03 | VERIFIED — pinned main `7e8e9a91be6faf44eeb8f07bc2708a75d01def6c` |
| A04 | VERIFIED — retained decision and operation policies recorded |
| A05 | VERIFIED — local feature branch and passing pinned test baseline recorded |
| A06 | VERIFIED — minimal design documented against A03 |
| A07 | VERIFIED — workstation action storage, migration, and regression evidence recorded |
| A08 | VERIFIED — committed intent and deterministic local runner |
| A09 | VERIFIED — exact local ledger and authorization safeguards |
| A10 | VERIFIED — append-only action outcomes and audit recovery documented |
| A11 | VERIFIED — manager-controlled retries and concurrent recovery tested |
| A12 | VERIFIED — guarded workstation API and legacy decision path disabled |
| A13 | VERIFIED — action outcomes and role controls tested in Chrome |
| A14 | VERIFIED — saved finding fidelity, field mapping and missing-value policy tested |
| A15 | VERIFIED — deterministic local draft, guarded recovery and integration tested |
| A16 | VERIFIED — exact-version approval, audit integrity and regression tested |
| A17 | VERIFIED — guarded preview, approval and revision workflow tested |
| A18 | VERIFIED — confirmed recipient, exact approved PDF export and recovery tested |
| A19 | VERIFIED — manual dispatch attestation, audit atomicity and revision closure tested |
| A20 | VERIFIED — connected report lifecycle and regression passed |
| A21 | VERIFIED — compatible status migration and legacy evidence preservation |
| A22 | VERIFIED — guarded transitions and durable operation integration |
| A23 | VERIFIED — append-only transition history, retry and concurrency checks |
| A24 | VERIFIED — workstation workflow list, detail and history API |
| A25 | VERIFIED — filterable verification views, role controls and browser checks |
| A26 | VERIFIED — full backend regression and connected browser lifecycle passed |
| A34 | VERIFIED — EV01–EV12 inputs, expected outcomes and procedures recorded |
| A35 | VERIFIED — EV01–EV12, final backend regression and connected browser/demo passed |
| A37 | VERIFIED — Section 5 architecture, local launch, evaluation and limitations documented |
| A38 | VERIFIED — synthetic demo, final validation and merged PR #10 |
| A27–A33, A36 | DEFERRED |

A21–A26 are verified. Navya’s OCR merge gates review of the extraction series. Both Area 5 and Navya’s merges gate the integrated benchmark baseline and coordination of any future rebase. Recipient replacement, resending, dispute closure and authorization replacement await separate policy decisions.

The dated entries below preserve prior decisions, proposals and verification evidence. The December 6 entry establishes the active scope.

## Session log template (append after each work session)

### YYYY-MM-DD --- task ID(s)

-   Objective / starting commit / branch:
-   Changes made (files, functions, rationale):
-   Commands executed and actual results:
-   Evidence (test names, output, commit, artifact paths):
-   Status: OPEN / IN_PROGRESS / BLOCKED / VERIFIED / DEFERRED
-   Decisions and limitations:
-   Remaining work / next task:

## Completion rule

Only mark VERIFIED after acceptance criteria in plan are met and evidence is recorded. Record failed tests and partial work. Update this file and the relevant workflow/plan section in the same session; do not duplicate full logs or confidential document contents.


## 2026-12-03 — A01 targeted baseline refresh

**Status: VERIFIED. Next task: A02, pending Sara’s confirmation.** This entry supersedes the initial A01 OPEN status above. M1 remains open, and A02–A38 and M2–M6 retain their prior status. A01 meets the plan’s criteria through the recorded branch, HEAD, remote freshness and working-tree status below, compared against historical evidence E01–E06.

- Repository root: <original-checkout>. Branch: fix/incomplete-verification. HEAD: 81c51df64cd10e04f84a58f0d36ba4d166831afd. Remote: origin (GitHub, mohiyudheengulam-lgtm/APMG). Upstream: origin/fix/incomplete-verification at 85f1c4a6e69f8f5c2f98e6232d65153cb2eeb5fd. Ahead/behind: 3/0 versus upstream and 3/26 versus origin/main.
- Working tree: four untracked files under docs/discrepancy_resolution/ (agent_on_duty_plan.md, agent_on_duty_progress.md, agent_on_duty_business_workflow.md and agent_on_duty_instructions.md). No tracked modifications, staged files or untracked application files. Keep the four local documents with the handover and confirm how to track them in A02.
- Remote freshness: the initial fetch updated origin/main and discovered origin/area5-fixes-dec2. It exited 0 but automatic maintenance reported an existing packed-refs.lock and failed its pack-refs task. A second fetch with automatic maintenance disabled exited 0 without errors and confirmed the refs on 2026-12-03. Fetch updates the local record of GitHub branches without changing checked-out application files or pushing. The lock was left in place.
- Compared with E01: branch and HEAD match. The upstream remains at 85f1c4a with three local commits ahead. Main advanced from fd437e9 to 7e8e9a91be6faf44eeb8f07bc2708a75d01def6c. Main-only commits increased from 24 to 26. The two additions, 9f6b0c8 and 7e8e9a9, added and then removed docs/sara_post_approval_prompt.md, leaving no net tracked file changes between the two main snapshots. E05 remains historical specification evidence. E02’s 38 passing tests in 140.06 seconds remain the December 1 result. No tests were run in A01.
- Contributions: 378010cd328d53b33be8b50bbaf7dde4a9d7a1ac (assisted verification completeness), c19d8909e0e4d3ef2f17c99fcda95ea29f9169ca (source pages for lines and surcharges) and 81c51df64cd10e04f84a58f0d36ba4d166831afd (structured Path B source pages) are all accessible and in HEAD. None is in origin/main by commit ancestry. Equivalent changes under different commit IDs were outside this check.

### Preliminary workflow overlap

Each status below applies to changes since the recorded baseline on HEAD and origin/main, plus the three commits unique to the newly discovered origin/area5-fixes-dec2 branch. Integration points and runtime behavior remain for A03 and A05.

| Workflow capability | Status in inspected changes |
| --- | --- |
| Post-decision actions | Not found. The main commits only added and removed the specification. |
| Payment authorization ledger | Not found. |
| Action persistence and audit records | Not found for downstream actions. Existing decision audit remains historical evidence E03. |
| Discrepancy report generation | Not found. The teammate calculation changes supply potential report inputs. |
| Manager report approval | Not found. |
| Supplier communication export | Not found. |
| Case status management | Not found. |
| Corrected invoice uploads | Not found. |
| Invoice versioning and re-verification | Not found. The teammate retrieval change batches embedding requests. |

The area5 branch is based on 7e8e9a9 and points to 5bb2165530996a54b6084c86ba09977d92f59844. Commit 5bb2165 changes src/agent_on_duty/tools/calc.py functions quantity_variance(), price_variance(), line_total_variance() and unmatched_lines(), including item grouping, missing amounts, rounding and source references. If the team integrates it, those findings can change report content. Commit 977bfd1 changes _embed() and adds _embed_batch() in src/agent_on_duty/retrieval/path_a.py. Commit 724916b adds calculation, embedding and chunking tests. These commits are outside origin/main at this snapshot.

### Commands and results

- Read the four project documents with Get-Content. Used git rev-parse --show-toplevel, git remote, git config --get-all remote.origin.fetch, git rev-parse HEAD '@{upstream}' origin/main and git rev-parse --abbrev-ref --symbolic-full-name '@{upstream}' to identify root, remote, refspec and commits.
- Ran git -c fetch.prune=false -c remote.origin.prune=false fetch origin, then git -c fetch.prune=false -c remote.origin.prune=false fetch --no-auto-maintenance origin. Results are recorded above.
- Ran git status --porcelain=v1 -uall --branch, git diff --name-only and git diff --cached --name-only. Status listed only the four untracked documents. Both diff commands returned empty.
- Ran git rev-list --left-right --count 'HEAD...@{upstream}' and git rev-list --left-right --count HEAD...origin/main. Results were 3/0 and 3/26.
- Used git log --format='%h %s' --name-status fd437e9..origin/main and git diff --name-status fd437e9 origin/main to confirm two main commits with no net file changes. The corresponding 81c51df..HEAD log and 81c51df-to-HEAD diff returned empty.
- Used git show -s --format='%H %s' and git merge-base --is-ancestor for each of the three contributions. Exit 0 against HEAD means included. Exit 1 against origin/main means absent by ancestry.
- Used git rev-parse to identify origin/area5-fixes-dec2, git merge-base origin/main origin/area5-fixes-dec2 to identify its base, and git log --format='%h %s' --name-status origin/main..origin/area5-fixes-dec2 to list its three commits. Used git diff --stat and git diff --unified=0 against origin/main for that branch’s code and test definitions. The diff covered two source files and four test files.

### Recommendation and handoff

For A02, seek team agreement to start the feature from the current origin/main snapshot or the team’s designated integration commit if pending changes are expected. Keep fix/incomplete-verification pointing to the existing work and agree whether to bring the three commits into the new base through a reviewed cherry-pick or a separate integration PR. Cherry-picking copies selected changes onto the new branch. Check conflicts and behavior before relying on the resulting baseline. Confirm the area5 branch’s integration timing, ownership of shared workflow code and how to track the four untracked documents. No branch strategy was executed. A03 maps existing decision and verification interfaces. A05 runs baseline tests after base and branch approval.


## 2026-12-03 — A02 preserve contributions and select baseline

**Status: IN_PROGRESS.** A01 remains VERIFIED. Review is complete. A02 awaits team approval of the exact baseline and the preservation strategy. The existing branch still references all three commits.

- Started on fix/incomplete-verification at 81c51df64cd10e04f84a58f0d36ba4d166831afd. Local origin/main is 7e8e9a91be6faf44eeb8f07bc2708a75d01def6c and origin/area5-fixes-dec2 is 5bb2165530996a54b6084c86ba09977d92f59844, as in A01. The four discrepancy-resolution documents are still untracked. No other changes appeared in status. No fetch, trial integration or tests were run.

| Commit | Main comparison and recommendation |
| --- | --- |
| 378010c | Adds extraction/check.py check_completeness() and gates pipeline.py verify() on usable typed invoice, purchase order and goods receipt records with lines. Main gates assisted mode on check_package().status and lacks this completeness gate. Main Path B convert() still calls _record_concept() for recognized transaction documents, where an absent record reaches model_dump(). The commit routes those documents to _text_concept(). Both improvements remain relevant for safe assisted fallback, including future re-verification. Adapt in a separate review. Main edits Path B metadata and presentation in the same function. The extraction check, pipeline and affected robustness test file match the pre-series versions. |
| c19d890 | extraction/extract.py extract_document() and _lines() attach each row and surcharge to the physical PDF page while retaining the document-level reference. Main still accumulates rows and charges and assigns the first-page reference. Retain for report evidence. Candidate for reviewed cherry-pick in a separate integration branch after the completeness work, since tests/test_robustness.py shares context with 378010c. Main has no pre-series drift in the touched extraction and fixture files. Test integration with Area 5, where quantity_variance() can collect references from multiple rows. |
| 81c51df | retrieval/path_b.py _record_concept() exposes a page for each row and surcharge, and lists pages represented by sources from the same PDF. Main partially covers this via concept metadata listing all PDF pages, a source-file hint and PDF-to-concept mapping. Per-row and charge citations still matter for traceable findings. Adapt after c19d890, retain main rendering and lookup behavior, and combine coverage with the existing main tests/test_path_b.py. Both the shared function and independently added test file are conflict points. Review compatibility of concept page metadata and rebuild test artifacts before judging citations. |

### Area 5 and baseline decision

- git merge-base --is-ancestor origin/main origin/area5-fixes-dec2 returned 0. The Area 5 branch includes the pinned main. The diff touches calc.py, Path A embedding and four tests, with no changed workflow or schema files and no direct file overlap with the three contributions. Quantity grouping, missing amounts, rounding and source references can change report content. Path A batching can affect performance comparisons. Start decision-triggering, durable actions and report workflow against existing Finding and SourceRef interfaces. Use synthetic findings and keep report formatting separate from calculator logic. Verify evidence, missing amounts and resulting findings on the agreed integrated demo baseline. Avoid mixing benchmark runs across different commits or artifact sets.
- A, continue on fix/incomplete-verification: preserves working fixes but starts three commits ahead and 26 behind main. Keep it as the preservation branch.
- B, start feature/sara/post-approval-actions from pinned main: recommended default if Area 5 is pending. Main provides a shared starting point, and the workflow can proceed independently. Keep the three extraction/retrieval improvements in separate reviewed integration work.
- C, start the same feature branch from a team-approved integration commit: prefer this if Area 5 has an approved commit before branch creation. Confirm its exact SHA. Do not select the unapproved Area 5 topic tip by default.
- Team decisions: confirm B or C and the exact SHA, Area 5 owner and landing timing, ownership and review order for the completeness and citation fixes, approval for related retrieval/extraction changes, benchmark and demo commits and artifact refresh, and whether the four docs belong in a docs-only commit on the feature branch.

### Proposed operations and preliminary A03 evidence

- After approval, check git status --short --branch, git show-ref --verify refs/heads/fix/incomplete-verification and git ls-tree -r --name-only APPROVED_BASE -- docs/discrepancy_resolution. Back up the four named Markdown files locally to a new folder and compare SHA-256 hashes. Both candidate refs currently have no tracked file in that directory. If the chosen base has a matching filename, stop and reconcile before switching.
- At A05, run git switch -c feature/sara/post-approval-actions APPROVED_BASE. Verify git status --short --branch, git rev-parse HEAD, the preserved branch ref and the four local hashes. The untracked docs normally remain in place when their paths are absent on the new base. Stage the four explicit paths only after team approval for a docs-only commit. Keep the backup through handover. If approved, use a separate integration branch for the earlier fixes, adapting 378010c first, reviewing c19d890 second and adapting 81c51df last.
- A03 leads: src/agent_on_duty/audit/store.py approve() at line 111 is the decision entry point to trace. pipeline.py prepare(), retrieval_for() and verify() at lines 57, 81 and 91 expose package preparation, retrieval and verification persistence via writer.save(). prepare() keys artifacts by retrieval path and package directory name and compares linked contract IDs for cache reuse. Check revision isolation in A03/A06. schemas.py Finding and SourceRef carry findings and document/page references. agent/react.py PathBTools and retrieval/path_b.py PathBBundle.read() are citation interfaces encountered during the comparison.

### Commands executed

Read the four project docs with Get-Content. Used git symbolic-ref --short HEAD, git rev-parse HEAD origin/main origin/area5-fixes-dec2 and git --no-optional-locks status --porcelain=v1 -uall to confirm the starting state. Used git show --format=short --unified=2 on 378010c, c19d890 and 81c51df, targeted git grep -n and git show origin/main:<path> on the corresponding code and Path B tests, and scoped git diff --stat / --unified=2 from 378010c^ to origin/main to check drift. Used git merge-base --is-ancestor origin/main origin/area5-fixes-dec2 and git diff --name-only between those refs to confirm Area 5 ancestry and file scope. Used git ls-tree -r --name-only on both main and Area 5 at docs/discrepancy_resolution to check for tracked-path collisions. Findings are static inspection. Next action is approval of the A02 base and preservation strategy before Git changes. A03 can reuse these notes.


## 2026-12-03 — A03 targeted integration-point inspection

**Status: VERIFIED for pinned main 7e8e9a91be6faf44eeb8f07bc2708a75d01def6c.** Mapped decision writers, API, UI, schema, cache and package storage, and identified existing and missing behavior. Working branch was fix/incomplete-verification at 81c51df64cd10e04f84a58f0d36ba4d166831afd. A01 remains VERIFIED and A02 remains IN_PROGRESS. No runtime tests or Git changes.

### Confirmed on pinned main

- **Human decision:** web/src/components/decision.tsx DecisionForm is used by web/src/app/approvals/page.tsx and web/src/app/verifications/view/page.tsx. Both use POST /api/verifications/{vid}/decision, src/agent_on_duty/api.py decide(). Legacy Streamlit src/agent_on_duty/ui/app.py page_approvals() calls audit/store.py approve() directly against the same workstation DB. README names Next.js as the successor. Deployment use of Streamlit is unverified.
- **Decision storage:** audit/store.py RecommendationWriter.save() writes an audit JSON and inserts a PENDING_REVIEW row. approve() checks existence and rejects reviewed rows, inserts one decision and marks REVIEWED in the same SQLite transaction. JSON is rewritten after commit. If JSON I/O fails, SQLite can already contain the final decision. Decisions are APPROVED, REJECTED or OVERRIDDEN. A written reason is required for overrides and approvals of flagged recommendations. The writer does not gate on run success or an active invoice revision. There is no supported reopen/redecision transition.
- **Constraints and authorization:** SQLite has verifications and decisions. The decision primary key is verification_id, with a declared foreign key, enum CHECK and override-reason CHECK. Triggers require pending on insert and a decision before REVIEWED. connect() does not explicitly enable foreign-key enforcement. The primary key prevents a second decision row even if requests race. The precheck is not a concurrency protocol, and concurrent SQLite failures may surface outside the API's handled errors. API and Streamlit accept nonblank reviewer text without authenticating manager identity. The API also accepts a source selector, including benchmark DBs. Require a server-verified actor and authorization for workstation decisions and downstream operations, and keep benchmarks outside workflow writes.
- **Report evidence:** schemas.py Finding holds flag, optional item number, expected, actual, monetary impact and formula, plus one or more SourceRef document/page pairs. Recommendation holds package ID and findings and is saved as recommendation_json. audit_record() writes findings, submitted_values, calculations, citations, extraction check, mode, trace and review information to JSON. Use stored findings and the committed decision with a pinned source snapshot for deterministic PDF rendering. Keep the final recommendation separate from intermediate calculations. Exclude internal traces and unrelated data from supplier exports. Represent missing values explicitly.
- **Invoice fields:** extraction/extract.py extract_document() uses a printed label for invoice number or falls back to filename stem. The research-mode Verifier.submit_document() uses the document filename as invoice number and a document-level page for submitted rows. Assisted _preload() retains parsed records in memory but its audit submission contains filename, line values and charges, without verified header identity, total or currency. Extraction and research fill vendor with an empty string. Invoice.currency defaults to EUR and is not proof of printed currency. Invoice has no gross-total field. extraction/check.py printed_totals() can read labeled net, VAT and gross candidates from the pinned invoice PDF. Confirm missing or ambiguous header/total values with a human before authorization. API impact_eur sums finding impacts and is not the payable amount.
- **Evidence dependencies:** reuse A02. c19d890 fixes physical pages for extracted rows and charges. 81c51df adds row/charge pages to structured OKF and requires adaptation. Research-mode submit_document() still assigns the first seen page to every submitted row, so OKF rendering alone does not establish end-to-end finding citation accuracy. 378010c concerns completeness and fallback. Area 5 changes the findings supplied to the report (grouping, amounts and sources), without requiring a new report data interface.
- **Storage and jobs:** paths.py resolves the data root via AOD_HOME, checkout or installed home. Benchmark inputs live in data/packages; uploads in data/uploads/<user-supplied-name>. extract_package() and pipeline.verify() use directory name as package ID. API upload() replaces the same-name upload directory and clears both package indexes. Upload and queue are separate requests. Streamlit page_verify() also replaces the upload directory and runs verification synchronously; it does not explicitly clear those indexes. API _enqueue() creates a 10-hex job ID and puts it on an in-memory single-worker queue. _worker() resolves the package, calls prepare() and verify(), and exposes progress through jobs endpoints. RecommendationWriter.save() creates a 12-hex verification ID and saves results/app/aod.sqlite plus results/app/audit/<vid>.json. Multiple verification runs exist, but no immutable invoice revisions or durable queue. Queue state is lost on restart. A queued job resolves its directory when it runs, so same-name replacement risks changing the inputs.
- **Artifacts:** pipeline.prepare() and retrieval_for() use data/index/<A-or-B>/<package-directory-name>. prepare() can reuse build.json when linked contract IDs match, without comparing PDF hashes. Path A loads vector indexes, Path B uses a concept bundle and mounts. Contract artifacts are reused by contract ID in each path. api.py package_file() resolves evidence from the package or a library filename fallback. Current evidence can drift if packages or library files change. Pin provenance to a revision and serve that snapshot for old audits.
- **UI:** web/src/app/verifications/view/page.tsx VerificationDetail uses DecisionForm and web/src/components/evidence.tsx Findings, pdfUrl and SubmittedValues. Add action outcomes and links here. ApprovalsPage already has pending decisions and a decision log. Add a distinct report approval surface linked to case detail. VerificationsPage is run history. VerifyPage has UploadCard, package picker, LiveJob and batch controls. Retain initial upload there. Add corrected-invoice upload, report preview/export/dispatch, status and version history to a minimal case detail with a case list link in components/shell.tsx. No standalone case lifecycle appeared in the inspected paths.

### Proposed integration

| Functionality | Reuse and extension | Persistence | Shared dependency / tasks |
| --- | --- | --- | --- |
| Decision and actions | Keep approve() as sole writer. Add pending action rows for eligible workstation decisions in the same DB transaction as the decision. Run after commit from persisted rows, independent of JSON updates. | action rows keyed by verification ID and action kind, plus append-only events. Record local payment authorization/block/hold as a unique, typed ledger action with amount/currency if verified. | SQLite migration, API and legacy decision path, identity policy. A04, A07–A13 |
| Report and supplier workflow | Render saved findings and source references without another LLM call. Use versioned PDFs and separate exact-version/hash approval, then local export and manual dispatch confirmation. | report_versions with version/hash and approval metadata. Record exports, revisions and dispatch in events. | PDF format, supplier data policy, A02 citation fixes and Area 5 inputs. A14–A20 |
| Case and status | Extend verification and package navigation, with server-validated state events and current revision checks. | cases, invoice_revisions, verification-to-revision association and append-only events. | Identity, transitions, legacy data and API/UI ownership. A06, A21–A26 |
| Correction and re-verification | Reuse _enqueue(), _worker(), verify() and artifact builders. Accept one validated corrected PDF, carry forward immutable source copies or references, and materialize a unique revision directory with exactly one active invoice. Use pinned contract snapshots and revision-safe index scope. Require a fresh verification and decision. | Revision manifest/hashes, attempt state and run links, with durable enqueue intent or recovery. | Package/API/storage and shared retrieval interface. A27–A33 |

Start with an actions service, a report service and a case/revision service alongside the existing store and API. Use additive versioned migrations for existing workstation databases. Keep legacy runs readable, with revision links nullable until explicitly associated. Agree on foreign-key enforcement and repair strategy before enabling it. Track action and status events in an append-only table with explicit actor and target. Use transactionally claimed work and deterministic artifact paths/hashes to recover retries without duplicate ledger entries, versions or dispatch records. Reconcile JSON audit and partially written artifacts from durable DB state. Reject or hold stale decisions for an inactive revision. Confirm upload limits/type/identity, secure artifact access and isolate failed or concurrent revisions before activation. Test cache isolation for both paths without changing benchmark conditions.

### A04 and revalidation

Resolve whether flagged approvals authorize a ledger entry, treatment of missing or failed runs, what OVERRIDDEN means, who may approve/revise/export/confirm dispatch/upload corrections, authenticated reviewer identity, how to verify supplier/recipient/currency/gross total, and policy for duplicates, unsolicited corrections, closure and retries. Confirm the supported Streamlit scope and approvals for shared store, API, UI and package changes. If A02 selects another commit, recheck changes to the decision writers/guards, report schemas and source fidelity, upload/job/artifact identity and UI entry points. Recheck Area 5 finding payloads and A02 citation behavior if integrated. Next task is A04 upon confirmation; branch creation and runtime baseline tests remain A05.

### Commands executed

Read the four project docs with Get-Content and checked the working branch and HEAD with git symbolic-ref --short HEAD and git rev-parse HEAD. Used git ls-tree -r --name-only 7e8e9a9 to locate scoped application and frontend paths. Used git show 7e8e9a9:<path> for audit/store.py, schemas.py, api.py, paths.py, pipeline.py, and selected slices of agent/react.py, extraction/check.py and ui/app.py. Used targeted git grep -n for approve() callers and decision SQL, authentication and foreign-key setup, evidence and ID fields, README launch status, and named web pages/components. No fetch, branch operation, application changes or test execution.

## 2026-12-03 — A04 policies and preliminary A06 design

**A04 IN_PROGRESS. A06 IN_PROGRESS.** A01 remains VERIFIED, A02 remains IN_PROGRESS and A03 remains VERIFIED for pinned main 7e8e9a91be6faf44eeb8f07bc2708a75d01def6c. A05 is OPEN and awaits authorization.

- Individual policies approved: flagged approval needs justification and confirmed payment amount. OVERRIDDEN holds payment and routes to internal review. Manager and procurement roles require backend authorization. Next.js is primary and Streamlit must share the same gate or have workflow mutations disabled. Missing or unreliable fields require human confirmation where payment authorization or the relevant export depends on them.
- Documented the proposed role matrix and business defaults separately from individual decisions. Proposed local users and sessions only if no compatible identity solution is available. The A03 typed reviewer field is insufficient for authorization.
- Recorded the preliminary A06 model in agent_on_duty_business_workflow.md section 9. It extends verifications and decisions and proposes cases, immutable invoice revisions, durable actions, a local payment ledger, exact report versions and one event history. Optional identity tables depend on the authentication decision. Each proposal includes keys and integrity guards.
- Preserve approve() as sole writer. Persist eligible action intent with the decision transaction. Reconcile failed JSON audit projections from SQLite and retry actions with stable keys. Ledger uniqueness protects against repeat authorization across retries and runs; at most one active authorization is allowed per case. Explicit replacement or retirement policy remains pending.
- Use isolated revision snapshots, precise contract provenance, existing queue and verify functions, durable retry intent and unique retrieval namespaces for both paths. Preserve old evidence. Validate and compare the current revision before publishing a competing correction.
- Team decisions remaining: exact base and preservation strategy, account/case access model, shared permission matrix, authorization and override lifecycle, eligible runs, correction and closure policy, report dispatch rules, required payment and supplier evidence, and ownership of shared UI, store, API and retrieval interfaces.
- Commands executed: read the four docs with Get-Content and updated these two documents using PowerShell file reads/writes. Reused the December 1 and A01–A03 evidence. No repository investigation, Git changes, application changes or tests.
- Next: secure A02 and shared A04 decisions, then review A06 against the agreed base. Start A05 only with separate authorization.

## 2026-12-06 — Team feedback and A02, A04 and A06 verification

- **E07 (team decisions):** Sara supplied the December 6 team feedback in the attached brief. Its scope and rules are reflected in the current plan and workflow. The deadlines remain December 15 for implementation, tests and handover and December 22 for the demonstration.
- **A02 VERIFIED.** The team approved `feature/sara/post-approval-actions` from `7e8e9a91be6faf44eeb8f07bc2708a75d01def6c`. Read-only `git --no-optional-locks status --short --branch`, `git rev-parse HEAD origin/main` and `git log -3 --format=%h refs/heads/fix/incomplete-verification` confirmed the local branch remains three ahead, HEAD is `81c51df64cd10e04f84a58f0d36ba4d166831afd`, local origin/main matches the approved base, and the preserved branch contains `378010c`, `c19d890` and `81c51df`. The targeted `git ls-tree` check found no tracked path under docs/post-approval/ on the pinned base. Reuse A02 overlap evidence and review after Navya’s OCR merge. Publish through `feature/sara/extraction-page-refs` with separate Sara authorization. Keep these commits out of the post-approval branch. Coordinate any future rebase after both Area 5 and Navya are merged. Benchmark on that main and demo on that main plus the merged post-approval PR. This session did not refresh remote refs.
- **A04 VERIFIED for policy.** Workflow sections 2 and 4 record decision effects, simulated backend-validated roles, human confirmation, exact report approval, export and dispatch. Sections 3 and 5 record manual retry and fail-closed transitions. The retained December 3 permission defaults allow both roles to export and confirm dispatch. Manager-only retry and report revision requests are conservative design defaults. Unsupported transitions remain disabled. A03’s evidence for missing fields, the decision entry points and the benchmark selector informs those guards.
- **A06 VERIFIED for design.** Workflow sections 1, 3 and 5 map A03’s decision writer, API, UI and SQLite to one verification-linked status, append-only events, durable immediate actions, local ledger and versioned reports. The design specifies transaction boundaries, legacy handling, failure recovery, duplicate and concurrency guards, and benchmark isolation. These are acceptance criteria for future implementation. The prior authenticated, background recovery and revision architecture proposals above are historical.
- **Documentation:** Revised the plan, progress and business workflow in their existing directory. The proposed separate docs-only commit under `docs/post-approval/` contains those three files only. The instructions file stays local and untracked. No documentation move took place.
- **Evidence limits:** Reused the December 1 audit plus A01–A06 history without repeating repository investigation. No application or test changes, runtime tests or Git mutations took place. E02 remains historical evidence on the preservation branch. Benchmark compatibility is pending integrated testing.

### A05 proposed operations — pending Sara’s authorization

1. Check `git --no-optional-locks status --short --branch`, `git rev-parse --verify "7e8e9a91be6faf44eeb8f07bc2708a75d01def6c^{commit}"`, `git show-ref --verify refs/heads/fix/incomplete-verification`, and `git show-ref --verify refs/heads/feature/sara/post-approval-actions` (expect the last ref to be absent). Check `git ls-tree -r --name-only 7e8e9a91be6faf44eeb8f07bc2708a75d01def6c -- docs/discrepancy_resolution docs/post-approval` for collisions. Record local Markdown file hashes and stop on unexpected changes or collisions.
2. Run `git switch -c feature/sara/post-approval-actions 7e8e9a91be6faf44eeb8f07bc2708a75d01def6c`.
3. Verify with `git --no-optional-locks status --short --branch`, `git rev-parse HEAD` and `git show-ref --verify refs/heads/fix/incomplete-verification`. Compare the four local Markdown hashes.
4. Run the existing baseline suite using `python -B -m pytest -p no:cacheprovider -rA` and record commit, environment and actual results. Documentation publication, extraction branch publication and a future rebase require separate authorization.

## 2026-12-06 — A05 local feature branch and baseline

- **Preflight:** Read all four project documents and reused the prior audit. `git rev-parse --show-toplevel` resolved to `<original-checkout>`. `git branch --show-current`, `git rev-parse HEAD` and `git show-ref --hash --verify refs/heads/fix/incomplete-verification` confirmed the starting branch and its HEAD at `81c51df64cd10e04f84a58f0d36ba4d166831afd`. `git --no-optional-locks status --porcelain=v1 -uall` showed only the four untracked project Markdown files with no staged or tracked changes. Verified the pinned commit with `git rev-parse --verify "<SHA>^{commit}"`, checked all three preserved commits with `git merge-base --is-ancestor`, checked known local and remote-tracking refs with `git for-each-ref`, and used `git ls-tree` to check both documentation destinations. No branch name conflict or path collision was found. Remote refs were checked locally without fetching.
- **Backup:** Used `Copy-Item` and `Get-FileHash -Algorithm SHA256` for the four project docs. Backup folder: `%TEMP%\APMG-A05-docs-b39301cef0e24447aa2f6a0d130afab4`. The following hashes matched on the originals and backups before the switch and on all four worktree files immediately after it, before this progress update.

| File | SHA-256 |
| --- | --- |
| agent_on_duty_plan.md | `58CA8CC3EB4091328A59CE5410C9FA3D674B732D7F7DBBBE04B59BBB0E98A091` |
| agent_on_duty_progress.md | `14098FF627E83937789D08C0551B3BCBC7BDF56FA902D12FC2B6B42B9EC3782C` |
| agent_on_duty_business_workflow.md | `37D075DBEC52BD47BD75EEC97EB5E4AB061F4E66162F4A4EC2FDDD462AED0C87` |
| agent_on_duty_instructions.md | `E86E1BC04BE1B35C0A46ED03410A775B08E947B464B4236DC964DF135AC42ED1` |

- **Authorized switch:** Ran `git switch -c feature/sara/post-approval-actions 7e8e9a91be6faf44eeb8f07bc2708a75d01def6c`. Exit 0. Git printed two errors about the existing `.git/packed-refs.lock` also observed in A01. Left the lock in place. Verified branch and exact HEAD, the unchanged preservation ref, ancestry of `378010c`, `c19d890` and `81c51df`, and identical worktree status and Markdown hashes after switching.
- **Test command and environment:** Ran `python -B -m pytest -p no:cacheprovider -rA` on `feature/sara/post-approval-actions` at `7e8e9a91be6faf44eeb8f07bc2708a75d01def6c`. The first invocation with system Python 3.13.0 on Windows 11 exited 1 in 0.06 s because pytest was absent. It never reached collection. Used the existing project `.venv` by putting `.venv/Scripts` first on this process’s PATH and setting VIRTUAL_ENV for the second invocation. Python 3.12.10 (64-bit), Windows 11; agent-on-duty 0.1.0, pytest 9.2.0, pydantic 2.14.2, PyMuPDF 1.28.2, fastapi 0.162.0, httpx 0.28.1, streamlit 1.66.1, ollama 0.6.3, numpy 2.5.4, PyYAML 6.0.3, faiss-cpu 1.15.1, uvicorn 0.54.0 and python-multipart 0.0.32. Read the declared dependencies and checked versions using `importlib.metadata`. No dependencies were installed.

- **Baseline result:** Exit 0. Collected 48, passed 48, failed 0, skipped 0, errors 0. Pytest reported 94.50 s (103.51 s for the full command) and no warnings. The suite imported `agent_on_duty` from this checkout. `tests/test_agent.py` and `tests/test_robustness.py` use a scripted agent. Retrieval and Ollama error tests use mocks. No live Ollama run was performed. `tests/conftest.py` generated synthetic packages in a temporary directory. Integrated benchmark and demo testing remains pending.
- **Status:** A05 and M1 VERIFIED. Rechecked branch, preservation ref, worktree status and all four backup hashes after the tests. This progress update is the only intentional documentation change after the backup. No branch was published. Next task is A07, compatible durable action persistence, pending Sara’s confirmation. A07 was not started.

## 2026-12-06 — A07 compatible durable action persistence

- **Starting point.** Branch `feature/sara/post-approval-actions`, commit `7e8e9a91be6faf44eeb8f07bc2708a75d01def6c`. Read all four project documents and reused A03 and A06. Git status listed the four expected local Markdown files and no staged or tracked changes. The preservation branch `fix/incomplete-verification` pointed to `81c51df64cd10e04f84a58f0d36ba4d166831afd`.
- **Store changes.** `src/agent_on_duty/audit/store.py` adds `ACTION_SCHEMA` and applies it in `connect()`. `create_action()` inserts PENDING intent and returns its stable ID. `list_actions()` reads actions for one verification. `record_action_outcome()` records DONE or FAILED with a fresh timestamp, optional error and output reference, and increments the count of recorded attempts. The three functions use the caller's connection and transaction. `approve()` remains the sole application writer of human decisions.
- **Database integrity.** The `actions` table has a UUID primary key, foreign keys to both the verification and its unique decision, and a generated UNIQUE key of `verification_id:action_type`. A status CHECK allows PENDING, DONE and FAILED. An attempt-count CHECK requires a nonnegative integer. Triggers require a recorded decision with a reviewer and a compatible action type, prevent changes to action identity, and protect the linked decision and verification key even with SQLite foreign-key enforcement off.
- **Decision rules.** APPROVED permits `AUTHORIZE_PAYMENT`. REJECTED permits `BLOCK_PAYMENT` and `DRAFT_DISCREPANCY_REPORT`. OVERRIDDEN permits `HOLD_PAYMENT`. These names describe the intent saved in SQLite. The workflow runner and the effects of those intents belong to later tasks.
- **Migration.** On opening the configured workstation `results/app/aod.sqlite`, the store creates the new table, index and triggers together in an additive transaction. Repeated initialization preserves existing entries. Historical decisions create zero implicit action rows. Foreign-key enforcement uses SQLite's existing connection setting. A synthetic legacy orphan decision remained readable and could not acquire an action. Other results databases continue using the legacy schema. The benchmark manifest also excludes a benchmark directory named `app` from migration.
- **Tests.** `tests/test_action_persistence.py` adds 12 cases for fresh and legacy databases, repeated initialization, compatible decisions, invalid data, raw SQLite constraints, reopening, saved outcomes, rollback and benchmark isolation. Each uses synthetic records and temporary databases. The four existing `tests/test_hitl.py` tests passed as part of the targeted run.

| Test run | Exact command | Collected | Passed | Failed | Skipped | Pytest duration |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Targeted | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA tests/test_action_persistence.py tests/test_hitl.py` | 16 | 16 | 0 | 0 | 68.97 s |
| Full regression | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA` | 60 | 60 | 0 | 0 | 84.08 s |

- **Environment.** Windows 11 build 26300, project `.venv`, Python 3.12.10, pytest 9.2.0 and SQLite 3.49.1. Both commands exited 0 with zero errors. No live Ollama run was performed. The benchmark isolation test used synthetic database routing. Integrated benchmark execution remains part of later validation.
- **A08 integration.** Extend the existing `approve()` transaction to call `create_action(con, verification_id, action_type)` for eligible workstation decisions after recording the decision, before SQLite commits. This lets the decision and pending intent commit or roll back together. After commit, the runner can read the stored actions with `list_actions()` and persist results with `record_action_outcome()`. The runner owns execution and transaction coordination. A11 owns controlled retries and interrupted work. The existing JSON audit projection follows the SQLite commit. Handling projection failure during the integrated workflow remains follow-up work.
- **Status.** A07 VERIFIED. A08–A13 remain OPEN, and A08 awaits Sara’s confirmation.

## 2026-12-06 — A08 deterministic action runner

- **Starting point.** Branch `feature/sara/post-approval-actions`, HEAD `7e8e9a91be6faf44eeb8f07bc2708a75d01def6c`. Read the four project documents and confirmed the expected uncommitted A07 changes and local Markdown files. Reused the A03, A06 and A07 evidence.
- **Implementation.** `audit/store.py` adds optional `workflow_role` to `approve()`, the sole human decision writer. Explicit workstation manager sign-off requires a finished verification and a recommendation. It saves the decision, role in `workflow_signoffs`, and the A07 pending actions together under one write transaction. `audit/actions.py` adds `decide_and_run()` and `run_pending_actions()`. The former uses `approve()` and then runs supported actions from SQLite. The latter requires a committed workflow sign-off. Approve enqueues authorization, reject enqueues a payment block and a report draft, and override enqueues a hold for internal review.
- **Evidence and limits.** The targeted tests cover all decision mappings, a forced rollback after partial intent creation, missing or invalid sign-offs and benchmark isolation. The service runs the block or hold handler locally. A rejected record's draft stays PENDING, with zero completed attempts, for M3. The current API and Streamlit use their existing approval path. A12 owns their explicit role and confirmation integration. M4 owns workflow status transitions.
- **Status.** A08 VERIFIED. The exact commands and results are in the shared test record below.

## 2026-12-06 — A09 local payment ledger

- **Implementation.** `audit/store.py` adds `payment_ledger`, keyed by A07 action ID. It links the verification and stores package, decision, local outcome, reviewer, simulated role, reason and timestamp. `audit/actions.py` adds `PaymentConfirmation`, `_authorization_values()` and `_write_ledger()`. Authorizations require an explicit manager's supplier identifier, invoice number, exact decimal payable amount, currency and evidence reference tied to the same verification. The ledger records the confirmer and time separately from the sign-off and leaves original evidence in the verification trace. Amounts are stored as decimal text. Missing confirmation fails the authorization action. Rejections and overrides record a block or hold without asserting an amount.
- **Eligibility and duplicates.** A flagged approval requires written justification and the same confirmed payment inputs as a clean approval before a local authorization is recorded. Failed verifications are rejected at sign-off and checked again at execution. A unique index and a check in the same SQLite write transaction protect the normalized supplier and invoice pair. An existing match fails closed, including changed amount or currency. Tests cover exact round trips, recorded confirmation provenance, missing or invalid payment inputs, block and hold outcomes, repeated execution and conflicting verifications.
- **Limits and integration.** Matching is local and can miss supplier aliases or differently identified invoices. Normalization can also group identifiers that differ only by punctuation. Workstation and source identity integration remains incomplete, so the demo service relies on explicit human confirmation. The evidence field records a reference supplied by the confirmer. A12 owns API and UI entry of the confirmation. The ledger records local authorization only.
- **Status.** A09 VERIFIED. The exact commands and results are below.

## 2026-12-06 — A10 persisted action and audit outcomes

- **Implementation.** `audit/store.py` adds append-only `workflow_events`, keyed by action ID and attempt. `audit/actions.py` adds `_run_ledger_action()` to write the ledger entry, A07 outcome and event in one transaction. Each event records verification and action, type, outcome, actor, role, time and error or ledger reference. A savepoint rolls back a failed ledger write before the runner records FAILED and its event. When event persistence itself fails, SQLite rolls back the ledger and action outcome, and the error reaches the caller. The earlier decision remains durable in both cases.
- **Evidence and recovery.** Tests cover success and validation or storage failures, preservation of verification and decision history, append-only enforcement, atomic rollback after an event error, and a surfaced JSON parse error after the decision commits. The revised business workflow describes restoring the trace if needed and projecting the committed decision from SQLite back to JSON. Complete M4 event types and lifecycle transitions remain later work.
- **Status.** A10 VERIFIED. A11–A13 remain OPEN. A11 should build a manager-controlled retry on stored FAILED and interrupted PENDING actions, reuse action and ledger identities, preserve each attempt event, and exercise concurrent requests.

### A08–A10 test record

Windows 11 build 26300, existing project `.venv`, Python 3.12.10, pytest 9.2.0 and SQLite 3.49.1. The tests in `tests/test_post_decision_actions.py` use synthetic records and temporary SQLite databases. Live Ollama and integrated benchmark runs remain unverified.

| Run | Exact command | Passed | Failed | Skipped | Pytest duration |
| --- | --- | ---: | ---: | ---: | ---: |
| Initial targeted | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/test_post_decision_actions.py tests/test_action_persistence.py tests/test_hitl.py` | 38 | 0 | 0 | 70.16 s |
| Final targeted after adding the service entry point | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/test_post_decision_actions.py tests/test_action_persistence.py tests/test_hitl.py` | 38 | 0 | 0 | 67.55 s |
| Full regression | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA` | 82 | 0 | 0 | 90.06 s |

## 2026-12-06 — A11 controlled retries and failure recovery

- **Starting state.** `feature/sara/post-approval-actions` at `7e8e9a91be6faf44eeb8f07bc2708a75d01def6c`. The worktree contained the expected modified store, untracked action service and two test modules from A07–A10, and the four local project documents. No unrelated changes appeared.
- **Service.** `audit/actions.py` adds `retry_action()` for a single verification and action ID. It validates the named simulated manager, workstation, recorded sign-off, successful verification, decision/action combination and current status. It reuses the ledger handler for FAILED or PENDING actions. DONE returns the existing result. An unsupported report handler produces an explicit error and leaves its action pending. The event records the requesting reviewer while the ledger retains the original decision reviewer.
- **Payment evidence.** `audit/store.py` adds the workstation-only `payment_confirmations` table, `save_payment_confirmation()`, and a payment confirmation argument to `approve()`. `decide_and_run()` binds supplied evidence to the decision transaction. The original `actions.PaymentConfirmation` import remains available. The split first-run interface in `run_pending_actions()` supports its existing confirmation argument. Ledger writes reuse the stored values and confirmation time. If an open action has no confirmation, the manager must establish the facts from source evidence, call `confirm_missing_payment()`, then retry. An existing confirmation cannot be replaced through these services. Historical actions receive no inferred payment data.
- **Transactions and recovery.** Each retry takes SQLite's write lock with `BEGIN IMMEDIATE` before reading the decision or action. The existing unique ledger keys cover both action ID and normalized supplier/invoice identity for authorizations. Ledger writes, action outcome, attempt increment and event share one transaction. A ledger constraint failure rolls back to the savepoint and records FAILED. `record_action_outcome()` also guards completed actions against stale failure writes. Busy and storage errors reach the caller. A lock timeout creates no attempt, and an event write failure rolls back the transaction. SQLite recovery can proceed even when the JSON projection requires separate repair.
- **Tests.** `tests/test_post_decision_actions.py` adds 12 synthetic cases and updates the confirmation-time assertion to allow confirmation before execution. Two threads open separate connections and synchronize before seeking the write lock. Tests verify one authorization for the same action and one for competing verification IDs. Other checks cover lost responses, interrupted pending actions, attempts and actors after failure, changed payment input, missing evidence, unsupported reports, invalid roles and reviewers, benchmark isolation, lock contention, and JSON projection failure.
- **Environment.** Windows 11, existing project `.venv`, Python 3.12.10, pytest 9.2.0, SQLite 3.49.1. Tests used temporary databases and synthetic evidence. Both commands exited 0.

| Run | Exact command | Passed | Failed | Skipped | Warnings | Pytest duration |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Targeted | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/test_post_decision_actions.py tests/test_action_persistence.py tests/test_hitl.py` | 50 | 0 | 0 | 0 | 72.13 s |
| Full regression | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA` | 94 | 0 | 0 | 0 | 86.58 s |

- **Status and handoff.** A11 VERIFIED. A12 and A13 remain OPEN. A12 should route manual requests to `retry_action()` with the selected role, reviewer and target IDs. Collect and validate explicit first confirmations separately. Surface the stored result, attempt count, errors and pending report state. Enforce the same guards or disable consequential controls in legacy Streamlit. The role and reviewer remain self-declared. Conflict detection covers reliably matched workstation identities. Live Ollama and integrated benchmark runs remain unverified.


## 2026-12-06 — A12 workstation API integration

A12 VERIFIED on `feature/sara/post-approval-actions` at `7e8e9a91be6faf44eeb8f07bc2708a75d01def6c`. The starting worktree contained the expected uncommitted A07–A11 implementation and local workflow documentation.

- `api.py` routes `POST /api/verifications/{vid}/decision` to `decide_and_run()`. `GET .../{vid}/actions` returns the stored decision, action states, attempts, safe error messages, eligibility and applicable ledger outcomes. `POST .../{vid}/payment-confirmation` records only the first verified payment details. `POST .../{vid}/actions/{action_id}/retry` reuses the linked action. `approve()` remains the sole decision writer.
- The API requires a named simulated manager for the three financial writes. It checks workstation scope and delegates decision, confirmation and action eligibility to the workflow service. Amounts travel as decimal strings and require explicit evidence confirmation. Procurement keeps document upload, verification, evidence inspection and permitted viewing. The roles and reviewer names are self-declared.
- `audit/actions.py` identifies business errors safe to display. The API hides internal storage details and local audit paths. After a response or audit projection problem, the action endpoint can recover the authoritative decision from SQLite. Streamlit keeps review and evidence viewing, with financial decisions redirected to the web workstation.
- `tests/test_workflow_api.py` adds 15 synthetic API cases for permission checks, decision outcomes, exact amounts, recovery, confirmation replacement, retry, benchmark exclusion and the removed Streamlit write path.

| Backend command from the repository root | Result |
| --- | --- |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/test_workflow_api.py tests/test_post_decision_actions.py tests/test_action_persistence.py tests/test_hitl.py` | 65 passed in 78.16 s on the final API snapshot. An earlier targeted run passed 65 in 75.47 s. |
| `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA` | 109 passed in 132.29 s on the final snapshot. An earlier run passed 109 in 94.27 s. |

Backend checks used Windows, Python 3.12.10 and pytest 9.2.0. Passing runs had no failures or skips and each reported the Starlette TestClient deprecation warning about httpx. The checks used temporary synthetic databases.

## 2026-12-06 — A13 action outcomes in the web interface

- `shell.tsx` adds the simulated role selector. `decision.tsx` shows manager controls for decisions, confirmation and eligible retries, and reads actual results and attempts from SQLite through the API. Payment detail inputs begin empty. Verification detail shows the committed decision when the audit projection is unavailable. The approvals list links to stored outcomes.
- The authorized temporary frontend copy matched the repository source and lockfile. `npm.cmd ci --offline --no-audit --no-fund` installed 397 locked packages from cache. npm reported an ESLint version deprecation and an uncovered resolver postinstall script. The project directory initially lacked the executables. In the temporary copy `npm.cmd run lint`, `.\node_modules\.bin\tsc.cmd --noEmit --incremental false` and `$env:AOD_EXPORT='1'` followed by `npm.cmd run build` exited 0 using Node 26.13.1 and Next.js 16.3.0. The package defines no frontend test script.
- Headless Chrome 158.0.8127.89, driven by `node smoke.mjs` in the temporary fixture against the exported app and a local Uvicorn server, passed seven scenarios. Observed procurement viewing and access to upload controls with manager controls hidden, flagged approval with an exact stored amount, rejection with a pending draft, override, first confirmation and successful retry after failure, duplicate authorization failure with the committed decision still shown, and outcome links from Approvals. The first fixture launch exceeded the readiness wait, and an early browser attempt selected the role before hydration. The successful run waited for the document to load before interacting.
- Report drafts stay PENDING until M3 supplies the report handler. M3 should connect report generation to the stored draft action and add procurement's report preparation and supplier communication operations under the agreed permissions. Live Ollama and integrated benchmark runs remain unverified.

A13 VERIFIED. M2 VERIFIED with A07–A13 complete. M3 awaits Sara’s confirmation.

## 2026-12-06 — M2 local Git checkpoint

The A07–A13 implementation is recorded in `065166cd34242ebe1463795c5ca1f6b998184c9f` on `feature/sara/post-approval-actions`. A01–A13, M1 and M2 are VERIFIED. The recorded final checks were 109 backend tests, frontend lint, TypeScript, static build and seven Chrome scenarios. The checkpoint removed two trailing blank lines without changing executable code. Prior test evidence applies.

The three shared project documents moved to `docs/post-approval/` with their historical entries. The permanent instructions remain local in `docs/discrepancy_resolution/`.

Roles and reviewer names remain self-declared. Report draft actions await the M3 handler. Live Ollama and integrated benchmark runs remain unverified. A14 is the next task after confirmation. Define the report data and template using stored findings, cited sources, expected and actual values and known impact. Label missing information and exclude internal-only content.

## 2026-12-06 — M2 publication checkpoint

Sara confirmed successful publication of the implementation commit `065166cd34242ebe1463795c5ca1f6b998184c9f` and documentation commit `6c8063b994ab0fafc4102ad98996357eafe4202c`, upstream tracking and the absence of a PR. This is user-confirmed publication evidence. The December 7 local preflight independently confirmed the feature branch `feature/sara/post-approval-actions`, HEAD and the local remote-tracking ref both at `6c8063b994ab0fafc4102ad98996357eafe4202c`, 0 ahead and 0 behind, and implementation checkpoint ancestry. The only starting worktree change was the expected untracked `docs/discrepancy_resolution/agent_on_duty_instructions.md`. The registered worktree was the expected checkout. The preservation ref `fix/incomplete-verification` pointed to `81c51df64cd10e04f84a58f0d36ba4d166831afd` and the existing zero-byte `.git/packed-refs.lock` was present.

Preflight used `git branch --show-current`, `git rev-parse HEAD '@{upstream}' fix/incomplete-verification`, `git rev-parse --show-toplevel`, `git rev-parse --abbrev-ref --symbolic-full-name '@{upstream}'`, `git rev-list --left-right --count 'HEAD...@{upstream}'`, `git --no-optional-locks status --porcelain=v1 -b -uall`, `git worktree list --porcelain` and `git merge-base --is-ancestor 065166cd34242ebe1463795c5ca1f6b998184c9f HEAD`. The remote was checked through its local tracking ref.

## 2026-12-07 — A14 report data and template

**A14 VERIFIED.**

- `audit/reports.py` projects the saved SQLite recommendation through `prepare_findings()`. The draft carries every finding in order with its item identifier, expected and actual values, individual impact and all saved document/page pairs. Decimal text retains precision, including zero and trailing places. Missing values read “Not recorded.” Supplier, invoice, PO and currency are labelled unverified because the stored rejection evidence supplies no independently verified values for them. The template makes each impact specific to its finding.
- The projection excludes formulas, internal notes, reviewer and rationale, local paths and traces. It draws on the saved recommendation alone for finding content. Malformed findings, unsafe source and item labels and unsupported glyphs stop the draft with a display-safe error. No live source lookup, extraction, retrieval or model inference is part of this flow.
- `tests/test_discrepancy_reports.py` verifies exact decimal projection, missing and zero values, multiple citations, exclusion of internal data, and explicit handling of malformed and unsafe content. The business workflow's A14 section documents the field mapping.

## 2026-12-07 — A15 deterministic local PDF draft

**A15 VERIFIED.**

- `audit/reports.py` wraps and paginates text with the embedded PyMuPDF font. Every page includes the report reference, version, page number and distribution warning. The PDF omits volatile timestamps and a generated document ID. The five-page synthetic draft is `%TEMP%/pytest-of-<user>/pytest-63/test_a15_automatic_pdf_fidelit0/app/reports/DR-ada885df87ac95a089fa4f35c1e046d4-v1.pdf` with SHA-256 `5a157b2ac7a663ea1c7643b8a42bff8a9f7a17aaa18238dded490a8bf3cca617`. Its sample quantity finding preserves item Łódź 001, expected 0.0000, actual 99.123456789012345678901234567890, impact 0.00 and both stored citations. The test re-rendered identical bytes and read the complete text across pages. A separate `.\.venv\Scripts\python.exe -B -` probe reopened the synthetic SQLite database read-only and independently reproduced the saved PDF bytes and hash.
- `audit/store.py` adds workstation-only immutable `report_versions` metadata and protects recommendation fields linked to a draft intent. `audit/actions.py` executes a pending draft after committing the payment block attempt. A report failure preserves the rejection and block. The report version, action outcome and event commit together. Historical decisions acquire zero implicit actions or reports.
- The generator stages a complete file and atomically publishes it to a stable `reports/DR-<stable ID>-v1.pdf` path. A named manager can retry a failed or interrupted action. When SQLite rolls back after publication, the retry reuses the already published file only after the new render's expected SHA-256 matches it. Concurrent attempts converge on one version and artifact. A completed action verifies the recorded file and hash. Conflicts and corruption surface for local review. A database or event failure remains visible to the caller.
- `api.py` exposes the recorded draft state, safe errors and guarded retry through the existing endpoints. `web/src/components/decision.tsx` drops the obsolete pending-service text. Prior tests in `tests/test_post_decision_actions.py` and `tests/test_workflow_api.py` now expect DONE following successful rejection execution. The tests still verify that the decision records PENDING intents before the runner and that an unauthorized or mislinked request cannot execute them.
- Acceptance tests exercise malformed evidence, render and publication failures, interrupted publication, database and event rollback, conflicting and damaged files, lost responses, simultaneous retries, migration and the existing API guards. Workstation isolation and unchanged benchmark routing were exercised with synthetic fixtures.

### A14–A15 test record

Used the existing Windows 11 build 26300 project environment with Python 3.12.10, pytest 9.2.0, Pydantic 2.14.2, PyMuPDF 1.28.2 and SQLite 3.49.1. Tests used temporary synthetic databases and artifacts. The initial targeted run had 79 passes and two fixture failures in 113.33 s. It expected a phrase to stay on one line across wrapping and omitted creation of the migration fixture's destination directory. Both were corrected. The initial and final targeted runs each reported the Starlette TestClient deprecation warning about httpx.

| Backend run from the repository root | Exact command | Result |
| --- | --- | --- |
| Final targeted | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA -s tests/test_discrepancy_reports.py tests/test_action_persistence.py tests/test_post_decision_actions.py tests/test_workflow_api.py tests/test_hitl.py` | 84 passed in 83.47 s. Exit 0. |
| Full regression | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA` | 128 passed in 130.62 s. Exit 0. One Starlette TestClient deprecation warning. |
| Final report-only check | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA tests/test_discrepancy_reports.py` | 18 passed in 72.81 s. Exit 0. After the full suite, the report handler added explicit handling for PyMuPDF's lower-level rendering errors. The test exercised that exception and successful retry. |

Frontend checks ran in a temporary copy of the current source with the existing dependencies from the earlier fixture and a matching lockfile. On Node 26.13.1 and Next.js 16.3.0, `npm.cmd run lint`, `.\node_modules\.bin\tsc.cmd --noEmit --incremental false` and `npm.cmd run build -- --webpack` each exited 0. The build used `AOD_EXPORT=1` and `NEXT_TELEMETRY_DISABLED=1`.

The embedded font covers the scripts tested, including accented Latin and Japanese. Glyphs outside its coverage cause an explicit draft failure. Byte reproducibility was verified in the pinned environment. If the existing decision JSON projection fails after SQLite commits, a named manager can recover the pending actions separately. Live Ollama and integrated benchmark runs remain unverified.

The Windows sandbox helper failed during process setup. Approved local commands provided workspace inspection and verification. `git diff --check` exited 0 with Git's line-ending conversion notices. The plan and task IDs retain their existing structure. A16 is open pending Sara’s confirmation.

## 2026-12-07 — A16 exact-version report approval

**A16 VERIFIED.**
- **Starting point.** `feature/sara/post-approval-actions` at `6c8063b994ab0fafc4102ad98996357eafe4202c`, with the expected uncommitted A14–A15 work. The upstream tracking ref matched HEAD. Reused the verified report implementation and checked the approval policy and affected persistence, report and API code.
- **Persistence.** `audit/store.py` adds the workstation-only `report_approvals` table and current-version view. The approval records the report ID, version, SHA-256, named manager, role and timestamp. The foreign key to the immutable report version retains the original invoice rejection and its sign-off provenance. Triggers enforce exact current metadata, append one `REPORT_APPROVED` workflow event in the same transaction, and protect the approval record from update, deletion and replacement. The event has its own slot on the completed draft action, independent of the action's attempt count.
- **Service and API.** `audit/reports.py` serializes approval with a SQLite write transaction and checks the canonical PDF contents against the current version and submitted hash. `api.py` adds `GET /api/verifications/{vid}/report` and `POST /api/verifications/{vid}/report/approval` using the workstation and role guards. The first valid sign-off is returned on repeated and concurrent requests for the same valid version. A later version has a separate approval key and the original evidence is retained. The API returns report metadata and approval details without a file path.
- **Acceptance evidence.** The 16 new cases in `tests/test_report_approval.py` exercise authorization, persistence, invalid and stale inputs, missing and corrupted files, historical evidence, simultaneous requests, rollback on rejected or skipped event writes, database constraints with foreign keys disabled, and additive migration. Existing payment, report and API suites verify compatibility. Tests use synthetic temporary databases and files.
- **Limits.** The workstation role and reviewer remain self-declared. Approval is valid only for the recorded bytes. Review and approval recheck the file because SQLite does not control external filesystem changes. The business workflow records the scope and API contract. A16 changes no frontend files and adds no dependencies. Live Ollama and integrated benchmark runs remain unverified.

### A16 test record

Used the existing Windows 11 build 26300 project environment with Python 3.12.10, pytest 9.2.0, Pydantic 2.14.2, PyMuPDF 1.28.2 and SQLite 3.49.1.

| Backend run from the repository root | Exact command | Result |
| --- | --- | --- |
| Targeted | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA tests/test_report_approval.py tests/test_discrepancy_reports.py tests/test_action_persistence.py tests/test_post_decision_actions.py tests/test_workflow_api.py tests/test_hitl.py` | 100 passed in 107.09 s, exit 0. One existing Starlette TestClient deprecation warning. |
| Full regression | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA` | 144 passed in 141.01 s, exit 0. One existing Starlette TestClient deprecation warning. |

## 2026-12-07 — A17 guarded preview and approval

**A17 BLOCKED on revision policy.** Preview and manager approval passed their tests. The business workflow allows a manager to request changes and both roles to prepare edits. It leaves the editable fields, required evidence and authority to publish a prepared change as the next official version undefined. The revision write path is disabled. A documented policy for those three points is needed to finish A17.

- **Starting point.** `feature/sara/post-approval-actions` at `6c8063b994ab0fafc4102ad98996357eafe4202c`, with the expected unstaged A14–A16 changes. Reused the A16 results and inspected report and decision surfaces only.
- **Backend.** `api.py` and `audit/reports.py` add the workstation-scoped, read-only report preview route. It validates the exact current ID, version and SHA-256, derives the canonical path on the server, and hashes the same bytes it serves as an inline, uncached PDF. The approval service reuses the same exact-version guard and retains the A16 authorization and persistence.
- **Interface.** `components/report-review.tsx` integrates in `components/decision.tsx` and reuses the A16 metadata and approval APIs. `lib/api.ts` shares fetch error handling for metadata and PDF responses. Procurement can preview. A named manager can approve the loaded version. Version, approval state, approver, timestamp and safe errors are visible. A failed approval clears the preview and reloads current details. Local Blob URLs are released when the preview closes or the panel unmounts.
- **History evidence.** The backend and browser tests seed a newer immutable version in their temporary fixtures. They verify that an old preview cannot approve, that the newer version requires its own preview and approval, and that previous PDF and approval history stay intact. These fixtures exercise version behavior independently of the pending revision workflow.
- **Scope.** The read-only route uses the existing workstation guard and the shared persistence and authorization behavior stayed the same. Targeted backend tests cover these paths. The full backend regression was unnecessary for this batch. The browser uses its built-in PDF viewer. Identities remain self-declared per the existing workstation model. The report preview and test harness use local files and loopback HTTP only.

### A17 test record

Tests ran on Windows 11 build 26300 with the project's Python 3.12.10 and pytest 9.2.0. Frontend checks used Node 26.13.1 and Next.js 16.3.0. The source copy in `%TEMP%/aod-a17-check-41e924f19a8541e38bd0138d18b99c6b/web` reused existing dependencies through a junction to the matching lockfile fixture.

| Check | Command | Result |
| --- | --- | --- |
| Targeted backend | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA tests/test_report_preview.py tests/test_report_approval.py tests/test_discrepancy_reports.py tests/test_workflow_api.py tests/test_post_decision_actions.py tests/test_action_persistence.py` | 101 passed in 93.46 s, exit 0. One existing Starlette TestClient deprecation warning. |
| Frontend lint | `npm.cmd run lint` | Exit 0. |
| TypeScript | `.\node_modules\.bin\tsc.cmd --noEmit --incremental false` | Exit 0. |
| Static build | `npm.cmd run build -- --webpack` with `AOD_EXPORT=1` and `NEXT_TELEMETRY_DISABLED=1` | Exit 0. |
| Focused browser smoke | `.\.venv\Scripts\python.exe -B "$smoke/fixture.py" "$repo" "$web"` and `node "$smoke/smoke.mjs" "$smoke"` | Exit 0. Six scenarios passed on Chrome 158.0.8127.89. |

The browser fixture and script live under `%TEMP%/aod-a17-check-41e924f19a8541e38bd0138d18b99c6b/smoke`. Chrome ran headless over DevTools against the exported app and a loopback Uvicorn fixture. The scenarios covered procurement preview with verified Blob bytes and a forbidden approval, named-manager approval with one event on duplicate click, stale preview and fresh-version approval, corrupt PDF, lost approval response recovery, and a visible generation failure with the payment block preserved.

A supplemental screenshot run timed out during fixture startup before Chrome ran. A fresh loopback fixture in the sibling smoke-visual directory then passed the same six scenarios. The screenshot confirmed that Chrome displayed the draft page in the inline preview.

**Next:** Resolve the A17 revision fields, evidence rules and publication authority, then implement and verify the revision workflow. A18 remains open.

## 2026-12-07 — A17 revision workflow and acceptance

**A17 VERIFIED.**
- **Approved policy.** Sara approved editing supplier name, invoice number, PO number, currency, supplier-facing explanatory notes and requested corrective actions. Findings, item identifiers, expected and actual values, impacts, source references and invoice decisions stay immutable. Managers request revisions with a reason. Either named role can prepare edits. Only named managers publish, and approval is a separate operation. Confirmed supplier dispatch closes revisions.
- **Implementation.** `audit/revisions.py` and `audit/store.py` add version-bound requests and immutable proposals, with editor name, role, time, changed fields and supporting references. The manager's request reason stays linked to the published version. Requests and publication add events to the existing append-only history. The service reuses the A15 renderer and staged file writer. It serializes requests, proposal changes and publication with SQLite's write lock. The exact current report and latest proposal protect against stale publication, and a repeated publish returns the already-published version.
- **Evidence and failure behavior.** Factual assertions require document/page references from the original stored findings. These pinned references are available for validation even when the working package changes. Editors verify the asserted fact against the original evidence. The system holds no immutable PDF snapshot for independent content validation. If the stored evidence has no suitable citation, the field stays unverified. A report failure retains prior PDFs, approvals, findings, rejection and payment block. If the next file was placed before SQLite rolled back, edits are pinned until the same proposal is retried and the expected hash matches.
- **Interface and future guard.** `api.py`, `audit/reports.py`, `report-review.tsx` and `report-revision.tsx` expose the request, prepare and publish steps in the existing report panel. The latest version requires separate preview and approval. A pending request blocks approval and supplier communication for its parent. `require_communication_eligible()` checks the current version and artifact inside the caller's transaction. The reserved `SUPPLIER_DISPATCH_CONFIRMED` audit event blocks all revision mutations. A19 owns recording dispatch.
- **Tests.** The 12 new tests in `tests/test_report_revisions.py` cover editable and protected fields, citation requirements, a changed package file, role restrictions, stale proposals, concurrent publication, historical approvals, fresh approval, version inheritance, filesystem and database failure, conflicting files and the dispatch guard. Existing A14–A17 tests ran with these cases.
- **Starting state.** The branch was `feature/sara/post-approval-actions` at `6c8063b994ab0fafc4102ad98996357eafe4202c`, with A14–A17 workspace changes and the expected local instructions. Used synthetic temporary databases and files. Live Ollama and integrated benchmark runs remain unverified.

### A17 revision test record

The backend ran on Windows 11 build 26300 with the project's Python 3.12.10 and pytest 9.2.0. Frontend checks used Node 26.13.1 and Next.js 16.3.0. The frontend copy under `%TEMP%/aod-a17-revision-08a93d0318d14750a16adc875578ed88/web` reused existing dependencies from the matching lockfile fixture.

| Check | Exact command | Result |
| --- | --- | --- |
| Targeted backend | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA tests/test_report_revisions.py tests/test_report_preview.py tests/test_report_approval.py tests/test_discrepancy_reports.py tests/test_workflow_api.py tests/test_post_decision_actions.py tests/test_action_persistence.py` | 113 passed in 116.66 s, exit 0. One existing Starlette TestClient deprecation warning. |
| Full backend regression | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA` | 161 passed in 145.54 s, exit 0. One existing Starlette TestClient deprecation warning. |
| Frontend lint | `npm.cmd run lint` | Exit 0. |
| TypeScript | `.\node_modules\.bin\tsc.cmd --noEmit --incremental false` | Exit 0. |
| Static build | `npm.cmd run build -- --webpack` with `AOD_EXPORT=1` and `NEXT_TELEMETRY_DISABLED=1` | Exit 0. |
| Browser revision smoke | `.\.venv\Scripts\python.exe -B "$smoke/fixture.py" "$repo" "$web"` and `node "$smoke/smoke.mjs" "$smoke"` | Exit 0. Five scenarios passed in Chrome 158.0.8127.89. |

The loopback Uvicorn fixture and Chrome DevTools script live under `%TEMP%/aod-a17-revision-08a93d0318d14750a16adc875578ed88/smoke`. The browser exercised the communication block on a pending request, procurement preparation with a pinned citation, rejection of a superseded proposal, separate fresh-version approval, recovery from a failed publish and the confirmed-dispatch guard. The dispatch event was seeded only in the synthetic fixture.

Roles and names remain self-declared. A request remains open until its new version is published. `git diff --check` exited 0 with the existing line-ending notices. The plan task IDs retain their established structure. A18 is open and awaits Sara’s confirmation.

## 2026-12-07 — A18 local supplier email draft

**A18 VERIFIED.**
- **Starting point.** `feature/sara/post-approval-actions` at `6c8063b994ab0fafc4102ad98996357eafe4202c`, with A14–A17 work unstaged. The local upstream and preservation branch were checked in place. Reused the A17 report, revision and exact-version approval evidence.
- **Acceptance evidence.** `audit/communication.py` requires a named manager or procurement reviewer to explicitly confirm one validated supplier email address for the exact approved report. It checks workstation scope, the recorded payment block, latest version, approval, PDF bytes and hash, and the absence of pending revision and dispatch. The standard email module produces an unsent local `.eml` with that exact PDF attachment. The report panel separates recipient confirmation, export, and guarded download. Export leaves the invoice decision, payment block and workflow status intact.
- **Audit and recovery.** `audit/store.py` records the report tuple, recipient, actor, role, time and artifact SHA-256 in immutable communication history. The SQLite event migration preserves existing rows, keys, indexes and triggers, while retaining the manager guard for older event types. The exporter stages the file without overwriting an existing path and can adopt a matching file after a database rollback. Stale, conflicting or corrupted evidence fails closed.
- **Policy boundary.** Each version retains its first confirmed recipient and canonical export. Replacement and resending have no approved business rules. The draft has a plain ASCII recipient and an unsent marker. A human supplies the sending account and sends through their mail application.

## 2026-12-07 — A19 manual external dispatch confirmation

**A19 VERIFIED.**
- **Acceptance evidence.** Either named role can attest to actual external dispatch through a separate control. `api.py` and `audit/communication.py` recheck the current approved PDF, confirmed recipient, exact recorded export and its local bytes before recording the report and export hashes, reviewer, role, timestamp and optional reference. Receipt of an export response leaves dispatch unrecorded.
- **Atomicity and guards.** SQLite commits the dispatch record and append-only event together. Concurrent or repeated confirmations converge on the first exact record. Failed audit writes roll back dispatch. The existing A17 revision guard recognizes the recorded event. The report panel closes revision and communication controls after dispatch, including recovery after a lost response. The record attests to human sending. It establishes no delivery status.
- **Scope.** The batch changes `audit/communication.py`, `audit/reports.py`, `audit/store.py`, `api.py`, `report-communication.tsx` and `report-review.tsx`. Uses local storage and loopback testing. M4 owns controlled workflow transitions. A20 owns the complete report lifecycle evaluation.

### A18–A19 test record

Used Windows 11 build 26300, the project Python 3.12.10 environment and pytest 9.2.0. All cases used synthetic records and temporary files. `tests/test_report_communication.py` adds 18 cases for recipient validity and confirmation, exact email attachment, eligibility and role checks, missing or corrupted files, stale versions, concurrent operations, transaction rollback, migration compatibility and post-dispatch revision prevention. The shared audit-table migration warranted a full backend regression during this batch.

| Check | Exact command | Result |
| --- | --- | --- |
| Targeted backend | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA tests/test_report_communication.py tests/test_report_revisions.py tests/test_report_preview.py tests/test_report_approval.py tests/test_discrepancy_reports.py tests/test_workflow_api.py tests/test_post_decision_actions.py tests/test_action_persistence.py` | 131 passed in 116.52 s, exit 0. One existing Starlette TestClient deprecation warning. |
| Full backend regression | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA` | 179 passed in 147.69 s, exit 0. One existing Starlette TestClient deprecation warning. |
| Frontend lint | `npm.cmd run lint` | Exit 0. |
| TypeScript | `.\node_modules\.bin\tsc.cmd --noEmit --incremental false` | Exit 0. |
| Static build | `npm.cmd run build -- --webpack` with `AOD_EXPORT=1` and `NEXT_TELEMETRY_DISABLED=1` | Exit 0. |
| Focused browser smoke | `.\.venv\Scripts\python.exe -B "$smoke/fixture.py" "$repo" "$web"` and `node "$smoke/smoke.mjs" "$smoke"` | Exit 0. Five scenarios passed in Chrome 158.0.8127.89. |

Frontend checks ran with Node 26.13.1 and Next.js 16.3.0 in `%TEMP%/aod-a18-a19-70e507b7229e4d8e9c2a15ce5c837541/web`, using existing dependencies and matching lockfiles. The sibling `smoke` directory holds the loopback Uvicorn fixture and Chrome DevTools script. The browser verified explicit procurement recipient confirmation, a downloadable draft with the exact export hash and no dispatch event, recovery after a lost dispatch response, revision closure after dispatch, and refusal of corrupt and ineligible requests.

Workstation identities remain self-declared. Live Ollama and integrated benchmark runs remain unverified. The plan task IDs retain their established structure. The complete report lifecycle evaluation in A20 awaits Sara’s confirmation.

## 2026-12-07 — A20 and M3 acceptance

**A20 VERIFIED. M3 VERIFIED.** The connected test in `tests/test_report_lifecycle.py` starts with a pending synthetic verification and uses the workstation API through rejection, independent payment block, automatic PDF generation, preview, approval, revision, fresh approval, confirmed recipient, local email export and separate dispatch attestation. It compares the actual attachment to the exact approved PDF, reopens SQLite to verify both report versions and approvals, checks the audit sequence, and verifies that dispatch closes revisions.

| Acceptance area | Supporting coverage |
| --- | --- |
| Rejection, payment block and automatic PDF | `test_api_block_and_hold`, `test_a15_automatic_pdf_fidelity_and_determinism`, and `test_bad_finding_stops_draft_without_affecting_block` |
| Finding fidelity, citations and missing fields | `test_a14_exact_finding_projection`, PDF determinism and the connected lifecycle test |
| Preview, revision history and exact-version approval | `test_newer_version_invalidates_an_older_preview_and_keeps_approval_history` and `test_revision_api_preserves_findings_and_history` |
| Confirmed recipient, exact attachment and separate dispatch | `test_email_attachment_and_dispatch_are_separate_api_operations` and the connected lifecycle test |
| Unauthorized, stale, duplicate and concurrent operations | Role and ownership checks in the approval and communication suites, proposal compare-and-swap, and concurrent publication, export and confirmation tests |
| Recovery, corrupted artifacts and persistence | PDF and publication rollback tests, corrupted PDF and email tests, dispatch audit rollback, and the connected read-only SQLite reopen |
| Benchmark write isolation | `test_benchmark_database_stays_outside_action_storage`, `test_migration_keeps_legacy_decisions_and_ignores_benchmark`, and workstation scope checks in the API suites |

| Check | Command and result |
| --- | --- |
| Full backend regression | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA`. **180 passed in 189.47 s**, exit 0. One existing Starlette TestClient deprecation warning. Windows 11, Python 3.12.10 and pytest 9.2.0. |
| Connected Chrome lifecycle | Started the loopback fixture with `.\.venv\Scripts\python.exe -B "$smoke/fixture.py" "$repo" "$web"` and ran `node "$smoke/smoke.mjs" "$smoke"`. **Four checkpoints passed**, exit 0, on Chrome 158.0.8127.89. The fixture and script are under `%TEMP%/aod-a20-933c736282d34c7b9d43175ddd8a1fa7/smoke`. |
| Frontend build evidence | All 32 frontend source, asset and configuration files matched the A18–A19 static build copy by hash. Reused its passing lint, TypeScript and static build results. |

Chrome verified rejection through version 1 approval, evidenced revision through fresh version 2 approval, download of the local version 2 email draft with its recorded hash before dispatch, and a separate simulated dispatch attestation that persisted after reload and closed revisions. This satisfies the M3 exit criteria of approved report export and recorded manual dispatch.

The evaluation used synthetic records and local PDF and email artifacts. No external email was sent. The record represents a human attestation of sending and establishes no delivery status. Reviewer identities remain self-declared. Factual edits use pinned citation coordinates and rely on the editor to check original evidence. The first confirmed recipient stays fixed per report version. Recipient replacement and resending remain unresolved outside A20. Live Ollama and integrated benchmark runs remain unverified. A21 is open pending Sara’s confirmation.

## 2026-12-07 — M4 batch 1, A21–A23

**Starting point.** Branch `feature/sara/post-approval-actions`, HEAD `e264d85b96f75d0fc24ec65a8df6bdc1370ae354`. Read the three post-approval documents and the local working instructions. Reused the M1–M3 evidence and inspected the affected SQLite and service entry points.

- **A21.** The workstation schema adds a nullable status to existing verification rows. An eligible undecided verification starts at `PENDING_MANAGER_REVIEW`. The migration uses durable evidence for existing signed workstation decisions and leaves historical decisions without a workstation sign-off unset. It preserves the original rows, audit files and event keys and creates no historical actions or transition events. Benchmark databases keep their existing schema.
- **A22.** Decision, ledger, draft, report approval, revision and dispatch operations now enforce the Section 5 transitions inside their existing write transactions. If the block succeeds after the draft, its transaction advances the workflow. Publishing a requested revision returns the new version to approval after both original rejection actions have succeeded. Failures leave the committed decision in place and the action failed or available for retry. Export and exact dispatch replays produce no transition.
- **A23.** Transition events use the existing append-only `workflow_events` table. They store both statuses, actor, role, UTC timestamp, reason and operation reference. SQLite checks the current state and durable operation before updating status from the event. The existing per-action event slot is independent of the action attempt count. Older events retain their original data with the new metadata unset.

**Limitations.** The previous report approval path could record approval while the payment block was still outstanding. Migration preserves such approvals. If the block is still outstanding at upgrade, workflow status remains at draft pending. For a report with no open revision, a later block completion moves it to report review. The manager can publish and approve a revision to enable dispatch. The project specifies no retroactive sign-off transition. Tests use synthetic SQLite data and local artifacts. Live Ollama, integrated benchmarks and external delivery were outside this verification.

**Environment and commands.** Windows 11 build 26300, existing project Python 3.12.10, SQLite 3.49.1 and pytest 9.2.0. Used `Get-Content`, `rg`, `git branch --show-current`, `git rev-parse HEAD`, `git --no-optional-locks status --short --branch`, `git --no-optional-locks diff --check` and `Get-FileHash -Algorithm SHA256` for preflight, scoped inspection and worktree checks. The default shell stopped during sandbox setup. The approved shell fallback ran workspace commands and the existing virtual environment.

| Check | Command | Result |
| --- | --- | --- |
| Initial lifecycle | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -xq tests/test_report_lifecycle.py` | 1 failed in 81.06 s. The fixture expected a report lifecycle to leave every verification column identical. It now checks evidence separately from status. |
| Initial affected suites | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q tests/test_action_persistence.py tests/test_post_decision_actions.py tests/test_workflow_api.py tests/test_discrepancy_reports.py tests/test_report_approval.py tests/test_report_preview.py tests/test_report_revisions.py tests/test_report_communication.py tests/test_report_lifecycle.py tests/test_hitl.py` | 132 passed, 4 failed in 114.39 s. Updated fixtures to use controlled revision publication and check the intended status change. |
| First affected run with A21–A23 cases | Final affected-suite command below | 145 passed, 1 failed in 118.79 s. Concurrent migration hit a SQLite lock during schema setup. Initialization now acquires the write lock before reading or changing the legacy schema. |
| Final affected suites | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q tests/test_workflow_status.py tests/test_action_persistence.py tests/test_post_decision_actions.py tests/test_workflow_api.py tests/test_discrepancy_reports.py tests/test_report_approval.py tests/test_report_preview.py tests/test_report_revisions.py tests/test_report_communication.py tests/test_report_lifecycle.py tests/test_hitl.py` | 146 passed in 161.08 s. Exit 0. |
| Full backend regression | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q` | 190 passed in 179.49 s. Exit 0. |

Both final runs reported the existing Starlette TestClient deprecation warning about httpx. The targeted checks covered migration, all documented status edges, role and state guards, failed and interrupted actions, retries, concurrent decisions and dispatch replay, atomic event and status rollbacks, and benchmark isolation including a benchmark tagged `app`. The branch, HEAD, personal instructions and existing `.git/packed-refs.lock` were preserved. A21, A22 and A23 are VERIFIED. M4 remains OPEN with A24–A26 outside this batch.

## 2026-12-07 — M4 batch 2, A24–A25

Started from branch `feature/sara/post-approval-actions` at `e264d85b96f75d0fc24ec65a8df6bdc1370ae354` with the verified A21–A23 worktree changes. Reused the A21–A23 migration, transition rules and test evidence. Added read-only workstation routes at `GET /api/workflows`, `GET /api/workflows/{vid}` and `GET /api/workflows/{vid}/history`. The list accepts a persisted status or `unset`. The detail includes action outcomes and current report, export and dispatch metadata. History returns stored events in append order and uses the same safe error messages as the action view. Existing artifact and mutation routes retain their guards.

The verification list shows workstation status, a status filter and failed actions. The existing detail panel shows role-aware next actions and expandable history. It refreshes stored status and history after decisions, report operations and uncertain responses. The interface preserves the distinction between local authorization and payment and between export and confirmed dispatch.

- Focused backend command `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q tests/test_workflow_api.py tests/test_report_lifecycle.py tests/test_report_preview.py tests/test_report_communication.py` passed 42 tests in 86.40 s. It reported the existing Starlette TestClient warning.
- Frontend commands `npm.cmd run lint` and `.\node_modules\.bin\tsc.cmd --noEmit --incremental false` exited 0 in a temporary source copy with matching lockfile dependencies. Turbopack rejected the dependency junction. With `AOD_EXPORT=1`, `npm.cmd run build -- --webpack` exited 0 and generated the static site.
- The first Chrome attempt passed the status filter and failed on a reused fixture with misencoded button text. Correcting the fixture yielded six passing checkpoints against the static build. A final run also simulates a lost decision response after the decision commits. No shared persistence changes were made. Full regression remains assigned to A26.

- The final frontend run repeated lint, TypeScript and the static webpack build successfully. The temporary Chrome runner was invoked with `node "$fixture/browser-final/run.mjs" "$fixture/browser-final" "$repo" "$fixture/web"` using Node 26.13.1. All six checkpoints passed. They covered failure visibility and the unset filter, manager rejection and approval, procurement revision preparation, local export and guarded download, persisted status and history after a lost dispatch response, and recorded dispatch after page reload. The same run verified recovery after a lost decision response. Browser actions used synthetic data and a local workstation server.
- `git --no-optional-locks diff --check` passed. A24 and A25 are VERIFIED. M4 remains OPEN for A26.

## 2026-12-07 — A26 and M4 exit verification

Ran against `feature/sara/post-approval-actions` at `e264d85b96f75d0fc24ec65a8df6bdc1370ae354` with the A21–A25 worktree changes. Read the updated project documents and reused the prior M3 lifecycle and A21–A25 evidence. This batch extends existing integration tests in three files.

| Criterion | Reused evidence and A26 additions |
| --- | --- |
| Persistent status and history | `test_authorization_and_override_status_follow_durable_operations` checks durable authorization and override edges. `test_api_block_and_hold` now reads the saved override and its events over HTTP. The existing `test_workstation_rejection_to_manual_dispatch` now checks all seven rejected-workflow edges through the history API and checks the final dispatch metadata. Its independent SQLite reopen still verifies the original and revised report versions, hashes, approvals and dispatch. |
| Failed actions, retries and recovery | `test_status_update_failure_rolls_back_authorization_and_leaves_retryable_action` and the M2 and M3 failure and concurrent retry tests cover rollback and replay. The existing missing-confirmation and projection-failure API tests now check status and history before and after a successful retry, including event deduplication. |
| Invalid roles, transitions and stale requests | Existing action, approval, revision and communication tests cover roles and stale version/hash requests. `test_database_rejects_arbitrary_status_forged_transition_and_replacement` covers an arbitrary status update and a forged transition. The connected lifecycle also checks stale preview and approval attempts against the superseded report. |
| Export | The connected lifecycle checks that export leaves the workflow awaiting dispatch and that the export event carries no new status. The exported email contains the exact approved PDF. |
| Legacy records and outstanding block | The migration fixture now exposes a historical decision with unset status over HTTP and exercises a pre-M4 current report approved while its payment block was still pending. Both before and after block recovery, the old sign-off leaves communication ineligible. A published revision with fresh approval restores eligibility. The test checks that migration preserves prior events without creating historical transitions. |
| Correction, reopening and authorization replacement | The connected lifecycle confirms that the terminal workflow exposes no correction, reopening or authorization replacement routes. It rejects a second decision and post-dispatch revision and checks that the saved record and history stay intact. The authorization test also rejects replacement payment details after resolution and checks the original amount and history. |
| Benchmark write isolation | Reused the workstation scope checks and the schema-isolation test for a benchmark tagged `app`. The benchmark API guard test now compares the database bytes before and after rejected workflow requests. |

Environment uses the existing Windows project Python environment and local synthetic fixture. Verified that the frontend source hashes match the final A25 static build and reused its lint, TypeScript and build evidence. The connected Chrome runner uses a fresh temporary copy of the A25 fixture and checks the filter and failure display, rejection, approval, revision, export, and dispatch, including recovery after lost decision and dispatch responses. This verifies a synthetic attestation. Delivery and the team's integrated benchmark are outside this run.

| Check | Command | Result |
| --- | --- | --- |
| Full backend regression | `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q` | 192 passed in 178.29 s. Exit 0. One existing Starlette TestClient deprecation warning about httpx. |
| Connected Chrome lifecycle | `node "$smoke/run.mjs" "$smoke" "$repo" "$fixture/web"` | Six checkpoints passed. Exit 0. |

A26 and M4 are VERIFIED. The full backend regression and connected browser check verified persisted status and append-only history across the in-scope workflow. No application or frontend source changes were required for A26.

## 2026-12-07 — M4 publication checkpoint

Published `02f8e15da804b5f44d3826b36ca36ba38dd26301` on `feature/sara/post-approval-actions`. The commit contains 26 files. The normal push succeeded, and the remote branch was verified at that exact commit. `communication.py` had no staged or unstaged content differences. The personal instructions remain untracked and the existing `packed-refs.lock` was preserved.

M4 remains VERIFIED based on 192 passing backend tests, six passing connected Chrome checkpoints, and the applicable A25 lint, TypeScript and static build checks. A34 is the next unfinished task, pending confirmation.

## 2026-12-07 — A34 reproducible evaluation design

A34 is VERIFIED on the design baseline `02f8e15da804b5f44d3826b36ca36ba38dd26301` on `feature/sara/post-approval-actions`. Sara approved EV01–EV12. The [evaluation design](agent_on_duty_evaluation.md) records the existing fixture inputs, human actions, pass criteria, evidence and commands for all twelve scenarios. It reuses the A26 acceptance map and historical M1–M4 evidence, including the 192 passing backend tests. The design includes a supplemental read for the clean approval status and records the browser/demo, source-evidence, synthetic dispatch, concurrency and integrated benchmark limits.

Checked the scenario selectors and inputs against the existing test sources. A35 results remain **NOT RUN under A35**. Corrected invoice scenarios and workflow KPI measurement remain **DEFERRED**. A35 is OPEN. No tests or benchmark commands were executed during A34.

## 2026-12-07 — A35 final individual workflow evaluation

A35 is VERIFIED on `feature/sara/post-approval-actions` at `02f8e15da804b5f44d3826b36ca36ba38dd26301` with an uncommitted four-line assertion in the existing `test_api_confirmed_flagged_and_clean`. The test reads the clean approval workflow through the detail API and checks the persisted `RESOLVED` status. All EV01–EV12 passed. One final full backend run using `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -rA --basetemp <fresh-run-root>/pytest` passed 192 tests in 162.06 s, exit 0, with the existing Starlette TestClient deprecation warning. The same run covered all 25 A34 selectors, including 38 concrete cases. No scenario tests were run twice.

Recovered the original A25 runner and build used for A26. Matched 32 source, asset, configuration and dependency files and verified the dependency lock against installed metadata. The connected synthetic Chrome demo passed six checkpoints, exit 0. Read-only inspection verified the approved v2 attachment in the downloaded unsent .eml and one persisted attestation with seven history transitions. Commands, environment, hashes, scenario verdicts and artifact locations are recorded in the [evaluation document](agent_on_duty_evaluation.md).

Historical M1–M4 evidence remains separate from A35. Integrated RAG/OKF evaluation is NOT RUN. Corrected invoice processing and workflow KPI measurement are DEFERRED. A37 remains OPEN.

## 2026-12-07 — A37 architecture and limitations

A37 is VERIFIED. The [Section 5 architecture](agent_on_duty_architecture.md) documents the existing verification pipeline and the individual post-verification services, the human decision and report lifecycle, API and frontend integration, persistence and recovery, benchmark isolation and integration dependencies. It includes Mermaid architecture and workflow diagrams, source references, local setup and launch commands and the A35 evidence. The plan status header and [business workflow](agent_on_duty_business_workflow.md) now reflect the implemented and evaluated scope.

Checked launch commands against existing repository configuration and setup documentation, checked the architecture's relative links and Mermaid blocks, and checked the documentation diff. The A35 test assertion and evaluation document match their pre-A37 hashes. No tests, app launches or benchmarks ran during A37. Integrated evaluation remains NOT RUN. Corrected invoice processing and workflow KPI measurement remain DEFERRED. A38 is OPEN.

## 2026-12-07 — A38 demo and handover preparation

A38 remains IN_PROGRESS. The [handover](agent_on_duty_handover.md) contains exact Windows setup, synthetic fixture reset, the two guided scenarios, A35 evidence, integration checks, diff review and a draft PR description. Added `scripts/post_approval_demo/serve.py` and `check.mjs`, reusing the A35 fixtures and browser flow in a fresh loopback workspace.

The offline lockfile install and fresh Next.js static webpack build passed. The durable demo passed six Chrome checkpoints, exit 0. Read-only SQLite and MIME checks confirmed the two ledger outcomes, both approved report versions, exact v2 attachment and one attestation. The first reset hash check hit a Windows file lock. After the fixture server stopped, the existing-directory launch was refused and SQLite bytes stayed equal. The historical 192-test regression was reused.

Reviewed the candidate against `7e8e9a91be6faf44eeb8f07bc2708a75d01def6c` and the published M4 checkpoint `02f8e15da804b5f44d3826b36ca36ba38dd26301`. The A35 assertion, evaluation evidence and A37 architecture hashes were preserved. The pre-existing `communication.py` status entry has no content diff. Generated outputs and the untracked personal instructions are outside the candidate. No files were staged. Final checkpoint selection, integration validation and PR approval remain pending.

## 2026-12-07 — A38 publication and integration readiness

**A38 IN_PROGRESS.** Read-only `git ls-remote` confirmed `origin/feature/sara/post-approval-actions` at published individual candidate `f6b5eb001d2d8843bd88899b126d3d8e5892573a`. Remote `main` is exactly the original pinned baseline `7e8e9a91be6faf44eeb8f07bc2708a75d01def6c`. There are zero changed files on main since that pin and no current main drift against the candidate. Neither required contribution is in main. GitHub API pull, files and compare GETs confirmed both PR heads are ahead of the same baseline.

| PR | Remote status | Head and prospective overlap |
| --- | --- | --- |
| [#8 Area 5](https://github.com/mohiyudheengulam-lgtm/APMG/pull/8) | Open, non-draft, unmerged. No landed merge commit. | `5bb2165530996a54b6084c86ba09977d92f59844`, three commits ahead. Changes `retrieval/path_a.py`, `tools/calc.py` and adds `test_batch_embedding.py`, `test_calc_edge_cases.py`, `test_calc_round2.py`, `test_chunking.py`. No direct file overlap with the candidate or preserved series. Calculator changes can alter saved findings and source references, and Path A changes affect retrieval behavior and performance. |
| [#9 OCR](https://github.com/mohiyudheengulam-lgtm/APMG/pull/9) | Open, non-draft, unmerged. No landed merge commit. | `dca09c60304d3c20d74e53abcebd3cd0a8bceef6`, one commit ahead. The sole direct file overlap with the candidate is `src/agent_on_duty/audit/store.py`. PR #9 adds `ocr_metrics` and `retrieved_evidence` to `audit_record()`. Retain those audit fields alongside workstation persistence and migration. |

PR #9's other paths are `README.md`, `SETUP.md`, `docs/TEAM_MANUAL.md`, `docs/benchmark-validation.md`, `scripts/evaluate.py`, `scripts/run_benchmark.py`, `scripts/run_ocr_sensitivity.py`, `src/agent_on_duty/agent/react.py`, `extraction/extract.py`, `pipeline.py`, `retrieval/path_a.py`, `retrieval/path_b.py` (the last four under `src/agent_on_duty/`), and `tests/test_agent.py`, `test_benchmark_validation.py`, `test_ocr_failure_handling.py`, `test_okf_bundle_generation.py`, `test_path_b.py` and `test_path_b_retrieval.py` (all under `tests/`). Both pending PRs touch Path A `build_docs()`. Review their combined retrieval changes in the team integration. The PR API also returned synthetic test-merge SHAs. Neither is evidence of a landed merge.

**Preserved extraction and citation work.** Local `fix/incomplete-verification` still points to `81c51df64cd10e04f84a58f0d36ba4d166831afd`. Remote `fix/incomplete-verification` is `85f1c4a6e69f8f5c2f98e6232d65153cb2eeb5fd`. The three preserved commits remain on the local branch and outside the published post-approval candidate. Main has no new changes affecting them since A02. Prospective OCR review points are:

- `378010cd328d53b33be8b50bbaf7dde4a9d7a1ac` — `pipeline.py` and `retrieval/path_b.py` overlap. Review the completeness gate and text fallback together with OCR metrics, warnings and Path B conversion changes.
- `c19d8909e0e4d3ef2f17c99fcda95ea29f9169ca` — OCR changes page extraction and metadata in `extraction/extract.py`. Retain physical row and surcharge citations and check the resulting Area 5 findings.
- `81c51df64cd10e04f84a58f0d36ba4d166831afd` — OCR alters `_record_concept()` and `tests/test_path_b.py`. Combine structured row/page citations with OCR metadata and text, and retain both sets of Path B checks.

**Recommended next step.** Wait for the team-reviewed Area 5 and OCR contributions to land, then confirm their landed commits on main and agree the frozen integration baseline. With separate authorization, integrate the published candidate on a separate integration branch, preserve both audit behaviors, and validate the full backend, frontend and connected demo plus benchmark write isolation on that exact snapshot. Review the three preserved commits separately against merged OCR before any publication of that series. A35 and A38 synthetic evidence remains valid for the individual candidate. Integrated validation and PR readiness approval remain pending. Only this progress log was edited. No tests or Git mutations were performed.

## 2026-12-07 — A38 merged baseline assessment

**A38 IN_PROGRESS.** Ran `git -c maintenance.auto=false -c gc.auto=0 -c fetch.prune=false -c fetch.pruneTags=false fetch --no-auto-maintenance --no-prune --no-prune-tags origin`. The existing zero-byte `packed-refs.lock` retained its SHA-256 and modification time. GitHub PR metadata, first-parent history and merge ancestry confirm both required contributions on fetched and remote `main` at `92341f2c31bbc9ee8fb9c36cd3e95a9781b6ccb1`. The local branch and published `origin/feature/sara/post-approval-actions` remain at `f6b5eb001d2d8843bd88899b126d3d8e5892573a`.

| PR | Landed merge on main | Merged head |
| --- | --- | --- |
| [#8 Area 5](https://github.com/mohiyudheengulam-lgtm/APMG/pull/8) | `92341f2c31bbc9ee8fb9c36cd3e95a9781b6ccb1` | `5bb2165530996a54b6084c86ba09977d92f59844` |
| [#9 OCR](https://github.com/mohiyudheengulam-lgtm/APMG/pull/9) | `c9d9ae9a92b5e610b04d0000264536c7444c3bb3` | `f1e72dda47b57a4047fabee5c95269b6db46ea0c` |

### Stream A — Post-approval integration

- **Store and persistence.** The landed diff from `7e8e9a91be6faf44eeb8f07bc2708a75d01def6c` has 24 paths. `src/agent_on_duty/audit/store.py` is the only direct overlap with the published candidate. Main adds `ocr_metrics` and `retrieved_evidence` to `audit_record()`, backed by defaults in `AgentRun`. This addition is to JSON audit serialization. Main leaves SQLite schema, `connect()`, recommendation insertion and `approve()` unchanged from the pin. The candidate changes those persistence paths and retains the audit serializer. A clean textual integration is plausible. Review the shared file even if Git resolves it automatically. Preserve both OCR fields, additive workstation migrations, the atomic decision/sign-off/action-intent/status write and preservation of the committed decision when later actions or JSON projection fail.
- **Calculator and report input.** Area 5 preserves the `Finding` and `SourceRef` schemas. Grouped quantities, rounded totals, unknown monetary impact and multiple source references can change saved evidence. The report consumes saved findings and supports missing values and multiple citations. Exercise a merged-calculator recommendation through render and preview, including split lines, an unknown impact and source-page fidelity. Payable amount remains independently manager-confirmed. OCR evidence loss is exposed in audit data and verification notes. Current workstation eligibility uses a finished run and a recommendation, plus human decision controls. Confirm the team accepts that policy for OCR warnings before claiming readiness for those inputs.
- **Benchmark isolation.** The landed runner still writes `manifest.json` before using `RecommendationWriter`. The candidate requires the canonical workstation DB path and no manifest before applying workflow migrations or allowing workstation writes, including the edge case of benchmark tag `app`. PR #9's last change since the previous readiness check was in `scripts/run_benchmark.py`. Preserve the merged manifest and OCR audit checks. Validate the isolation guard with disposable stores and distinct roots and tags. Keep real benchmark output separate from workstation data.
- **Integration strategy.** With separate authorization, create an isolated integration branch from the confirmed main SHA and merge the exact published candidate there, keeping the published branch and preservation branch intact. Inspect the combined `audit/store.py` and the landed Path A result from #8/#9. Record the resulting integration SHA for validation and review.
- **Minimum integrated validation.** Run one full backend regression at the combined SHA and reuse its results for EV01–EV12 and the merged calculator, OCR and retrieval checks it covers. Confirm legacy migration and reopening preserve decisions and history, duplicate/retry behavior stays idempotent, and manifest-marked stores keep workflow writes and schema changes out. Inspect a saved audit containing both new OCR fields and a generated report with merged calculator findings, adding a focused fixture check only if absent from the regression. Build the locked frontend and run the durable Chrome demo against the combined backend. Record commands, hashes, environment and actual results. Keep the team's matched Path A/Path B benchmark on its agreed frozen main as a separate validation. The A35 192-test result, EV01–EV12 and A38 demo evidence remain evidence for the individual candidate only.

### Stream B — Preserved extraction and citation commits

Local `fix/incomplete-verification` remains at `81c51df64cd10e04f84a58f0d36ba4d166831afd`. The three commits remain separate from the published workflow candidate.

| Commit | Classification against merged OCR | Assessment |
| --- | --- | --- |
| `378010cd328d53b33be8b50bbaf7dde4a9d7a1ac` | **Still required** for completeness and the missing-record fallback. **Requires adaptation** in pipeline and Path B. | The existing self-check still drives assisted mode via `check.status == "verified"`. It lacks the explicit typed, nonempty invoice/PO/GR gate, and `_record_concept()` still calls `model_dump()` on the record. Retain the OCR aggregation, warnings, cache fingerprints and OCR-aware text conversion when integrating. |
| `c19d8909e0e4d3ef2f17c99fcda95ea29f9169ca` | **Still required.** Review alongside OCR page extraction. | OCR records outcomes per physical page. Parsed line items and surcharges still share the page-1 document reference in `extract_document()`. Preserve the OCR path and carry each parsed item or charge's physical page through to `SourceRef`. The original structured-table fix does not establish row extraction from OCR-only text. |
| `81c51df64cd10e04f84a58f0d36ba4d166831afd` | **Partly implemented equivalently** at document level. Row and surcharge references **still required**. **Requires adaptation** for renderer metadata and tests. | Main already provides document page metadata, file hints and page-labeled OCR text. Keep its page coverage and `ocr_pages`; replacing them with a narrower list would lose context. Add row and surcharge citations to the structured rendering and integrate coverage into the existing `tests/test_path_b.py`. Research-mode submission still uses a shared source reference, so verify final finding citations separately. |

Proposed separate sequence after approval: adapt completeness and missing-record fallback first, carry physical extraction pages second, then adapt Path B presentation and combine tests. Validate incomplete assisted inputs, multi-page lines and charges, OCR evidence and cache behavior, and final finding references on that branch. Keep these changes outside the post-approval integration unless the team explicitly changes scope.

Only the progress log was edited. No integration or tests ran. Pending gates are approval of the integration strategy and baseline, validation of the combined snapshot, and PR readiness approval.

## 2026-12-07 — A38 Stream A integration and validation

Created a separate worktree for `feature/sara/post-approval-integration` after confirming the unchanged remote baseline and candidate. Local merge `a72f842cf2251ac845735364b7958e474ff9694a` has first parent `92341f2c31bbc9ee8fb9c36cd3e95a9781b6ccb1` and second parent `f6b5eb001d2d8843bd88899b126d3d8e5892573a`. Git combined `audit/store.py` without conflicts. Both OCR audit fields are present alongside the existing workflow migrations, atomic decision transactions and guards. Calculation, extraction, retrieval and benchmark runner match merged main. The preserved extraction branch and original checkout were left intact. The pre-existing `packed-refs.lock` still has its original content and timestamp.

One full regression on the merge plus the unstaged focused synthetic test passed **257 tests in 165.09 s**, with one existing Starlette warning. It covered EV01–EV12, the calculator-to-report and OCR audit persistence test, and benchmark API/write and schema isolation. Frontend lint, TypeScript, fresh locked static build and all six durable Chrome checkpoints passed. No application fixes were needed. The [evaluation record](agent_on_duty_evaluation.md#a38-stream-a--integrated-validation-2026-12-07) records commands, environment and evidence separately from the individual candidate results. The [handover](agent_on_duty_handover.md) includes the updated draft PR description.

The focused test and three shared documentation updates remain unstaged in the integration worktree. No external email, live comparative benchmark, push or PR creation occurred. A38 remains IN_PROGRESS pending final PR readiness approval. Operational treatment of finished runs with OCR warnings remains a policy question, and the separate integrated benchmark is still unrun.

## 2026-12-07 — A38 integrated candidate publication and PR submission

A38 remains IN_PROGRESS. Published the exact integrated candidate `8c73132096789ede725bcb2b987dc1a22e244993` on `origin/feature/sara/post-approval-integration` with a normal push and upstream tracking. Remote main matched validated base `92341f2c31bbc9ee8fb9c36cd3e95a9781b6ccb1`. The 36-path PR diff passed the targeted scope, artifact, credential and whitespace checks.

[PR #10](https://github.com/mohiyudheengulam-lgtm/APMG/pull/10) is open and ready for review, targeting main with the exact candidate and base verified. Team review was requested in the PR description. Final approval remains pending. OCR-warning handling was open at publication. Batch 4B later implemented the policy. The live comparative benchmark remains unrun. Reused the individual and integrated validation evidence. This progress entry is local and unstaged.

## 2026-12-07 — A38 review remediation, Batch 1

A38 and M6 are **IN_PROGRESS**. The requested temporary worktree started on branch feature/sara/post-approval-integration at 8c73132096789ede725bcb2b987dc1a22e244993. The only starting change was the unstaged PR publication entry above. Batch 1 is local remediation for Issues 1, 2 and 4.

- **Issue 1.** The baseline synthetic workflow API test reproduced HTTP 503 after the decision committed, with the authorization still pending. The JSON projection ran after SQLite commit inside approve() and failed before the action runner was called. audit/store.py now records a pending projection in the original decision transaction. repair_decision_audit() projects the authoritative decision onto the matching original trace and atomically replaces the JSON. File and parse errors leave a marker in SQLite and allow the existing action runner to continue. api.py exposes the marker in decision/action responses and workflow detail. Invalid or mismatched audit JSON leaves the verification and persisted outcomes accessible.
- **Issue 2.** Executing the baseline _validate_label() against synthetic items 10/20, MSA §4.2 and Part #12: Type A; Revision 2 rejected all three. audit/reports.py now accepts the requested punctuation in display labels. Draft and revision generation continue to use generated artifact coordinates with independent path, glyph, version and hash checks.
- **Issue 4.** Inspection of the baseline submit() showed the catch branch called onDone() after any successful workflow reload. On Approvals this navigated away even if the decision failed. decision.tsx now checks the persisted decision after an uncertain response, shows a distinct recovery notice when the saved fields match, and keeps genuine request errors visible. api.ts preserves HTTP status in ApiError. The Approvals page preserves feedback even if its polling later removes the form. Verification detail displays the durable synchronization warning through the same component.

The focused workflow API, action persistence, discrepancy report and revision tests cover damage and repair, committed outcomes, rollback, idempotency, rendering and recovery safeguards. The Chrome harness has a focused decision mode for navigation, error display, durable warnings and interrupted responses. The business workflow and architecture describe safe repair and display validation.

The final focused backend run passed 117 cases with one existing Starlette TestClient/httpx deprecation warning in 130.17 s, exit 0. The final rerun included UTF-8 evidence restoration. Frontend lint, TypeScript and the static export each exited 0. The final Chrome decision run passed all five checkpoints, exit 0, including both HTTP errors, lost-response recovery with one POST, and the warning after navigation and reload. Windows, tool versions, intermediate failures and the browser fixture record are in the evaluation entry.

~~~powershell
$py = '<original-checkout>/.venv/Scripts/python.exe'
$env:PYTHONPATH = 'src'
& $py -B -m pytest -p no:cacheprovider -q tests/test_workflow_api.py tests/test_post_decision_actions.py tests/test_discrepancy_reports.py tests/test_report_revisions.py tests/test_report_approval.py tests/test_workflow_status.py
Set-Location web
npm.cmd run lint
.\node_modules\.bin\tsc.cmd --noEmit --incremental false
$env:AOD_EXPORT = '1'
npm.cmd run build -- --webpack
Set-Location ..
# Start the server and check it in separate terminals using the same fresh $run.
& $py -B scripts/post_approval_demo/serve.py --run-dir $run --web-out web/out --decision-checks
node scripts/post_approval_demo/check.mjs $run --decision-checks
~~~

Reassess EV01, EV02, EV04, EV06 and EV09–EV12 against these changes in the final acceptance batch. The [Batch 1 evaluation record](agent_on_duty_evaluation.md#a38-review-remediation--batch-1) contains targeted commands and results. The historical individual, integrated and teammate runs remain separate evidence. Next task is Batch 2, pending Sara's confirmation.

## 2026-12-07 — A38 review remediation, Batch 2

A38 and M6 remain **IN_PROGRESS**. Work continued in the temporary integration worktree on feature/sara/post-approval-integration at 8c73132096789ede725bcb2b987dc1a22e244993 with the 15 unstaged Batch 1 files and publication entry preserved. This batch covers Issues 3 and 5.

- **Issue 3.** Previously, the decision gate required a finished run for every financial decision. Saved failed or step-limited runs now permit a named manager to reject or override with a written reason. Approval is blocked at the decision gate and the authorization runner rechecks eligibility. Incomplete runs can record safe block or hold outcomes and recover those actions through the existing manager retry.
- **Issue 5.** Previously, rejection always created a report intent, even for an empty recommendation. The store now creates a report intent only when a finished run has a matching, schema-valid saved recommendation with findings. Otherwise, a rejection records a block intent and enters INTERNAL_REVIEW while preserving REJECTED. The shared PDF renderer rejects empty initial drafts and revisions.
- **Migration and UI.** The workstation upgrade makes undecided incomplete records reviewable and updates the guarded decision transitions without rewriting decisions or events. It ensures the Batch 1 audit warning table exists when opening an older workstation. The API publishes eligibility and planned report behavior. Approvals and verification detail show only applicable choices and require a reason on incomplete runs.

Both policy issues passed the targeted checks. The final backend run passed 161 tests in 131.72 s with one existing Starlette warning, exit 0. Lint, TypeScript, static export, four policy Chrome checkpoints and five Batch 1 Chrome checkpoints each exited 0.

The [Batch 2 evaluation record](agent_on_duty_evaluation.md#a38-review-remediation--batch-2) records exact commands and focused outcomes. Reassess EV03, EV04, EV05, EV09, EV10 and EV12 in final acceptance. The finished-run OCR warning policy was still open in Batch 2 and was later addressed in Batch 4B. Next task is Batch 3, pending Sara's confirmation.

## 2026-12-07 — A38 review remediation, Batch 3

A38 and M6 remain **IN_PROGRESS**. Work continued on feature/sara/post-approval-integration at 8c73132096789ede725bcb2b987dc1a22e244993 with the 21 unstaged changes and publication entry from earlier batches preserved. Batch 3 covers Issue 6 only.

- The previous store inferred authorization from the resolved database path and a neighboring manifest. The common store now persists identity in SQLite, validates both identity and location before workflow access and guards writes through the actual opened database connection.
- New stores declare purpose during initialization. Legacy classification requires positive evidence and refuses ambiguous or conflicting files before writing. The benchmark path checks reserve app regardless of case, reject aliases and collisions and prevent a populated benchmark without its original manifest from being resumed under a new tag.
- Verification, report, history and OCR records are preserved. Benchmarks retain the existing verification and evaluation behavior for valid stores. Benchmark readers are read-only and the benchmark writer creates no workflow schema.
- The API, Streamlit workstation, runner, evaluator and OCR sensitivity tool share the revised store contract. Coordinate those interfaces with the workstation, benchmark and OCR owners before merging. See the [architecture coordination note](agent_on_duty_architecture.md#55-evidence-integration-and-limitations) and the [Batch 3 evaluation](agent_on_duty_evaluation.md#a38-review-remediation--batch-3).

The final targeted backend run passed 194 cases in 132.55 s with one existing Starlette warning, exit 0. The focused Chrome run passed four checkpoints, exit 0. Legacy stores with insufficient provenance remain blocked until trusted evidence is recovered. Final status was 29 modified files and one new test file, all unstaged.

Next task is Batch 4, pending Sara's confirmation.

## 2026-12-07 — A38 review remediation, Batch 4

A38 and M6 remain **IN_PROGRESS**. Validated the worktree on feature/sara/post-approval-integration at 8c73132096789ede725bcb2b987dc1a22e244993 with the 29 modified files and the new identity test from the earlier batches. The full regression passed **294 tests in 164.02 s**, exit 0, with one pre-existing Starlette warning. EV01–EV12 matched 25 selectors and 44 distinct passed cases. Calculator/OCR persistence, legacy migration and benchmark isolation passed with disposable data.

Fresh offline lockfile installation, lint, TypeScript and static export each exited 0. The original Chrome lifecycle passed six checkpoints, and the decision and policy suites passed five and four checkpoints, respectively. All three browser runs exited 0. The read-only artifact audit passed, and the reset guard refused to reuse the existing fixture without changing its database.

No application fixes were needed. The [evaluation record](agent_on_duty_evaluation.md#a38-review-remediation--batch-4-final-integration-validation) records commands, logs, limits and the A01–A38 reassessment. The workflow, architecture and [handover](agent_on_duty_handover.md#how-to-demo-in-5-minutes) include the five-minute demonstration, scope and shared-code coordination. At this historical checkpoint, finished-run OCR warning policy was open. Batch 4B superseded that policy. Next step is Sara's review and teammate coordination before any separately authorized publication.

## 2026-12-07 — A38 Batch 4B evidence reliability enforcement

A38 and M6 remain **IN_PROGRESS**. Work continued on feature/sara/post-approval-integration at 8c73132096789ede725bcb2b987dc1a22e244993 with the 30 modified files and existing untracked test preserved.

- Added a workstation-only SQLite evidence verdict, with reason codes and document/page references. Manager decision, pending execution, payment confirmation, retry and new supplier report generation use the saved verdict. Legacy missing verdicts are uncertain. Existing decisions, ledger rows, report bytes and events retain their original meaning.
- Adapted Stream B 378010c assisted completeness and missing-record fallback, c19d890 physical row/surcharge pages and 81c51df Path B citation display. Retained the integrated OCR metadata and separate workstation indexing. Research row/page attribution and structured OCR provenance remain incomplete, so the policy blocks cases that cannot be reconciled.
- Added decision, migration, OCR and citation cases to the focused tests. The browser harness now covers a finished but unreliable verification, its visible evidence reason and the persistent internal-review outcome. The workflow, architecture and handover document the new behavior.

Exact commands and evidence are in the [Batch 4B evaluation](agent_on_duty_evaluation.md#a38-review-remediation--batch-4b-evidence-reliability). Shared extraction, calculator, retrieval and workstation coordination is pending. No live benchmark or publication was performed. Next step is Sara's review.

Batch 4B validation concluded on 2026-12-08. The broader focused run passed 192 cases and identified one fallback diagnostic gap. After correcting that gap, all 17 evidence and fallback retest cases passed, exit 0. Lint, TypeScript, static export and all five Chrome policy checkpoints passed. The index remains unchanged.

## 2026-12-08 - A38 Batch 4C final integration regression

A38 and M6 remain **IN_PROGRESS**. The full regression passed 310 tests in 200.74 s, exit 0, with one existing Starlette warning. EV01-EV12 matched 25 selectors and 44 distinct passed cases. All 16 evidence reliability cases passed, including the assisted fallback warning. Calculator/OCR compatibility, legacy migration and benchmark isolation passed with disposable fixtures. Current lint, TypeScript, static export and all 16 Chrome checkpoints passed. The first Chrome attempt timed out before assertions and the restarted modes all passed.

No application fixes were needed. The [evaluation](agent_on_duty_evaluation.md#a38-batch-4c-final-integration-regression) records commands, limits and affected acceptance verdicts. Shared-code review and remaining Stream B provenance work are documented. Batch 5 did not begin.

## 2026-12-08 - A38 Batch 5B publication blockers

Required contract ambiguity now keeps the evidence verdict uncertain through the existing decision and report gates. The default Approvals list includes unflagged uncertain and unreliable cases. The docs use portable path placeholders and identify superseded OCR policy statements as historical. The focused run passed 58 tests, the single full run passed 317, and both affected Chrome modes passed all 10 checkpoints. A38 and M6 remain IN_PROGRESS. Send the candidate for coordinated review only after Sara authorizes publication.

## 2026-12-08 - A38 Batch 5C publication and teammate follow-up

Published Batch 5C as af53acd65278f0a18c6e46724544a400b7bec2f8 on feature/sara/post-approval-integration. At publication, PR #10 was open and unmerged, and the published head matched the local commit. The pre-existing Git maintenance lock remained in place.

Two nonblocking comments covered post-decision outcome reload on Approvals and the clean demo's assumptions. The form now forwards the recorded-operation refresh warning to Approvals so it stays visible after the queue removes the reviewed card. The failed reload clears the form and keeps the manager on Approvals. A successful reload still navigates to verification detail. The clean browser check asserts the saved RELIABLE verdict and checks a single local ledger authorization. The handover describes the native-text PDF requirement, the seeded fixture and the structured OCR restriction. A38 and M6 remain IN_PROGRESS pending review and publication authorization for this follow-up.

Targeted frontend syntax, lint, type and build checks passed, and all five Chrome decision checkpoints passed. The clean RELIABLE fixture authorized 102.3000 EUR locally. The injected failure preserved feedback after the Approvals list refreshed with one committed decision request. Backend evidence remains the 317 passing Batch 5B tests.

## 2026-12-08 — Stream A closure

**A38 VERIFIED. M6 VERIFIED for the retained MVP scope.** Sara approved closure after confirmation that PR #10 merged the exact candidate tree. See the [closure evidence](agent_on_duty_evaluation.md#stream-a-closure). M5 and A36 remain DEFERRED.

## 2026-12-08 — Stream B, Batch B1

Created feature/sara/extraction-page-refs at a419f379eb4476f8026f1ad3fbdea6f18492184f in the separate local worktree. The integration worktree, original Drive checkout and fix/incomplete-verification at 81c51df64cd10e04f84a58f0d36ba4d166831afd were preserved. Research submission now requires a unique structured match and physical-page evidence retrieved before submission. B2 structured OCR reconciliation remains pending. See the [architecture](agent_on_duty_architecture.md#stream-b-research-mode-provenance) and [evaluation](agent_on_duty_evaluation.md#batch-b1-validation).

The final targeted suite passed 102 tests in 85.94 s with one existing Starlette TestClient deprecation. Mohi should review submission and clause validation. Navya should review Path B page coverage and the B2 OCR handoff. Rishiktha should review Path A chunk coverage and calculator citations. Allen should review saved audit evidence and confirm benchmark isolation before any comparative run. B2 should reconcile structured OCR rows, charges and applicable control totals by physical page before the verdict can clear the existing OCR restriction.

## Stream B, Batch B2 preflight

B2 is paused for Sara's review of the B1 workstation evidence rule. Path A requires every chunk of a physical page even when one retrieved chunk contains a uniquely supported complete row. Path B can establish coverage from the rendered structured row without the unrelated text. This affects workstation acceptance. The frozen benchmark uses the existing non-workstation behavior. A38 and M6 remain VERIFIED for the merged Stream A scope. M5 and A36 remain DEFERRED.

## Stream B — B1 correction and B2

Sara approved the common row-level acceptance rule. The B1 correction removes the full-page requirement while requiring a retrieved row witness in both workstation paths. B2 adds a conservative page-level cross-check of existing OCR output. Reconciled OCR remains uncertain pending independent source assurance. A38 and M6 remain VERIFIED for merged Stream A. M5 and A36 remain DEFERRED.

The final targeted regression passed 149 tests in 95.97 s. See the [evaluation](agent_on_duty_evaluation.md#b1-correction-and-b2-targeted-validation) for commands, limitations and the proposed B3 workstation checks.

### Questions for the 4 PM team review

- Mohi: Should a research submission remain uncertain whenever private extraction finds an identical row on an unseen page?
- Navya and Rishiktha: Are the Path B structured citation and Path A native-row witness equivalent for split rows and charges? Which layouts should B3 prioritize?
- Navya: Is page-scoped OCR geometry or independently corroborated data available for a future reliability decision?
- Allen: Are the new page-level reason codes sufficient for audit review, and do the B3 workstation checks preserve the frozen benchmark contract?


## Stream B — Batch B3

Full backend regression passed 339 tests in 150.40 s. All EV01–EV12 selectors matched passing tests. The native extraction of both clean seeds agreed with ground truth. The missing-engine mixed invoice stayed UNRELIABLE and a scripted assisted verification demonstrated the persisted approval and report safeguards. Real OCR recognition remains blocked by unavailable Tesseract. A38 and M6 remain VERIFIED for merged Stream A. M5 and A36 remain DEFERRED. See the [evaluation](agent_on_duty_evaluation.md#batch-b3-integrated-regression-and-workstation-smoke-tests).

The four local research runs saved UNCERTAIN. Both Path A cases timed out before submission and both Path B cases hit the step limit on malformed read arguments. No clean live case was eligible for authorization. B3 left application code and the frozen benchmark configuration intact.

### B3 team review questions

- Mohi and Navya: Should workstation Path B normalize a JSON array encoded as a string, and how should a regression test pin the frozen benchmark contract?
- Allen and Rishiktha: Which team-supported local Ollama configuration should B4 use to reproduce the functional matrix under a per-request timeout?
- Sara and Navya: Which existing Tesseract-enabled workstation can run the mixed fixture and record OCR version, language data, physical references and retained uncertainty?

## Stream B — Batch B4 handover preparation

Reused the 339-pass B3 regression and native extraction and calculator evidence. Confirmed the live Path B failure occurs before evidence attribution and documented a workstation-only normalization proposal for review. The underlying Ollama timeout cause remains unconfirmed. Real OCR validation requires an existing Tesseract-enabled workstation. Stream B live acceptance remains open. A38 and M6 remain VERIFIED for merged Stream A. M5 and A36 remain DEFERRED. See the [blocker assessment](agent_on_duty_evaluation.md#batch-b4-blocker-assessment) and [meeting decisions](agent_on_duty_handover.md#stream-b-team-meeting-summary).
## 2026-12-09 — Stream B, Batch B5: Shared ReadArgs normalization

**Status: local implementation, regression and branch publication VERIFIED. Teammate review, merge and live acceptance remain OPEN.**

### Team decisions

Mohi and Navya approved shared JSON-array string normalization in `ReadArgs._normalise()` rather than the workstation-only compatibility proposal documented in B4.

The correction applies to the Path B read tool in both research and assisted modes. It is benchmark-affecting and must be integrated before the official benchmark baseline is frozen.

The previous workstation-only proposal is superseded. The team agreed to review the correction through a separate small PR against main.

### Implementation

Created an isolated worktree on branch `fix/sara/readargs-json-array` from the confirmed main commit `a419f379eb4476f8026f1ad3fbdea6f18492184f`.

Modified only:

- `src/agent_on_duty/agent/react.py`
- `tests/test_agent.py`

Extended `ReadArgs._normalise()` to decode bracket-prefixed JSON-array strings in both `paths` and `path` when every decoded element is a string.

Preserved existing scalar, list and dictionary normalization, malformed and mixed-type input behavior, the combined five-file limit and existing retrieval boundaries.

Reused the existing JSON library. No additional dependencies, tool schemas, prompts, benchmark configurations, datasets or expected results were changed.

Added seven direct regression tests.

### Executed verification

- Python version: 3.12.10.
- Reused the existing APMG-development virtual environment.
- Confirmed that the imported application source belonged to the isolated B5 worktree.
- Executed `tests/test_agent.py`, `tests/test_agent_completion.py` and `tests/test_path_b_retrieval.py`.
- Result before migration: 23 passed in 64.83 seconds. The post-migration rerun passed 23 in 10.02 seconds; this is an operational observation, not a controlled benchmark.
- Final Git whitespace check passed.
- Final diff: two files, 64 insertions and 3 deletions.
- Baseline HEAD remained unchanged.

See the [B5 evaluation](agent_on_duty_evaluation.md#batch-b5-shared-readargs-normalization) for detailed test evidence.

### Tooling blockers and workaround

Codex command execution repeatedly failed before starting PowerShell commands with:

`helper_unknown_error: setup refresh had errors`

Reloading VS Code, restarting VS Code and starting a new Codex conversation did not resolve the problem.

B5 implementation, testing and Git inspection were completed manually using VS Code and PowerShell.

The existing shared `packed-refs.lock` remains untouched. Its relationship to the Codex error is unconfirmed.

### Commit and publication — 2026-12-09

Committed B5 as `30b409e2467cdd8fd26e10d05379b53fb0f33402` (`fix: normalize JSON-array read tool arguments`) on `fix/sara/readargs-json-array`. Exactly two files were committed: `src/agent_on_duty/agent/react.py` and `tests/test_agent.py`, with 64 insertions and 3 deletions. Staged and committed whitespace checks passed, and the local working directory was clean after commit.

The authorized push succeeded, and the remote feature branch commit matched the local commit. Remote `main` remained at `a419f379eb4476f8026f1ad3fbdea6f18492184f` immediately after the push. PR [#11](https://github.com/mohiyudheengulam-lgtm/APMG/pull/11) was created, as confirmed by the user. No new tests were run during publication; the prior targeted post-migration result remains 23 passed in 10.02 seconds.

**B5 local implementation, regression and branch publication are VERIFIED; PR creation is complete.** Teammate review, merge, B6 live acceptance and successful OCR recognition remain OPEN.

### Updated live acceptance plan

The B3 fallback matrix remains smoke-test evidence only. Its 100-second per-request timeout belonged to the test harness, not the agent's production configuration. The incomplete results do not establish an underlying agent or model defect.

The team agreed to use an existing Mac workstation with `qwen3:1.7b`, `nomic-embed-text` and matched benchmark model settings for the next live sanity checks.

Use a separate non-bench1 tag and preserve the official benchmark configuration.

Run both clean seeds through Path A and Path B. Retain audit JSONs, timings, retrieved evidence, recommendations and saved verdicts.

Successful real OCR recognition remains pending on a Tesseract-enabled workstation using the existing mixed-invoice fixture.

### Next actions

1. Obtain teammate review and coordinate integration of PR #11.
2. Complete B6 live verification and successful real OCR acceptance using the integrated Stream B candidate.
3. Complete B7 integration regression, documentation and handover.
4. Coordinate the agreed main commit for the official benchmark freeze.

A38 and M6 remain VERIFIED for merged Stream A. M5 and A36 remain DEFERRED. Stream B live acceptance remains OPEN.

## 2026-12-09 — Local repository migration and development recovery

**Status: VERIFIED, with a documented Codex Python execution limitation.**

Codex terminal startup failed with `helper_unknown_error: setup refresh had errors`. Windows sandbox logs showed repeated `SetSecurityInfo` error 87 while permissions were applied to Git worktree metadata on Google Drive (`G:`). Development worktrees were on `C:`, but shared Git metadata was on `G:`. This establishes the immediate sandbox setup failure; the deeper filesystem cause and any connection to the existing `packed-refs.lock` remain unconfirmed.

An independent local repository was created at `%USERPROFILE%\source\APMG-local`. The original repository, worktrees and backups remain preserved; sandbox protection was not weakened. The verified backup at `%USERPROFILE%\source\APMG-backup-20261209-140510` contains a complete-history Git bundle, all six local branch tips, binary patches for tracked changes, untracked documentation and a precautionary source copy. `git fsck` passed, and all 19 compared files matched their original SHA256 hashes. The original Google Drive repository was not deleted or cleaned up.

The central repository is not a development workspace. The local workspaces are `APMG-local-readargs-fix` (B5, `fix/sara/readargs-json-array`), `APMG-local-stream-b` (Stream B, `feature/sara/extraction-page-refs`) and `APMG-local-post-approval` (preserved older work), all under `%USERPROFILE%\source`. B5 and Stream B retain HEAD `a419f379eb4476f8026f1ad3fbdea6f18492184f`.

Independent B5 and Stream B virtual environments were created with `uv sync --locked --offline --python 3.12.10 --group dev` (Python 3.12.10, pytest 9.2.0, uv 0.13.1). Project dependency files were preserved, workspace-specific imports were verified, and a stale `PYTHONPATH` was cleared from the manual PowerShell session. Codex PowerShell and Git commands work in the new B5 workspace. Python through the Microsoft Store-based 3.12.10 environment still fails in Codex but works in manual PowerShell; conventional Python 3.12.3 ran in Codex with exit code 0. The precise interpreter/launcher compatibility cause is unknown. Preserve the existing environments; use manual PowerShell for Python tests and Codex for targeted inspection, implementation and documentation. Defer more interpreter troubleshooting until after the December 15 deadline.

The central repository's `origin` URL and standard fetch refspec match the original configuration. No GitHub fetch, push, commit or merge occurred during migration; connectivity and push permission remain unverified. Do not claim that ignored runtime databases, generated frontend assets or complete demonstration runtime state migrated.

### Next actions

1. Continue Stream B work in `APMG-local-stream-b`; use its existing environment and the documented manual PowerShell workaround for Python tests.
2. Coordinate B5 publication and review, B6 live acceptance, successful real OCR recognition, and B7 integration/handover as recorded below and in the handover.
3. Keep the original repository and verified backup until migration-dependent work is complete; do not troubleshoot the interpreter at the expense of the December 15 deadline.

B5 local implementation, targeted regression and branch publication are VERIFIED. Teammate review, merge, B6 live acceptance, successful OCR recognition and B7 integration/handover remain OPEN.

## 2026-12-09 — End-of-session checkpoint

This is the current cross-document status and supersedes earlier summary statements that describe B5 publication as pending, Codex Git/file execution as blocked, or Stream A PR #10 as awaiting merge. Those statements remain in their dated historical context; no prior test result or decision is rewritten.

### Verified status

- **Stream A:** A38 and M6 VERIFIED for the retained MVP scope; PR #10 merged. A27–A33, A36 and M5 remain DEFERRED.
- **Stream B:** B1–B5 implementation, testing and publication scopes are complete. B5 commit `30b409e2467cdd8fd26e10d05379b53fb0f33402` is published on `fix/sara/readargs-json-array`; PR [#11](https://github.com/mohiyudheengulam-lgtm/APMG/pull/11) was created. Teammate review and merge remain OPEN.
- **Acceptance:** B6 live research acceptance and successful OCR recognition remain OPEN; B7 final integration, regression and handover remain OPEN. No live acceptance is inferred from deterministic checks.

### Workspaces and current refs

| Purpose | Workspace | Branch | Commit |
| --- | --- | --- | --- |
| Stream B development | `%USERPROFILE%\source\APMG-local-stream-b` | `feature/sara/extraction-page-refs` | `a419f379eb4476f8026f1ad3fbdea6f18492184f` |
| B5 published fix | `%USERPROFILE%\source\APMG-local-readargs-fix` | `fix/sara/readargs-json-array` | `30b409e2467cdd8fd26e10d05379b53fb0f33402` |
| Central Git repository (not a development workspace) | `%USERPROFILE%\source\APMG-local` | central repository | B5 branch commit above; Stream B based at `a419f379eb4476f8026f1ad3fbdea6f18492184f` |
| Preserved older development work | `%USERPROFILE%\source\APMG-local-post-approval` | `feature/sara/post-approval-actions` | preserved worktree; no newer ref asserted here |

The independent local repository and restored worktrees were verified. The original repository and verified backup `%USERPROFILE%\source\APMG-backup-20261209-140510` remain preserved. The authorized B5 push succeeded; remote feature ref matched commit `30b409e…`, and remote main was still `a419f379…` immediately after push. PR #11 review and merge are pending. Remaining Stream B changes in this workspace are unpublished and must be preserved.

### Test and tool evidence

- B5 post-migration targeted regression: **23 passed in 10.02 seconds**. Earlier pre-migration run: 23 passed in 64.83 seconds; timings are operational observations, not a controlled benchmark.
- Stream B post-migration backend regression: **339 passed, 1 warning, in 91.45 seconds**. The warning was the existing Starlette TestClient/httpx deprecation.
- No tests were run during B5 publication. No live model or OCR acceptance is claimed.
- Codex Git and file operations are restored. Microsoft Store-based Python execution inside Codex remains unresolved; use manual PowerShell for Python tests. Existing Python environments and dependency files remain unchanged.

### Live evidence clarification and next task

B3 live research remains inconclusive. The observed 100-second timeout came from the test harness, not an established application timeout; fallback-model runs were smoke tests only. The existing synthetic mixed-invoice OCR fixture root is `%TEMP%\aod-b3-14f0a822ccce4cc08fff0fd7909ebe47`.

**Next unfinished task: locate and verify that existing fixture for teammate testing.** Then coordinate PR #11 review and merge, integrate the approved fix with Stream B, perform live research and OCR acceptance, and complete final regression and handover. Teammate coordination is needed for review/merge, the agreed Mac live matrix and a Tesseract-enabled OCR workstation.

Section 5 review target: **December 10, 2026**. Individual handover deadline: **December 15, 2026**. Final demonstration: **December 22, 2026**. Synchronization of these updated documents to the ChatGPT project remains pending until the files are uploaded.

Retained workflow results refer to local payment authorization, local email draft/export and a separate human-confirmed dispatch event. They do not represent actual bank payment, email transmission or live supplier dispatch. Synthetic and scripted checks remain distinct from live results.

## 2026-12-10 — B6.1 fixture verification and B6.2 handover

**Status: fixture integrity verified by targeted inspection; real OCR and live research acceptance remain OPEN.**

Reused the existing fixture at `%TEMP%\aod-b3-14f0a822ccce4cc08fff0fd7909ebe47\mixed-ocr`; no fixture was recreated. All three PDFs exist. SHA256: invoice `2AC69F04DB074EA264034D87BBDA6EE49D06A060BA1FC565DA9AB3D0044FE16E`, purchase order `7409B19F0F06B7B0A0BC5E79B0B8722F175EBAD16EABEE0501C86DBEA1B42A96`, goods receipt `FFCC5481486307F9B3FDC3C19611CC2751B2D3EF0874AFAE8B7AD83A22C69243`. PO and receipt hashes match their seed PDFs exactly. Invoice is the synthetic augmented PDF (6,054,536 bytes; source seed is 39,438 bytes), so hash inequality is expected; historical hash equality is not asserted.

The saved B3 extraction records physical page 1 as native (`ocr=false`, `not_required`) and page 2 as image-only with OCR skipped because Tesseract was unavailable. It reports page-1 printed controls net 3685.10, VAT 700.17 and gross 4385.27 EUR, and verdict UNRELIABLE with required OCR loss on invoice page 2. The original seed ground truth identifies invoice RE-2026-10457. The fixture creation script specifies page-2 OCR content `OCR row TEST-010 2 12.00 24.00` and `Net 24.00`. PDF page count, direct native text comparison, raster visual inspection and independent extraction could not be rerun: the Codex Python launcher failed to start its configured Microsoft Store interpreter and the fallback Python lacked PyMuPDF. No Tesseract executable was found. These checks are explicitly pending teammate confirmation; saved B3 metadata and script are historical evidence, not fresh execution.

The prior `ocr-gates.py` records scripted assisted behavior: approval blocked (409), reasoned rejection accepted, payment ledger outcome PAYMENT_BLOCKED and zero reports. It does not establish successful OCR or live model behavior. Handover package: `%TEMP%\AOD-B6-OCR-Handover`. It contains fixture copies, hashes, ground truth, prior relevant scripts/results, and instructions. No application code or seed was changed for B6.

Teammate-reported (not independently verified): main `0af83e7`, Navya OCR and Path B changes merged, bilingual OCR when both language packs are installed (otherwise available language), earliest-mentioned document-type fallback, build cache v2, duplicate workstation-only JSON-list handling removed, shared PR #11 normalization retained in `react.py`, 334 tests passing, and identical extraction outputs for 24 benchmark packages. Demo and rehearsal should use the same machine because installed OCR languages affect results. Stream B B1/B2 unpublished integration remains a dependency; main alone does not validate the full Stream B candidate. B6 successful OCR and live research acceptance and B7 final integration/regression/handover remain open.

### B6 handover finalization — 2026-12-10

Reviewed and corrected the package README flow. The prior B3 missing-engine gate is now labelled historical and is not the successful-OCR test. Added `fixture_integrity.py` for page count/native-text/image checks and page-2 rendering, and `successful_ocr_backend_gate.py` for actual pipeline OCR plus backend checks using its current saved verdict and a clearly labelled scripted model. Failures for OCR loss, unexpected RELIABLE verdict, approval success, rejection/report behavior, and ledger/report outcomes are explicit. All generated storage is isolated under disposable output homes. The package ZIP is `%USERPROFILE%\source\AOD-B6-OCR-Handover.zip`, SHA256 `DF03FAF808D35FCDBAC4CF0CB5741CA252786F622539E2493369DDB61CA0354D`; it contains 13 expected files (three synthetic PDFs, docs/manifest, three portable scripts and selected historical B3 evidence), with no databases, caches, credentials or environments.

Codex Python 3.13 is available but lacks PyMuPDF (`ModuleNotFoundError: No module named 'pymupdf'`). No PDF structure/render or OCR run was performed, and no dependency was installed. Three prepared scripts passed Python syntax compilation; archive entries and archive SHA256 were verified. The targeted fixture check remains pending in the existing manually activated project environment. B6 remains NOT VERIFIED pending Navya's successful OCR and live research evidence.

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

## 2026-12-12 — B6 teammate OCR acceptance checkpoint

Mohi ran published candidate `9286933bc770fefc5fa4db34aef49afcf6df8c37` on macOS with Tesseract 5.5.5 and `eng` and `osd` language packs (`deu` absent). Both portable scripts initially compared the status against `"succeeded"`. The application enum defines `OCRStatus.SUCCEEDED.value` as `"success"`. After changing those two comparisons, Mohi reported passing fixture structure and real OCR with correct physical-page attribution, an UNCERTAIN verdict, and successful backend safeguard checks. See the [reported results](agent_on_duty_evaluation.md#2026-12-12--b6-teammate-ocr-evidence).

Mohi also reported 356 passed and 1 skipped, identical benchmark extraction to main across 24 packages, and clean merge compatibility. The December 10 regression evidence remains the existing locally corroborated record. December 12 local checks covered the enum, exact archive changes and fixture hashes. Python execution, OCR, live model calls and regression were not performed locally for this checkpoint.

B6 remains OPEN for German OCR acceptance on the demo workstation and the live research matrix. Overall B7 remains OPEN for PR #12 review, acceptance closeout and approved merge, plus final handover and documentation synchronization. See the [corrected package and next steps](agent_on_duty_handover.md#2026-12-12--corrected-b6-portable-package).

## 2026-12-13 — B6 portable correction validation and handover

The portable acceptance script correction is **VERIFIED** for the two status comparisons, archive and fixture integrity, and manual Python syntax validation. The December 13 manual SHA256 comparison for the permanent archive copy returned `True`, and both corrected scripts passed `py_compile` with exit code 0. See the [validation record](agent_on_duty_evaluation.md#2026-12-13--b6-portable-script-validation).

The corrected package and PR #12 link were sent to Mohi and Navya. Navya was asked to run German OCR acceptance on the demo workstation. B6 remains **OPEN** for that run and the live research matrix. Overall B7 remains **OPEN** for PR #12 review and approved merge, benchmark baseline agreement and final handover closeout. See the [permanent archive location](agent_on_duty_handover.md#2026-12-13--validated-package-delivery).

## 2026-12-13 — Individual handover readiness and consolidation

The readiness review rated five of eight areas READY and three PARTIAL before consolidation. Contributions and scope, setup and startup, testing evidence, limitations and deferred work, and demonstration scenarios were ready. Git reference consolidation, Section 5 integrated architecture and team acceptance dependencies were partial.

This update consolidates the published refs and evidence provenance in the handover, documents the shared B5 tool argument normalization and its place alongside B1/B2 and the Stream A safeguards in Section 5, and records the current workflow status. Git references and the integrated architecture are ready for handover review. Sara confirmed ChatGPT project documentation synchronization after publication of `707001fdae7b15260d4abdea49e7f5736ef7c4d6`.

Both B6 acceptance activities are delegated. Navya has the German demo-workstation OCR request and Mohi has the four-run Mac research matrix request. Both results are pending and **B6 remains OPEN**. **Overall B7 remains OPEN** for review and approved merge of PR #12, benchmark baseline agreement and final acceptance closeout. Hand over the individual evidence by December 15 with pending team items explicit, then incorporate returned evidence for the December 22 demonstration. [Current handover checkpoint](agent_on_duty_handover.md#2026-12-13--individual-handover-checkpoint)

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

## Runtime presentation mismatch follow-up

Sara reported that live test report `DR-5b0096595476cee64252fc02f9d7efca` and its email showed the prior presentation. The checked-out worktree contains the new `reports.render_pdf` header and approval-neutral wording, the shared `communication._email_bytes` procurement template, and `smtp_dispatch.send` calls that shared function. Under the existing environment with `PYTHONPATH=C:\Users\saray\source\APMG-email\src`, Python resolves `api.py`, `communication.py`, `reports.py`, and `smtp_dispatch.py` from that worktree. The reported interpreter spelling `C:\Users\saray\source\APMG-final.venv\Scripts\python.exe` does not exist here; the existing interpreter is `C:\Users\saray\source\APMG-final\.venv\Scripts\python.exe`. No process was listening on port 8000 at that follow-up inspection. Sara subsequently confirmed the concrete cause and resolution: stale backend PID 18124 was terminated, the port was released, and all four imports were verified from APMG-email. The prior inference that a stale backend likely served the old presentation is now confirmed by the operator.

Using the existing interpreter and exact worktree PYTHONPATH, a fresh synthetic report and email were generated locally through a fake SMTP transport. Inspection confirmed the new PDF header and approval-neutral wording, no old draft stamp, the new procurement email body and saved finding, readable attachment name, and attachment SHA-256 equal to the exact approved PDF. The fake transport made no network connection. No code change was required for this discrepancy. Restart the backend from the corrected worktree and verify module paths before using the UI; do not reuse an old port-8000 service.



## Final SMTP acceptance - 2026-12-25

The controlled Gmail test was successful: delivery to the controlled test recipient, including the professional email and updated PDF, is **user-confirmed**. Separately, read-only inspection of the isolated AOD_HOME database confirmed a recorded SMTP `ACCEPTED` event, Message-ID `<aod-0286db4c7e554716acda3c295cd004ae@local.agent-on-duty>`, and a durable `SUPPLIER_SMTP_ACCEPTED` transition from `REPORT_APPROVED_AWAITING_DISPATCH` to `AWAITING_CORRECTED_INVOICE`. The transmission report hash matched the exact approved report hash; recipient confirmation was recorded for that same hash. The recipient address is intentionally omitted. Database evidence proves relay acceptance, while recipient delivery remains user-confirmed evidence rather than a conclusion from SMTP status alone.

The inspected synthetic case was PKG-002, verification `df86f5f8f85a`, Path B/OKF assisted. Per user-provided run evidence it used Qwen3:1.7B, finished in 19 seconds with 744 input tokens, 40 output tokens, 1/10 steps and zero invalid tool calls. The saved recommendation was a quantity discrepancy for BF-SK-M8x30 (expected 18, invoiced 20, impact 36.80; no currency is asserted here). The manager rejection and reason were recorded; `BLOCK_PAYMENT` and `DRAFT_DISCREPANCY_REPORT` each completed in one attempt. Report `DR-03de6b6aab6cb972ac07c295788aee8d` version 1 was approved at 16:07 Europe/Berlin (15:07 UTC in SQLite); the final workflow status is `AWAITING_CORRECTED_INVOICE`. All SQLite inspection was read-only. The verification JSON audit sidecar was not readable under the current filesystem permissions; therefore the detailed run metrics above remain user-provided and were not independently rechecked from that file. No email was resent. Existing duplicate-dispatch evidence includes `test_smtp_send_reserves_and_records_success`, `test_smtp_definitive_failure_allows_fresh_checked_retry`, and `test_smtp_uncertain_requires_evidence_reconciliation_before_retry`; full regression evidence is 367 passed, 1 skipped.

The runtime incident is resolved. Sara confirmed that stale backend PID 18124 was terminated and port 8000 released, then verified all four imports against the APMG-email worktree. Follow-up inspection found no listener on port 8000. The earlier stale-backend explanation is therefore confirmed; no presentation implementation change was needed for that incident. The report ID and exact import-path/runtime synthetic proof are recorded in the progress log.

Remaining limitations: the UI role selector is simulated and does not provide named-account authentication; SMTP actions additionally require the separate manager token. Supplier, invoice, purchase-order and currency fields remain unverified when absent from manager-published report evidence. Rejection comments are optional. A specific corrective action is not currently included in this PDF because none was entered in the report. SMTP `ACCEPTED` means relay acceptance and not confirmed recipient delivery. External transmission requires explicit manager authorization and a click on **Send Email**. No live mail was sent during this acceptance inspection.
