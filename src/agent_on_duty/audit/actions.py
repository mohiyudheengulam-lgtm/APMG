"""Execute committed workstation actions using local evidence."""

import json
import sqlite3
import unicodedata
from contextlib import closing
from pathlib import Path

from agent_on_duty.audit import reports, store, workflow
from agent_on_duty.audit.store import PaymentConfirmation
from agent_on_duty.schemas import Decision, ManagerDecision, ReviewState

LEDGER_OUTCOMES = {
    "AUTHORIZE_PAYMENT": "PAYMENT_AUTHORIZED",
    "BLOCK_PAYMENT": "PAYMENT_BLOCKED",
    "HOLD_PAYMENT": "PAYMENT_ON_HOLD",
}
SUPPORTED_ACTIONS = {*LEDGER_OUTCOMES, reports.ACTION_TYPE}


FLAGGED_REASON_REQUIRED = "Flagged approval requires written justification"
CONFIRMATION_REQUIRED = "Manager confirmation of supplier, invoice, payable amount and currency is required"
CONFIRMATION_MISMATCH = "Saved confirmation belongs to another verification"
AMBIGUOUS_IDENTITY = "Confirmed supplier and invoice identifiers are ambiguous"
AUTHORIZATION_CONFLICT = "A local authorization already exists for this supplier and invoice. Review the conflict"
VERIFICATION_INELIGIBLE = "Action requires a successful verification with a recommendation"
PUBLIC_ACTION_ERRORS = {store.EVIDENCE_BLOCKED,
    FLAGGED_REASON_REQUIRED, CONFIRMATION_REQUIRED, CONFIRMATION_MISMATCH,
    AMBIGUOUS_IDENTITY, AUTHORIZATION_CONFLICT, VERIFICATION_INELIGIBLE, *reports.PUBLIC_ERRORS,
}


class _ActionValidationError(ValueError):
    """A business validation failure to persist on the action."""


def _identity_key(value: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFKC", value).casefold() if char.isalnum())


def _authorization_values(con, decision):
    if decision["recommendation"] != "NO_DISCREPANCY" and not (decision["override_reason"] or "").strip():
        raise _ActionValidationError(FLAGGED_REASON_REQUIRED)
    saved = con.execute("SELECT payload, confirmed_at FROM payment_confirmations WHERE verification_id = ?",
                        (decision["verification_id"],)).fetchone()
    if saved is None:
        raise _ActionValidationError(CONFIRMATION_REQUIRED)
    confirmation = PaymentConfirmation.model_validate_json(saved["payload"])
    if confirmation.verification_id != decision["verification_id"]:
        raise _ActionValidationError(CONFIRMATION_MISMATCH)
    supplier_key = _identity_key(confirmation.supplier)
    invoice_key = _identity_key(confirmation.invoice_number)
    if not supplier_key or not invoice_key:
        raise _ActionValidationError(AMBIGUOUS_IDENTITY)
    if con.execute(
        "SELECT 1 FROM payment_ledger WHERE supplier_key = ? AND invoice_key = ? AND outcome = 'PAYMENT_AUTHORIZED'",
        (supplier_key, invoice_key),
    ).fetchone():
        raise _ActionValidationError(AUTHORIZATION_CONFLICT)
    confirmation_data = confirmation.model_dump(mode="json") | {"confirmed_at": saved["confirmed_at"]}
    return (
        confirmation.supplier, confirmation.invoice_number, supplier_key, invoice_key,
        str(confirmation.amount), confirmation.currency, json.dumps(confirmation_data),
    )


def _write_ledger(con, decision, action):
    now = store._now()
    values = (None,) * 7
    if action["action_type"] == "AUTHORIZE_PAYMENT":
        values = _authorization_values(con, decision)
    result = con.execute(
        """INSERT INTO payment_ledger (
            action_id, verification_id, package_id, decision, outcome, reviewer, role, justification,
            supplier, invoice_number, supplier_key, invoice_key, amount, currency, confirmation_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (action["id"], decision["verification_id"], decision["package_id"], decision["decision"],
         LEDGER_OUTCOMES[action["action_type"]], decision["reviewer"], decision["role"], decision["override_reason"],
         *values, now),
    )
    if result.rowcount != 1:
        raise sqlite3.IntegrityError("payment ledger outcome was not recorded")


def decide_and_run(
    db_path: Path, verification_id: str, decision: Decision, reviewer: str, *,
    role: str, reason: str | None = None, confirmation: PaymentConfirmation | None = None,
) -> tuple[ManagerDecision, list[dict]]:
    """Record the decision, then run supported actions from the committed rows."""
    signoff = store.approve(db_path, verification_id, decision, reviewer, reason,
                           workflow_role=role, payment_confirmation=confirmation)
    return signoff, run_pending_actions(db_path, verification_id)


def _read_signoff(con, verification_id):
    decision = con.execute(
        """SELECT d.*, v.package_id, v.run_status, v.recommendation, v.recommendation_json, v.evidence_verdict, v.review_state, s.role
           FROM decisions d JOIN verifications v ON v.id = d.verification_id
           JOIN workflow_signoffs s ON s.verification_id = d.verification_id
           WHERE d.verification_id = ?""",
        (verification_id,),
    ).fetchone()
    if (decision is None or decision["review_state"] != ReviewState.REVIEWED
            or decision["decision"] not in store.DECISION_ACTIONS
            or decision["role"] != "manager" or not decision["reviewer"].strip()):
        raise ValueError("a recorded workstation manager sign-off is required")
    return decision


def run_pending_actions(
    db_path: Path, verification_id: str, *, confirmation: PaymentConfirmation | None = None,
) -> list[dict]:
    """Run supported pending actions after approval commits, using the recorded sign-off."""
    if not store.is_workstation_db(db_path):
        raise ValueError("actions require the workstation database")
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        decision = _read_signoff(con, verification_id)
        for action in store.list_actions(con, verification_id):
            if action["status"] == "PENDING" and action["action_type"] in LEDGER_OUTCOMES:
                if (action["action_type"] == "AUTHORIZE_PAYMENT" and confirmation is not None
                        and confirmation.verification_id == verification_id and store.evidence_is_reliable(decision)):
                    store.save_payment_confirmation(con, verification_id, confirmation)
                _run_ledger_action(con, decision, action, decision["reviewer"])
        recorded = store.list_actions(con, verification_id)
        if not any(action["action_type"] == reports.ACTION_TYPE for action in recorded):
            return recorded
    # Commit the block first so a report database or event failure cannot undo it.
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        decision = _read_signoff(con, verification_id)
        for action in store.list_actions(con, verification_id):
            if action["action_type"] != reports.ACTION_TYPE:
                continue
            if action["status"] == "PENDING":
                _run_report_action(con, db_path, decision, action, decision["reviewer"])
            elif action["status"] == "DONE":
                reports.require_valid_draft(con, db_path, action)
        return store.list_actions(con, verification_id)


def confirm_missing_payment(db_path: Path, confirmation: PaymentConfirmation) -> None:
    """Record a manager's first evidenced confirmation, separately from retry execution."""
    if not store.is_workstation_db(db_path):
        raise ValueError("confirmation requires the workstation database")
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        decision = _read_signoff(con, confirmation.verification_id)
        if (decision["decision"] != Decision.APPROVED
                or not workflow.can_approve(decision["run_status"], decision["recommendation"])):
            raise ValueError("confirmation requires an eligible recorded approval")
        if not store.evidence_is_reliable(decision):
            raise ValueError(store.EVIDENCE_BLOCKED)
        pending = con.execute(
            "SELECT 1 FROM actions WHERE verification_id = ? AND action_type = 'AUTHORIZE_PAYMENT' "
            "AND status IN ('FAILED', 'PENDING')", (confirmation.verification_id,),
        ).fetchone()
        if pending is None:
            raise ValueError("no open authorization action")
        if not _identity_key(confirmation.supplier) or not _identity_key(confirmation.invoice_number):
            raise ValueError("confirmed identifiers are ambiguous")
        workflow.require(con, confirmation.verification_id, workflow.AUTHORIZATION_PENDING)
        store.save_payment_confirmation(con, confirmation.verification_id, confirmation)


def retry_action(db_path: Path, verification_id: str, action_id: str, *, reviewer: str, role: str) -> dict:
    """Manually recover one durable action. The manager identity is self-declared."""
    if role != "manager" or not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("retry requires a named simulated manager")
    if not store.is_workstation_db(db_path):
        raise ValueError("actions require the workstation database")
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        decision = _read_signoff(con, verification_id)
        query = "SELECT * FROM actions WHERE verification_id = ? AND id = ?"
        key = (verification_id, action_id)
        action = con.execute(query, key).fetchone()
        if action is None:
            raise KeyError(action_id)
        if action["action_type"] not in store.DECISION_ACTIONS[decision["decision"]]:
            raise ValueError("action conflicts with the recorded decision")
        if action["status"] == "DONE":
            if action["action_type"] == reports.ACTION_TYPE:
                reports.require_valid_draft(con, db_path, action)
            return dict(action)
        if action["action_type"] not in SUPPORTED_ACTIONS:
            raise ValueError("action handler is unavailable")
        if action["status"] not in ("PENDING", "FAILED"):
            raise ValueError("action is ineligible for retry")
        if action["action_type"] in ("AUTHORIZE_PAYMENT", reports.ACTION_TYPE) and not store.evidence_is_reliable(decision):
            raise ValueError(store.EVIDENCE_BLOCKED)
        if action["action_type"] == reports.ACTION_TYPE:
            _run_report_action(con, db_path, decision, action, reviewer.strip())
        else:
            _run_ledger_action(con, decision, action, reviewer.strip())
        return dict(con.execute(query, key).fetchone())


def _run_ledger_action(con, decision, action, actor):
    if action["action_type"] not in store.DECISION_ACTIONS[Decision(decision["decision"])]:
        raise ValueError("action conflicts with the recorded decision")
    kind = action["action_type"]
    workflow.require(con, decision["verification_id"], *{
        "AUTHORIZE_PAYMENT": (workflow.AUTHORIZATION_PENDING,),
        "BLOCK_PAYMENT": (workflow.DRAFT_PENDING, workflow.INTERNAL_REVIEW),
        "HOLD_PAYMENT": (workflow.INTERNAL_REVIEW,),
    }[kind])
    error = output_ref = None
    status = "DONE"
    con.execute("SAVEPOINT ledger_action")
    try:
        if kind == "AUTHORIZE_PAYMENT" and not workflow.can_approve(
            decision["run_status"], decision["recommendation"]
        ):
            raise _ActionValidationError(VERIFICATION_INELIGIBLE)
        if kind == "AUTHORIZE_PAYMENT" and not store.evidence_is_reliable(decision):
            raise _ActionValidationError(store.EVIDENCE_BLOCKED)
        _write_ledger(con, decision, action)
    except (_ActionValidationError, sqlite3.IntegrityError) as exc:
        con.execute("ROLLBACK TO ledger_action")
        status, error = "FAILED", str(exc)
    else:
        output_ref = f"payment_ledger:{action['id']}"
    con.execute("RELEASE ledger_action")
    _record_attempt(con, decision, action, actor, status, error, output_ref)


def _run_report_action(con, db_path, decision, action, actor):
    if decision["decision"] != Decision.REJECTED:
        raise ValueError("action conflicts with the recorded decision")
    workflow.require(con, decision["verification_id"], workflow.DRAFT_PENDING)
    try:
        if not workflow.can_approve(decision["run_status"], decision["recommendation"]):
            raise reports.ReportError(VERIFICATION_INELIGIBLE)
        if not store.evidence_is_reliable(decision):
            raise reports.ReportError(store.EVIDENCE_BLOCKED)
        output_ref = reports.create_draft(con, db_path, decision, action)
    except reports.ReportError as exc:
        _record_attempt(con, decision, action, actor, "FAILED", str(exc), None)
    else:
        _record_attempt(con, decision, action, actor, "DONE", None, output_ref)


def _record_attempt(con, decision, action, actor, status, error, output_ref):
    store.record_action_outcome(con, action["id"], status, error=error, output_ref=output_ref)
    verification_id = decision["verification_id"]
    kind = action["action_type"]
    transition = {}
    if status == "DONE" and kind == "AUTHORIZE_PAYMENT":
        transition = dict(previous_status=workflow.AUTHORIZATION_PENDING, new_status=workflow.RESOLVED,
                          reason="Unique local payment authorization recorded")
    elif status == "DONE" and decision["decision"] == Decision.REJECTED:
        open_revision = con.execute(
            """SELECT 1 FROM report_revision_requests q JOIN report_versions r
               ON r.report_id = q.report_id AND r.version = q.parent_version
               WHERE r.verification_id = ? AND q.published_proposal_id IS NULL""", (verification_id,),
        ).fetchone()
        if open_revision is None and workflow.rejection_actions_done(con, verification_id):
            transition = dict(previous_status=workflow.DRAFT_PENDING, new_status=workflow.AWAITING_APPROVAL,
                              reason="Payment block and initial report draft completed")
    workflow.record_event(
        con, verification_id=verification_id, action_id=action["id"], event_type="ACTION_OUTCOME",
        actor=actor, role=decision["role"], timestamp=store._now(), outcome=status, error=error,
        output_ref=output_ref, operation_ref=f"actions:{action['id']}:{action['attempt_count'] + 1}",
        **transition,
    )
