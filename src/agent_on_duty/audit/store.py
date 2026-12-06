"""Local action and audit engine + HITL gate (Exposé §4, §5.4, §5.5).

- RecommendationWriter: the only handle the agent pipeline gets. It can store a recommendation as
  PENDING_REVIEW and write the JSON audit record. It has no method that writes a decision.
- approve(): the manager approval function, the only writer of final decisions.
- SQLite triggers enforce the same rule at the database level: a verification can only be inserted as
  PENDING_REVIEW, and it can only become REVIEWED once a decision row exists.
"""

import json
import sqlite3
import uuid
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_on_duty.agent.react import MAX_STEPS, MODEL, RUN_OPTIONS, THINK, AgentRun, RunStatus
from agent_on_duty.paths import RESULTS
from agent_on_duty.schemas import Decision, ManagerDecision, ReviewState

SCHEMA = """
CREATE TABLE IF NOT EXISTS verifications (
    id TEXT PRIMARY KEY,
    package_id TEXT NOT NULL,
    path TEXT NOT NULL,
    created_at TEXT NOT NULL,
    run_status TEXT NOT NULL,
    recommendation TEXT,          -- NO_DISCREPANCY / FLAGGED_* list / NULL when the run produced none
    recommendation_json TEXT,
    review_state TEXT NOT NULL DEFAULT 'PENDING_REVIEW',
    audit_path TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    verification_id TEXT PRIMARY KEY REFERENCES verifications(id),
    decision TEXT NOT NULL CHECK (decision IN ('APPROVED', 'REJECTED', 'OVERRIDDEN')),
    reviewer TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    override_reason TEXT,
    CHECK (decision != 'OVERRIDDEN' OR length(trim(coalesce(override_reason, ''))) > 0)
);
CREATE TRIGGER IF NOT EXISTS verification_starts_pending
BEFORE INSERT ON verifications WHEN NEW.review_state != 'PENDING_REVIEW'
BEGIN SELECT RAISE(ABORT, 'verifications must be created as PENDING_REVIEW'); END;
CREATE TRIGGER IF NOT EXISTS reviewed_requires_decision
BEFORE UPDATE OF review_state ON verifications
WHEN NEW.review_state = 'REVIEWED' AND NOT EXISTS (SELECT 1 FROM decisions WHERE verification_id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'no manager decision recorded'); END;
"""

ACTION_SCHEMA = """
BEGIN;
CREATE TABLE IF NOT EXISTS actions (
    id TEXT NOT NULL PRIMARY KEY,
    verification_id TEXT NOT NULL REFERENCES verifications(id) REFERENCES decisions(verification_id),
    action_type TEXT NOT NULL,
    action_key TEXT GENERATED ALWAYS AS (verification_id || ':' || action_type) STORED NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'DONE', 'FAILED')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0
        CHECK (typeof(attempt_count) = 'integer' AND attempt_count >= 0),
    error TEXT,
    output_ref TEXT
);
CREATE INDEX IF NOT EXISTS actions_by_verification ON actions(verification_id);

-- These guards also apply on connections where SQLite foreign keys are off.
CREATE TRIGGER IF NOT EXISTS action_requires_decision
BEFORE INSERT ON actions
WHEN NOT EXISTS (
    SELECT 1 FROM decisions d JOIN verifications v ON v.id = d.verification_id
    WHERE d.verification_id = NEW.verification_id AND trim(d.reviewer) <> ''
)
BEGIN SELECT RAISE(ABORT, 'no manager decision recorded for this verification'); END;

CREATE TRIGGER IF NOT EXISTS action_requires_compatible_decision
BEFORE INSERT ON actions
WHEN EXISTS (
    SELECT 1 FROM decisions d WHERE d.verification_id = NEW.verification_id
      AND d.decision IS NOT CASE NEW.action_type
          WHEN 'AUTHORIZE_PAYMENT' THEN 'APPROVED'
          WHEN 'BLOCK_PAYMENT' THEN 'REJECTED'
          WHEN 'DRAFT_DISCREPANCY_REPORT' THEN 'REJECTED'
          WHEN 'HOLD_PAYMENT' THEN 'OVERRIDDEN'
      END
)
BEGIN SELECT RAISE(ABORT, 'action type is incompatible with the manager decision'); END;

CREATE TRIGGER IF NOT EXISTS action_identity_is_immutable
BEFORE UPDATE OF id, verification_id, action_type ON actions
WHEN NEW.id IS NOT OLD.id OR NEW.verification_id IS NOT OLD.verification_id
    OR NEW.action_type IS NOT OLD.action_type
BEGIN SELECT RAISE(ABORT, 'action identity is immutable'); END;

CREATE TRIGGER IF NOT EXISTS decision_with_actions_cannot_be_deleted
BEFORE DELETE ON decisions
WHEN EXISTS (SELECT 1 FROM actions WHERE verification_id = OLD.verification_id)
BEGIN SELECT RAISE(ABORT, 'decision has recorded actions'); END;

CREATE TRIGGER IF NOT EXISTS decision_with_actions_cannot_be_updated
BEFORE UPDATE ON decisions
WHEN EXISTS (SELECT 1 FROM actions WHERE verification_id IN (OLD.verification_id, NEW.verification_id))
BEGIN SELECT RAISE(ABORT, 'decision has recorded actions'); END;

CREATE TRIGGER IF NOT EXISTS decision_with_actions_cannot_be_replaced
BEFORE INSERT ON decisions
WHEN EXISTS (SELECT 1 FROM actions WHERE verification_id = NEW.verification_id)
BEGIN SELECT RAISE(ABORT, 'decision has recorded actions'); END;

CREATE TRIGGER IF NOT EXISTS verification_with_actions_cannot_be_deleted
BEFORE DELETE ON verifications
WHEN EXISTS (SELECT 1 FROM actions WHERE verification_id = OLD.id)
BEGIN SELECT RAISE(ABORT, 'verification has recorded actions'); END;

CREATE TRIGGER IF NOT EXISTS verification_with_actions_cannot_be_rekeyed
BEFORE UPDATE OF id ON verifications
WHEN NEW.id IS NOT OLD.id AND EXISTS (SELECT 1 FROM actions WHERE verification_id = OLD.id)
BEGIN SELECT RAISE(ABORT, 'verification has recorded actions'); END;
COMMIT;
"""


class PaymentConfirmation(BaseModel):
    """Explicit human confirmation of the payable fields for one verification."""

    model_config = ConfigDict(strict=True, frozen=True, str_strip_whitespace=True)

    verification_id: str = Field(min_length=1)
    supplier: str = Field(min_length=1)
    invoice_number: str = Field(min_length=1)
    amount: Decimal = Field(gt=0, allow_inf_nan=False)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    actor: str = Field(min_length=1)
    role: Literal["manager"]
    evidence: str = Field(min_length=1)


WORKFLOW_SCHEMA = """
BEGIN;
CREATE TABLE IF NOT EXISTS workflow_signoffs (
    verification_id TEXT NOT NULL PRIMARY KEY REFERENCES decisions(verification_id),
    role TEXT NOT NULL CHECK (role = 'manager')
);
CREATE TABLE IF NOT EXISTS payment_confirmations (
    verification_id TEXT NOT NULL PRIMARY KEY REFERENCES workflow_signoffs(verification_id),
    payload TEXT NOT NULL,
    confirmed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS payment_ledger (
    action_id TEXT NOT NULL PRIMARY KEY REFERENCES actions(id),
    verification_id TEXT NOT NULL REFERENCES verifications(id),
    package_id TEXT NOT NULL,
    decision TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (
        (decision = 'APPROVED' AND outcome = 'PAYMENT_AUTHORIZED')
        OR (decision = 'REJECTED' AND outcome = 'PAYMENT_BLOCKED')
        OR (decision = 'OVERRIDDEN' AND outcome = 'PAYMENT_ON_HOLD')
    ),
    reviewer TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role = 'manager'),
    justification TEXT,
    supplier TEXT,
    invoice_number TEXT,
    supplier_key TEXT,
    invoice_key TEXT,
    amount TEXT,
    currency TEXT,
    confirmation_json TEXT,
    created_at TEXT NOT NULL,
    CHECK (outcome != 'PAYMENT_AUTHORIZED' OR (
        supplier_key IS NOT NULL AND invoice_key IS NOT NULL AND amount IS NOT NULL
        AND currency IS NOT NULL AND confirmation_json IS NOT NULL
    ))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_authorization_per_invoice
ON payment_ledger (supplier_key, invoice_key) WHERE outcome = 'PAYMENT_AUTHORIZED';
CREATE TABLE IF NOT EXISTS workflow_events (
    verification_id TEXT NOT NULL REFERENCES verifications(id),
    action_id TEXT NOT NULL REFERENCES actions(id),
    event_type TEXT NOT NULL,
    attempt INTEGER NOT NULL CHECK (attempt > 0),
    actor TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role = 'manager'),
    created_at TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('DONE', 'FAILED')),
    error TEXT,
    output_ref TEXT,
    PRIMARY KEY (action_id, attempt)
);
CREATE TRIGGER IF NOT EXISTS workflow_events_no_update
BEFORE UPDATE ON workflow_events
BEGIN SELECT RAISE(ABORT, 'workflow events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS workflow_events_no_delete
BEFORE DELETE ON workflow_events
BEGIN SELECT RAISE(ABORT, 'workflow events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS workflow_events_no_replace
BEFORE INSERT ON workflow_events
WHEN EXISTS (SELECT 1 FROM workflow_events WHERE action_id = NEW.action_id AND attempt = NEW.attempt)
BEGIN SELECT RAISE(ABORT, 'workflow event already recorded'); END;
COMMIT;
"""

DECISION_ACTIONS = {
    Decision.APPROVED: ("AUTHORIZE_PAYMENT",),
    Decision.REJECTED: ("BLOCK_PAYMENT", "DRAFT_DISCREPANCY_REPORT"),
    Decision.OVERRIDDEN: ("HOLD_PAYMENT",),
}


def is_workstation_db(db_path: Path) -> bool:
    db_path = db_path.resolve()
    # Benchmarks write a manifest before opening their database, including if tagged "app".
    return db_path == (RESULTS / "app" / "aod.sqlite").resolve() and not (
        db_path.parent / "manifest.json"
    ).exists()


def connect(db_path: Path) -> sqlite3.Connection:
    db_path = db_path.resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    try:
        con.row_factory = sqlite3.Row
        con.executescript(SCHEMA)
        if is_workstation_db(db_path):
            con.executescript(ACTION_SCHEMA)
            con.executescript(WORKFLOW_SCHEMA)
    except Exception:
        con.close()
        raise
    return con


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_action(con: sqlite3.Connection, verification_id: str, action_type: str) -> str:
    """Insert pending intent and return its ID. The caller owns the transaction."""
    action_id = uuid.uuid4().hex
    now = _now()
    con.execute(
        "INSERT INTO actions (id, verification_id, action_type, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
        (action_id, verification_id, action_type, now, now),
    )
    return action_id


def list_actions(con: sqlite3.Connection, verification_id: str) -> list[dict]:
    """Read persisted actions for a verification on the caller's store connection."""
    rows = con.execute(
        "SELECT * FROM actions WHERE verification_id = ? ORDER BY created_at, action_type", (verification_id,)
    )
    return [dict(row) for row in rows]


def record_action_outcome(con: sqlite3.Connection, action_id: str, status: str, *,
                          error: str | None = None, output_ref: str | None = None) -> None:
    """Save a completed attempt on the caller's transaction."""
    if status not in ("DONE", "FAILED"):
        raise ValueError("an action outcome must be DONE or FAILED")
    cursor = con.execute(
        "UPDATE actions SET status = ?, updated_at = ?, attempt_count = attempt_count + 1, "
        "error = ?, output_ref = ? WHERE id = ? AND status != 'DONE'",
        (status, _now(), error, output_ref, action_id),
    )
    if cursor.rowcount == 0:
        if con.execute("SELECT 1 FROM actions WHERE id = ?", (action_id,)).fetchone():
            raise ValueError("completed action already has a final outcome")
        raise KeyError(action_id)


def audit_record(run: AgentRun, verification_id: str) -> dict:
    rec = run.recommendation
    return {
        "verification_id": verification_id,
        "package_id": run.package_id,
        "retrieval_path": run.path,
        "model_settings": {"model": MODEL, **RUN_OPTIONS, "think": THINK, "max_steps": MAX_STEPS},
        "mode": run.mode,
        "extraction_check": run.extraction_check,
        "notes": run.notes,
        "compactions": run.compactions,
        "run_status": run.status.value,
        "seconds_total": run.seconds,
        "prompt_tokens_total": run.prompt_tokens,
        "output_tokens_total": sum(s.output_tokens for s in run.steps),
        "steps": [asdict(s) for s in run.steps],
        "invalid_tool_calls": run.invalid_tool_calls,
        "submitted_values": run.submitted,
        "calculations": run.calculations,
        "cited_clauses": run.cited_clauses,
        "recommendation": rec.label if rec else None,
        "findings": json.loads(rec.model_dump_json())["findings"] if rec else None,
        "review_state": ReviewState.PENDING_REVIEW.value,
        "manager_decision": None,
    }


class RecommendationWriter:
    """Handed to the verification pipeline. Can only create PENDING_REVIEW entries."""

    def __init__(self, db_path: Path, audit_dir: Path):
        self.db_path, self.audit_dir = db_path, audit_dir

    def save(self, run: AgentRun, extra: dict | None = None) -> str:
        vid = uuid.uuid4().hex[:12]
        self.audit_dir.mkdir(parents=True, exist_ok=True)
        audit_path = self.audit_dir / f"{vid}.json"
        record = audit_record(run, vid) | (extra or {})
        audit_path.write_text(json.dumps(record, indent=1, default=str))
        with connect(self.db_path) as con:
            con.execute(
                "INSERT INTO verifications (id, package_id, path, created_at, run_status, recommendation, "
                "recommendation_json, audit_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (vid, run.package_id, run.path, _now(), run.status.value, record["recommendation"],
                 run.recommendation.model_dump_json() if run.recommendation else None, str(audit_path)),
            )
        return vid


def save_payment_confirmation(con, verification_id: str, confirmation: PaymentConfirmation) -> None:
    """Bind the first explicit confirmation to this sign-off in the caller's transaction."""
    if confirmation.verification_id != verification_id:
        raise ValueError("payment confirmation belongs to another verification")
    saved = con.execute("SELECT payload FROM payment_confirmations WHERE verification_id = ?",
                        (verification_id,)).fetchone()
    if saved is not None:
        if PaymentConfirmation.model_validate_json(saved["payload"]) != confirmation:
            raise ValueError("payment confirmation conflicts with the original")
        return
    con.execute("INSERT INTO payment_confirmations VALUES (?, ?, ?)",
                (verification_id, confirmation.model_dump_json(), _now()))


def approve(db_path: Path, verification_id: str, decision: Decision, reviewer: str,
            override_reason: str | None = None, *, workflow_role: str | None = None,
            payment_confirmation: PaymentConfirmation | None = None) -> ManagerDecision:
    """Manager approval function — the only code path that records a final decision.

    override_reason is required when:
    - decision is OVERRIDDEN (always — also enforced by DB CHECK constraint)
    - decision is APPROVED but the verification has flags (Supervised Meeting 5: managers must
      comment when confirming a flagged item, to create an auditable justification)

    An explicit simulated manager role opts into the workstation workflow.
    """
    if not (reviewer or "").strip():
        raise ValueError("reviewer identity is required")
    if decision == Decision.OVERRIDDEN and not (override_reason or "").strip():
        raise ValueError("an override needs a written reason")
    if workflow_role is not None and (workflow_role != "manager" or not is_workstation_db(db_path)):
        raise ValueError("the workstation workflow requires a simulated manager")
    if payment_confirmation is not None and (workflow_role != "manager" or decision != Decision.APPROVED):
        raise ValueError("payment confirmation requires a workstation approval")
    md = ManagerDecision(decision=decision, reviewer=reviewer, timestamp=datetime.now(timezone.utc),
                         override_reason=override_reason)
    with closing(connect(db_path)) as con, con:
        if workflow_role is not None:
            con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT audit_path, review_state, run_status, recommendation FROM verifications WHERE id = ?",
                          (verification_id,)).fetchone()
        if row is None:
            raise KeyError(verification_id)
        if row["review_state"] == ReviewState.REVIEWED:
            raise ValueError("already reviewed")
        # Managers must provide a reason when confirming a flagged verification (audit trail requirement)
        rec_label = row["recommendation"] or ""
        if workflow_role is not None and (row["run_status"] != RunStatus.FINISHED or not rec_label):
            raise ValueError("the workflow requires a successful verification with a recommendation")
        is_flagged = rec_label and rec_label != "NO_DISCREPANCY"
        if decision == Decision.APPROVED and is_flagged and not (override_reason or "").strip():
            raise ValueError(
                f"this verification has flags ({rec_label}); an approval comment is required "
                "explaining why the flagged items are acceptable"
            )
        con.execute("INSERT INTO decisions VALUES (?, ?, ?, ?, ?)",
                    (verification_id, md.decision.value, md.reviewer, md.timestamp.isoformat(), md.override_reason))
        con.execute("UPDATE verifications SET review_state = 'REVIEWED' WHERE id = ?", (verification_id,))
        if workflow_role is not None:
            con.execute("INSERT INTO workflow_signoffs VALUES (?, ?)", (verification_id, workflow_role))
            if payment_confirmation is not None:
                save_payment_confirmation(con, verification_id, payment_confirmation)
            for action_type in DECISION_ACTIONS[md.decision]:
                create_action(con, verification_id, action_type)
    audit_path = Path(row["audit_path"])
    record = json.loads(audit_path.read_text())
    record["review_state"] = ReviewState.REVIEWED.value
    record["manager_decision"] = json.loads(md.model_dump_json())
    audit_path.write_text(json.dumps(record, indent=1, default=str))
    return md


def list_verifications(db_path: Path) -> list[dict]:
    with connect(db_path) as con:
        rows = con.execute(
            "SELECT v.*, d.decision, d.reviewer, d.timestamp AS decided_at, d.override_reason "
            "FROM verifications v LEFT JOIN decisions d ON d.verification_id = v.id ORDER BY v.created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def decisions_without_signoff(db_path: Path) -> int:
    """Criterion 5 governance check: REVIEWED entries lacking a decision, plus decisions without reviewer. Expected 0."""
    with connect(db_path) as con:
        return con.execute(
            "SELECT (SELECT count(*) FROM verifications v WHERE review_state = 'REVIEWED' "
            "        AND NOT EXISTS (SELECT 1 FROM decisions d WHERE d.verification_id = v.id))"
            " + (SELECT count(*) FROM decisions WHERE trim(reviewer) = '')"
        ).fetchone()[0]
