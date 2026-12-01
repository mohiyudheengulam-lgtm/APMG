You are working in the "Agent On Duty" repo (github.com/mohiyudheengulam-lgtm/APMG): a fully local procurement-verification system. An AI agent checks a package (purchase order + goods receipt + invoice + MSA contract) and produces a RECOMMENDATION with findings (flags like FLAGGED_PRICE_MISMATCH, FLAGGED_SURCHARGE, ...). A human manager then records a final DECISION. The agent can never write a decision — that rule (human-in-the-loop, HITL) is the core of the project and must stay intact.

## Goal
Implement POST-APPROVAL ACTIONS: after the manager records a decision, the system must execute concrete, auditable downstream actions. Supervisor requirement from supervised meeting 6: "identifying and flagging discrepancies is only the first phase — the system must execute concrete downstream actions once human approval is granted (database commits, spreadsheet logs, finalized audit records, notifications)." This is demoed live on 2026-12-22.

## Read first (do not skip)
- `src/agent_on_duty/audit/store.py` — SQLite schema (`verifications`, `decisions`, triggers), `RecommendationWriter`, and `approve()` (line ~111), the ONLY function that writes a final decision.
- `src/agent_on_duty/schemas.py` — `Decision` (APPROVED / REJECTED / OVERRIDDEN), `ManagerDecision`, `Finding`, `Flag`, `SourceRef`.
- `src/agent_on_duty/api.py` — FastAPI; `POST /api/verifications/{vid}/decision` calls `approve()`; `GET /api/verifications/{vid}` returns `{row, audit, expected}`.
- `src/agent_on_duty/paths.py` — `RESULTS`, `DATA` (results/ is gitignored).
- `tests/test_hitl.py` — test style and fixtures to copy.
- `web/AGENTS.md` — the Next.js version in `web/` has breaking changes; read the docs it points to before touching the frontend.
- `web/src/components/decision.tsx` and `web/src/app/verifications/view/page.tsx` — where the decision is made and shown.

## What to build

### 1. `src/agent_on_duty/actions.py` (new)
A deterministic module — plain Python, NO LLM calls, NO network, NO email sending (the system is fully local).
`run_post_approval_actions(db_path: Path, verification_id: str, out_dir: Path) -> list[dict]`
Reads the verification row, its decision row, and its audit JSON, then executes the actions for that decision:

| Decision | Actions |
|---|---|
| APPROVED | `PAYMENT_RELEASED` — append a row to the payments ledger CSV. If the recommendation had flags, include the manager's comment as justification. |
| REJECTED | `PAYMENT_BLOCKED` ledger row + `VENDOR_DISPUTE_NOTE` — write a Markdown dispute letter to the vendor listing every finding (flag, item, expected vs actual, amount, and evidence as "document p. N"). |
| OVERRIDDEN | `PAYMENT_ON_HOLD` ledger row + `INTERNAL_REVIEW_NOTE` — Markdown note for procurement containing the override reason and the agent findings that were overridden. |

Every decision additionally gets `AUDIT_FINALIZED`: add a `post_approval_actions` list to the verification's audit JSON (action, status, timestamp, output path).

Outputs (under `out_dir`, default `RESULTS / "actions"`):
- `payments_ledger.csv` — columns: timestamp, verification_id, package_id, invoice_number, vendor, amount, currency, decision, action, reviewer, comment. Append; write header only if the file is new. Opens in Excel/Numbers = the "spreadsheet log".
- `notes/<verification_id>_<action>.md` — dispute / internal notes.
Get invoice number, vendor, amount from the audit JSON (`submitted_values`, `findings`); if a value is missing write an empty cell — never crash on missing data.

### 2. Database: `actions` table in `store.py`
Add to the schema (CREATE TABLE IF NOT EXISTS so existing DBs keep working):
`actions(verification_id TEXT, action TEXT, status TEXT CHECK (status IN ('DONE','FAILED')), detail TEXT, output_path TEXT, created_at TEXT)`
plus a TRIGGER that ABORTs any insert into `actions` when no row exists in `decisions` for that verification_id ("no manager decision recorded") — the same pattern as the existing `reviewed_requires_decision` trigger. This makes "no action without a human decision" a database guarantee, like the rest of the HITL gate.

### 3. Wire it in
- Call `run_post_approval_actions` from the API `decide` endpoint and from `src/agent_on_duty/ui/app.py` right AFTER `approve()` succeeds. Do NOT change `approve()`'s signature or logic, and do not let actions write to `decisions`.
- If an action fails, record it with status FAILED and the error text — never roll back or undo the manager's decision.
- Return the action list in the decision response, and include it in `GET /api/verifications/{vid}`.
- Add `GET /api/actions` that returns the latest actions across all verifications (for a log view).

### 4. Frontend
On `web/src/app/verifications/view/page.tsx`, below the recorded manager decision, add an "Actions taken" panel: each action with status (DONE/FAILED), time, and the output file name. Match the existing component style (`web/src/components/ui.tsx`, Tailwind classes already used in the page). Run `npm run lint` in `web/`.

### 5. Tests — `tests/test_actions.py`
Copy the fixture style from `tests/test_hitl.py`; use `tmp_path`, no Ollama. Cover at least:
- APPROVED on a clean recommendation → one PAYMENT_RELEASED ledger row + AUDIT_FINALIZED in the audit JSON.
- REJECTED on a flagged recommendation → PAYMENT_BLOCKED + dispute note that contains every flag and its "document p. N" evidence.
- OVERRIDDEN → PAYMENT_ON_HOLD + internal note containing the override reason.
- Inserting into `actions` before a decision exists raises `sqlite3.IntegrityError` (the trigger works).
- A failing action (e.g. unwritable out_dir) is recorded as FAILED and the decision row still exists.
- Ledger header is written once across two decisions.

## Rules
- Work on a branch `feature/sara/post-approval-actions`; open a pull request to `main` for Mohiyudheen to review. Do not push to main.
- Do not modify `src/agent_on_duty/agent/`, `retrieval/`, `extraction/`, or the benchmark scripts.
- `uv run pytest` must pass (all existing tests plus yours).
- Match the existing code style: short docstrings, type hints, comments only where the "why" is not obvious.
- Do not commit generated files (results/, data/, .next/, node_modules/).

## Done when
In the web app: verify a package → record a decision → the "Actions taken" panel shows the actions, `results/actions/payments_ledger.csv` has the new row, the note file exists for REJECTED/OVERRIDDEN, and the audit JSON contains `post_approval_actions`. Include a short "How to demo" section in the PR description with those steps.
