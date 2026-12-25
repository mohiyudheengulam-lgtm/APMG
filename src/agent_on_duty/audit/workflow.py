"""Workstation workflow state and its SQLite migration."""

import sqlite3

PENDING = "PENDING_MANAGER_REVIEW"
AUTHORIZATION_PENDING = "PAYMENT_AUTHORIZATION_PENDING"
RESOLVED = "RESOLVED"
DRAFT_PENDING = "REPORT_DRAFT_PENDING"
AWAITING_APPROVAL = "REPORT_AWAITING_APPROVAL"
AWAITING_DISPATCH = "REPORT_APPROVED_AWAITING_DISPATCH"
CORRECTED_INVOICE = "AWAITING_CORRECTED_INVOICE"
INTERNAL_REVIEW = "INTERNAL_REVIEW"

DECISION_STATUS = {
    "APPROVED": AUTHORIZATION_PENDING,
    "REJECTED": DRAFT_PENDING,
    "OVERRIDDEN": INTERNAL_REVIEW,
}

# Each transition is stored on the event for the operation that caused it.
EDGES = {
    "DECISION_RECORDED": [(PENDING, status) for status in DECISION_STATUS.values()],
    "ACTION_OUTCOME": [(AUTHORIZATION_PENDING, RESOLVED), (DRAFT_PENDING, AWAITING_APPROVAL)],
    "REPORT_APPROVED": [(AWAITING_APPROVAL, AWAITING_DISPATCH)],
    "REPORT_REVISION_REQUESTED": [(AWAITING_APPROVAL, DRAFT_PENDING), (AWAITING_DISPATCH, DRAFT_PENDING)],
    "REPORT_REVISION_PUBLISHED": [(DRAFT_PENDING, AWAITING_APPROVAL)],
    "SUPPLIER_DISPATCH_CONFIRMED": [(AWAITING_DISPATCH, CORRECTED_INVOICE)],
    "SUPPLIER_SMTP_ACCEPTED": [(AWAITING_DISPATCH, CORRECTED_INVOICE)],
}
STATUSES = sorted({status for edges in EDGES.values() for edge in edges for status in edge})
EVENT_COLUMNS = ("previous_status", "new_status", "reason", "operation_ref")
REVIEWABLE_RUN_STATUSES = ("finished", "error", "step_limit")
_REVIEWABLE_SQL = ", ".join(repr(status) for status in REVIEWABLE_RUN_STATUSES)


def can_approve(run_status, recommendation):
    return run_status == "finished" and bool(recommendation)

_REJECTION_ACTIONS = """SELECT 1 FROM actions b JOIN payment_ledger l ON l.action_id = b.id
    JOIN actions d ON d.verification_id = b.verification_id
    JOIN report_versions r ON r.action_id = d.id AND r.version = 1
    WHERE b.verification_id = {verification} AND b.action_type = 'BLOCK_PAYMENT' AND b.status = 'DONE'
      AND l.verification_id = b.verification_id AND l.outcome = 'PAYMENT_BLOCKED'
      AND d.action_type = 'DRAFT_DISCREPANCY_REPORT' AND d.status = 'DONE'
      AND d.output_ref = r.output_ref"""

_AUTHORIZED = """SELECT 1 FROM payment_ledger l JOIN actions a ON a.id = l.action_id
    WHERE l.verification_id = {verification} AND l.outcome = 'PAYMENT_AUTHORIZED'
      AND a.verification_id = l.verification_id AND a.action_type = 'AUTHORIZE_PAYMENT'
      AND a.status = 'DONE'"""


def status(con, verification_id):
    return con.execute("SELECT workflow_status FROM verifications WHERE id = ?", (verification_id,)).fetchone()[0]


def require(con, verification_id, *allowed):
    current = status(con, verification_id)
    if current not in allowed:
        raise ValueError(f"Operation is unavailable in workflow status {current or 'unassigned'}.")
    return current


def rejection_actions_done(con, verification_id):
    query = _REJECTION_ACTIONS.format(verification="?")
    return con.execute(query, (verification_id,)).fetchone() is not None



def record_event(con, *, verification_id, action_id, event_type, actor, role, timestamp,
                 outcome="DONE", error=None, output_ref=None, previous_status=None,
                 new_status=None, reason=None, operation_ref=None):
    inserted = con.execute(
        """INSERT INTO workflow_events (
               verification_id, action_id, event_type, attempt, actor, role, created_at, outcome,
               error, output_ref, previous_status, new_status, reason, operation_ref
           ) VALUES (?, ?, ?, (SELECT coalesce(max(attempt), 0) + 1 FROM workflow_events WHERE action_id = ?),
                     ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (verification_id, action_id, event_type, action_id, actor, role, timestamp,
         outcome, error, output_ref, previous_status, new_status, reason, operation_ref),
    )
    if inserted.rowcount != 1:
        raise sqlite3.IntegrityError("workflow event was not recorded")


_EDGE_SQL = " OR ".join(
    f"(NEW.event_type = '{event}' AND NEW.previous_status = '{old}' AND NEW.new_status = '{new}')"
    for event, edges in EDGES.items() for old, new in edges
)

_GUARDS = (
    f"""CREATE TRIGGER workflow_event_requires_transition
    BEFORE INSERT ON workflow_events
    WHEN (NEW.event_type IN ('DECISION_RECORDED', 'REPORT_APPROVED', 'REPORT_REVISION_REQUESTED',
                             'REPORT_REVISION_PUBLISHED', 'SUPPLIER_DISPATCH_CONFIRMED', 'SUPPLIER_SMTP_ACCEPTED')
          OR NEW.previous_status IS NOT NULL OR NEW.new_status IS NOT NULL)
     AND (
         NEW.previous_status IS NULL OR NEW.new_status IS NULL OR NOT ({_EDGE_SQL})
         OR NEW.outcome != 'DONE' OR NEW.error IS NOT NULL OR trim(NEW.actor) = ''
         OR coalesce(trim(NEW.reason), '') = '' OR coalesce(trim(NEW.operation_ref), '') = ''
         OR NOT EXISTS (SELECT 1 FROM verifications v JOIN actions a ON a.verification_id = v.id
             WHERE v.id = NEW.verification_id AND v.workflow_status = NEW.previous_status
               AND a.id = NEW.action_id)
     )
    BEGIN SELECT RAISE(ABORT, 'invalid workflow transition'); END""",
    """CREATE TRIGGER workflow_event_no_overwrite
    BEFORE INSERT ON workflow_events
    WHEN EXISTS (SELECT 1 FROM workflow_events e WHERE e.rowid = NEW.rowid
        OR (NEW.new_status IS NOT NULL AND e.new_status IS NOT NULL
            AND e.verification_id = NEW.verification_id AND e.event_type = NEW.event_type
            AND e.operation_ref = NEW.operation_ref))
    BEGIN SELECT RAISE(ABORT, 'workflow event already recorded'); END""",
    """CREATE TRIGGER verification_workflow_requires_event
    BEFORE UPDATE OF workflow_status ON verifications
    WHEN NEW.workflow_status IS NOT OLD.workflow_status
      AND NOT EXISTS (
          SELECT 1 FROM workflow_events e WHERE e.rowid = (
              SELECT max(rowid) FROM workflow_events
              WHERE verification_id = OLD.id AND new_status IS NOT NULL
          ) AND e.previous_status IS OLD.workflow_status AND e.new_status IS NEW.workflow_status
      )
    BEGIN SELECT RAISE(ABORT, 'workflow status requires a transition event'); END""",
    """CREATE TRIGGER workflow_event_updates_status
    AFTER INSERT ON workflow_events WHEN NEW.new_status IS NOT NULL
    BEGIN
        UPDATE verifications SET workflow_status = NEW.new_status WHERE id = NEW.verification_id;
        SELECT CASE WHEN NOT EXISTS (
            SELECT 1 FROM verifications WHERE id = NEW.verification_id AND workflow_status = NEW.new_status
        ) THEN RAISE(ABORT, 'workflow status was not recorded') END;
    END""",
    f"""CREATE TRIGGER verification_workflow_starts_pending
    BEFORE INSERT ON verifications WHEN NEW.workflow_status IS NOT NULL
      AND (NEW.workflow_status != '{PENDING}' OR NEW.run_status NOT IN ({_REVIEWABLE_SQL}))
    BEGIN SELECT RAISE(ABORT, 'workflow requires a saved verification pending review'); END""",
    """CREATE UNIQUE INDEX workflow_transition_operation
       ON workflow_events (verification_id, event_type, operation_ref) WHERE new_status IS NOT NULL""",
)


# Cross-check the transition event against the durable operation on the same connection.
_OPERATION_GUARD = f"""CREATE TRIGGER workflow_transition_requires_operation
BEFORE INSERT ON workflow_events WHEN NEW.new_status IS NOT NULL AND NOT (
    (NEW.event_type = 'DECISION_RECORDED' AND EXISTS (
        SELECT 1 FROM decisions d JOIN workflow_signoffs s ON s.verification_id = d.verification_id
        JOIN verifications v ON v.id = d.verification_id
        WHERE d.verification_id = NEW.verification_id AND v.review_state = 'REVIEWED'
          AND d.reviewer = NEW.actor AND s.role = NEW.role AND d.timestamp = NEW.created_at
          AND NEW.operation_ref = 'decisions:' || d.verification_id
          AND v.run_status IN ({_REVIEWABLE_SQL})
          AND (v.run_status = 'finished' OR coalesce(trim(d.override_reason), '') <> '')
          AND NEW.new_status = CASE
              WHEN d.decision = 'APPROVED' AND v.run_status = 'finished'
                   AND coalesce(v.recommendation, '') <> '' THEN '{AUTHORIZATION_PENDING}'
              WHEN d.decision = 'REJECTED' AND EXISTS (
                   SELECT 1 FROM actions a WHERE a.verification_id = v.id
                   AND a.action_type = 'DRAFT_DISCREPANCY_REPORT'
              ) THEN CASE WHEN v.run_status = 'finished' THEN '{DRAFT_PENDING}' END
              WHEN d.decision IN ('REJECTED', 'OVERRIDDEN') THEN '{INTERNAL_REVIEW}' END
    ))
    OR (NEW.event_type = 'ACTION_OUTCOME' AND EXISTS (
        SELECT 1 FROM actions a WHERE a.id = NEW.action_id AND a.status = 'DONE'
          AND NEW.operation_ref = 'actions:' || a.id || ':' || a.attempt_count
          AND ((NEW.new_status = '{RESOLVED}' AND a.action_type = 'AUTHORIZE_PAYMENT'
                AND EXISTS ({_AUTHORIZED.format(verification="NEW.verification_id")} AND l.action_id = a.id))
            OR (NEW.new_status = '{AWAITING_APPROVAL}' AND a.action_type IN ('BLOCK_PAYMENT', 'DRAFT_DISCREPANCY_REPORT')
                AND EXISTS ({_REJECTION_ACTIONS.format(verification="NEW.verification_id")})))
    ))
    OR (NEW.event_type = 'REPORT_APPROVED' AND EXISTS (
        SELECT 1 FROM current_report_versions r JOIN report_approvals p
          ON p.report_id = r.report_id AND p.version = r.version AND p.sha256 = r.sha256
        WHERE r.action_id = NEW.action_id AND r.verification_id = NEW.verification_id
          AND r.output_ref = NEW.output_ref AND p.reviewer = NEW.actor AND p.role = NEW.role
          AND p.approved_at = NEW.created_at
          AND NEW.operation_ref = 'report_approvals:' || p.report_id || ':' || p.version
    ))
    OR (NEW.event_type IN ('REPORT_REVISION_REQUESTED', 'REPORT_REVISION_PUBLISHED') AND EXISTS (
        SELECT 1 FROM report_revision_requests q JOIN current_report_versions r ON r.report_id = q.report_id
        WHERE r.action_id = NEW.action_id AND r.verification_id = NEW.verification_id
          AND r.output_ref = NEW.output_ref
          AND NEW.operation_ref = 'report_revision_requests:' || q.report_id || ':' || q.parent_version
          AND ((NEW.event_type = 'REPORT_REVISION_REQUESTED' AND r.version = q.parent_version
                AND q.published_proposal_id IS NULL AND q.requested_by = NEW.actor
                AND q.requested_at = NEW.created_at AND q.reason = NEW.reason)
            OR (NEW.event_type = 'REPORT_REVISION_PUBLISHED' AND r.version = q.parent_version + 1
                AND q.published_proposal_id IS NOT NULL AND q.published_by = NEW.actor
                AND q.published_at = NEW.created_at
                AND EXISTS ({_REJECTION_ACTIONS.format(verification="NEW.verification_id")})))
    ))
    OR (NEW.event_type = 'SUPPLIER_DISPATCH_CONFIRMED' AND EXISTS (
        SELECT 1 FROM supplier_communications c JOIN current_report_versions r
          ON r.report_id = c.report_id AND r.version = c.version AND r.sha256 = c.report_sha256
        WHERE r.action_id = NEW.action_id AND c.verification_id = NEW.verification_id
          AND c.event_type = NEW.event_type AND c.output_ref = NEW.output_ref
          AND c.reviewer = NEW.actor AND c.role = NEW.role AND c.created_at = NEW.created_at
          AND NEW.operation_ref = 'supplier_communications:' || c.report_id || ':' || c.version || ':' || c.event_type
    ))
    OR (NEW.event_type = 'SUPPLIER_SMTP_ACCEPTED' AND EXISTS (
        SELECT 1 FROM smtp_transmissions t JOIN current_report_versions r
          ON r.report_id=t.report_id AND r.version=t.version AND r.sha256=t.report_sha256
        WHERE t.verification_id=NEW.verification_id AND t.status='ACCEPTED'
          AND t.reviewer=NEW.actor AND r.action_id=NEW.action_id AND r.output_ref=NEW.output_ref
          AND NEW.operation_ref='smtp_transmissions:' || t.verification_id || ':' || t.message_id
    ))
)
BEGIN SELECT RAISE(ABORT, 'workflow transition requires its durable operation'); END"""


APPROVAL_EVENT = f"""
CREATE TRIGGER IF NOT EXISTS report_approval_records_event
AFTER INSERT ON report_approvals
BEGIN
    INSERT INTO workflow_events (
        verification_id, action_id, event_type, attempt, actor, role, created_at, outcome, output_ref,
        previous_status, new_status, reason, operation_ref
    )
    SELECT r.verification_id, r.action_id, 'REPORT_APPROVED',
           coalesce((SELECT max(e.attempt) FROM workflow_events e WHERE e.action_id = r.action_id), 0) + 1,
           NEW.reviewer, NEW.role, NEW.approved_at, 'DONE', r.output_ref,
           '{AWAITING_APPROVAL}', '{AWAITING_DISPATCH}', 'Manager approved the current report version and hash',
           'report_approvals:' || NEW.report_id || ':' || NEW.version
    FROM report_versions r WHERE r.report_id = NEW.report_id AND r.version = NEW.version;
    SELECT CASE WHEN changes() != 1 THEN RAISE(ABORT, 'report approval event was not recorded') END;
END;
"""

COMMUNICATION_EVENT = f"""
CREATE TRIGGER IF NOT EXISTS supplier_communication_records_event
AFTER INSERT ON supplier_communications
BEGIN
    INSERT INTO workflow_events (
        verification_id, action_id, event_type, attempt, actor, role, created_at, outcome, output_ref,
        previous_status, new_status, reason, operation_ref
    )
    SELECT r.verification_id, r.action_id, NEW.event_type,
           coalesce((SELECT max(e.attempt) FROM workflow_events e WHERE e.action_id = r.action_id), 0) + 1,
           NEW.reviewer, NEW.role, NEW.created_at, 'DONE', coalesce(NEW.output_ref, r.output_ref),
           CASE WHEN NEW.event_type = 'SUPPLIER_DISPATCH_CONFIRMED' THEN '{AWAITING_DISPATCH}' END,
           CASE WHEN NEW.event_type = 'SUPPLIER_DISPATCH_CONFIRMED' THEN '{CORRECTED_INVOICE}' END,
           CASE WHEN NEW.event_type = 'SUPPLIER_DISPATCH_CONFIRMED' THEN 'Human confirmed actual dispatch' END,
           'supplier_communications:' || NEW.report_id || ':' || NEW.version || ':' || NEW.event_type
    FROM report_versions r WHERE r.report_id = NEW.report_id AND r.version = NEW.version;
    SELECT CASE WHEN changes() != 1 THEN RAISE(ABORT, 'supplier communication event was not recorded') END;
END;
"""


def installed(con):
    return any(row["name"] == "workflow_status" for row in con.execute("PRAGMA table_info(verifications)"))


_SEED_PENDING = f"""UPDATE verifications SET workflow_status = ?
    WHERE workflow_status IS NULL AND run_status IN ({_REVIEWABLE_SQL})
      AND review_state = 'PENDING_REVIEW'
      AND NOT EXISTS (SELECT 1 FROM decisions d WHERE d.verification_id = verifications.id)"""


def upgrade_decision_policy(con):
    """Make undecided legacy rows reviewable and update transition guards atomically."""
    query = "SELECT sql FROM sqlite_master WHERE name = 'verification_workflow_starts_pending'"
    if "'step_limit'" in con.execute(query).fetchone()[0]:
        return
    with con:
        con.execute("BEGIN IMMEDIATE")
        if "'step_limit'" in con.execute(query).fetchone()[0]:
            return
        names = ("verification_workflow_requires_event", "verification_workflow_starts_pending",
                 "workflow_transition_requires_operation")
        for name in names:
            con.execute(f"DROP TRIGGER {name}")
        con.execute(_SEED_PENDING, (PENDING,))
        for definition in (*_GUARDS, _OPERATION_GUARD):
            if definition.split()[2] in names:
                con.execute(definition)


def migrate(con):
    """Seed status from durable evidence only. Existing history is left as written."""
    if installed(con):
        return
    with con:
        con.execute("BEGIN IMMEDIATE")
        if installed(con):
            return
        con.execute(f"ALTER TABLE verifications ADD COLUMN workflow_status TEXT "
                    f"CHECK (workflow_status IN ({', '.join(repr(value) for value in STATUSES)}))")
        for column in EVENT_COLUMNS:
            con.execute(f"ALTER TABLE workflow_events ADD COLUMN {column} TEXT")
        con.execute(
            _SEED_PENDING, (PENDING,),
        )
        _seed_decided(con)
        for name, table, definition in (
            ("report_approval_records_event", "report_approvals", APPROVAL_EVENT),
            ("supplier_communication_records_event", "supplier_communications", COMMUNICATION_EVENT),
        ):
            if con.execute("SELECT 1 FROM sqlite_master WHERE name = ? AND type = 'table'", (table,)).fetchone():
                con.execute(f"DROP TRIGGER IF EXISTS {name}")
                con.execute(definition)
        for statement in (*_GUARDS, _OPERATION_GUARD):
            con.execute(statement)


def _seed_decided(con):
    signoffs = con.execute(
        """SELECT d.verification_id, d.decision FROM decisions d
           JOIN workflow_signoffs s ON s.verification_id = d.verification_id
           JOIN verifications v ON v.id = d.verification_id
           WHERE s.role = 'manager' AND trim(d.reviewer) <> '' AND v.review_state = 'REVIEWED'
             AND v.run_status = 'finished' AND coalesce(v.recommendation, '') <> ''"""
    )
    for vid, decision in signoffs:
        state = DECISION_STATUS[decision]
        if decision == "APPROVED" and con.execute(
            _AUTHORIZED.format(verification="?"), (vid,),
        ).fetchone():
            state = RESOLVED
        if decision == "REJECTED":
            state = _rejection_status(con, vid)
        con.execute("UPDATE verifications SET workflow_status = ? WHERE id = ?", (state, vid))


def _rejection_status(con, vid):
    if not rejection_actions_done(con, vid):
        return DRAFT_PENDING
    # Older approvals could be recorded before the payment block. An approval counts
    # here only once both rejection actions have durably succeeded.
    report = con.execute(
        "SELECT * FROM current_report_versions WHERE verification_id = ?", (vid,),
    ).fetchone()
    if report is None:
        return DRAFT_PENDING
    report_key = (report["report_id"], report["version"])
    if con.execute(
        "SELECT 1 FROM report_revision_requests WHERE report_id = ? AND parent_version = ? "
        "AND published_proposal_id IS NULL", report_key,
    ).fetchone():
        return DRAFT_PENDING
    if not con.execute(
        "SELECT 1 FROM report_approvals WHERE report_id = ? AND version = ? AND sha256 = ?",
        (*report_key, report["sha256"]),
    ).fetchone():
        return AWAITING_APPROVAL
    if con.execute(
        """SELECT 1 FROM supplier_communications
           WHERE report_id = ? AND version = ? AND report_sha256 = ? AND verification_id = ?
             AND event_type = 'SUPPLIER_DISPATCH_CONFIRMED'""",
        (*report_key, report["sha256"], vid),
    ).fetchone():
        return CORRECTED_INVOICE
    return AWAITING_DISPATCH
