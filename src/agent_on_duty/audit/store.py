"""Local action and audit engine + HITL gate (Exposé §4, §5.4, §5.5).

- RecommendationWriter: the only handle the agent pipeline gets. It can store a recommendation as
  PENDING_REVIEW and write the JSON audit record. It has no method that writes a decision.
- approve(): the manager approval function, the only writer of final decisions.
- SQLite triggers enforce the same rule at the database level: a verification can only be inserted as
  PENDING_REVIEW, and it can only become REVIEWED once a decision row exists.
"""

import json
import os
import re
import sqlite3
import tempfile
import uuid
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path, PureWindowsPath
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_on_duty.agent.react import MAX_STEPS, MODEL, RUN_OPTIONS, THINK, AgentRun, RunStatus
from agent_on_duty.audit import workflow
from agent_on_duty.evidence import EvidenceVerdict, read_verdict
from agent_on_duty.paths import RESULTS
from agent_on_duty.schemas import Decision, ManagerDecision, Recommendation, ReviewState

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
BEGIN IMMEDIATE;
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


WORKFLOW_EVENT_COLUMNS = """
    verification_id TEXT NOT NULL REFERENCES verifications(id),
    action_id TEXT NOT NULL REFERENCES actions(id),
    event_type TEXT NOT NULL,
    attempt INTEGER NOT NULL CHECK (attempt > 0),
    actor TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role = 'manager' OR (
        role = 'procurement' AND event_type IN
        ('SUPPLIER_RECIPIENT_CONFIRMED', 'SUPPLIER_EMAIL_DRAFT_EXPORTED', 'SUPPLIER_DISPATCH_CONFIRMED')
    )),
    created_at TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('DONE', 'FAILED')),
    error TEXT,
    output_ref TEXT,
    PRIMARY KEY (action_id, attempt)
"""

AUDIT_SYNC_SCHEMA = """CREATE TABLE IF NOT EXISTS decision_audit_sync_pending (
  verification_id TEXT PRIMARY KEY REFERENCES decisions(verification_id)
)"""

WORKFLOW_SCHEMA = """
BEGIN IMMEDIATE;
""" + AUDIT_SYNC_SCHEMA + """;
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
CREATE TABLE IF NOT EXISTS workflow_events (""" + WORKFLOW_EVENT_COLUMNS + """);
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
CREATE TABLE IF NOT EXISTS report_versions (
    report_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (typeof(version) = 'integer' AND version > 0),
    action_id TEXT NOT NULL REFERENCES actions(id),
    verification_id TEXT NOT NULL REFERENCES verifications(id) REFERENCES decisions(verification_id),
    output_ref TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL CHECK (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
    decision TEXT NOT NULL CHECK (decision = 'REJECTED'),
    decision_reviewer TEXT NOT NULL,
    decision_role TEXT NOT NULL CHECK (decision_role = 'manager'),
    decision_timestamp TEXT NOT NULL,
    PRIMARY KEY (report_id, version),
    UNIQUE (verification_id, version),
    UNIQUE (action_id, version)
);
CREATE TRIGGER IF NOT EXISTS report_version_requires_rejection
BEFORE INSERT ON report_versions
WHEN NOT EXISTS (
    SELECT 1 FROM actions a JOIN decisions d ON d.verification_id = a.verification_id
    JOIN workflow_signoffs s ON s.verification_id = a.verification_id
    WHERE a.id = NEW.action_id AND a.verification_id = NEW.verification_id
      AND a.action_type = 'DRAFT_DISCREPANCY_REPORT' AND d.decision = NEW.decision
      AND d.reviewer = NEW.decision_reviewer AND d.timestamp = NEW.decision_timestamp
      AND s.role = NEW.decision_role
)
BEGIN SELECT RAISE(ABORT, 'report version requires a matching rejection action'); END;
CREATE TRIGGER IF NOT EXISTS report_versions_no_update
BEFORE UPDATE ON report_versions
BEGIN SELECT RAISE(ABORT, 'report versions are immutable'); END;
CREATE TRIGGER IF NOT EXISTS report_versions_no_delete
BEFORE DELETE ON report_versions
BEGIN SELECT RAISE(ABORT, 'report versions are immutable'); END;
CREATE TRIGGER IF NOT EXISTS report_versions_no_replace
BEFORE INSERT ON report_versions
WHEN EXISTS (
    SELECT 1 FROM report_versions r
    WHERE (r.version = NEW.version AND (r.verification_id = NEW.verification_id
        OR r.action_id = NEW.action_id OR r.report_id = NEW.report_id))
        OR r.output_ref = NEW.output_ref
)
BEGIN SELECT RAISE(ABORT, 'report version already recorded'); END;
CREATE TRIGGER IF NOT EXISTS action_with_report_cannot_be_deleted
BEFORE DELETE ON actions
WHEN EXISTS (SELECT 1 FROM report_versions WHERE action_id = OLD.id)
BEGIN SELECT RAISE(ABORT, 'action has a recorded report version'); END;
CREATE TRIGGER IF NOT EXISTS report_recommendation_is_immutable
BEFORE UPDATE OF package_id, recommendation_json, recommendation ON verifications
WHEN (NEW.package_id IS NOT OLD.package_id OR NEW.recommendation_json IS NOT OLD.recommendation_json
      OR NEW.recommendation IS NOT OLD.recommendation)
  AND EXISTS (SELECT 1 FROM actions WHERE verification_id = OLD.id AND action_type = 'DRAFT_DISCREPANCY_REPORT')
BEGIN SELECT RAISE(ABORT, 'report recommendation is immutable'); END;
CREATE VIEW IF NOT EXISTS current_report_versions AS
SELECT r.*, a.output_ref AS draft_ref
FROM report_versions r
JOIN actions a ON a.id = r.action_id AND a.verification_id = r.verification_id
JOIN verifications v ON v.id = r.verification_id
JOIN decisions d ON d.verification_id = r.verification_id
JOIN workflow_signoffs s ON s.verification_id = r.verification_id
WHERE a.action_type = 'DRAFT_DISCREPANCY_REPORT' AND a.status = 'DONE'
  AND v.run_status = 'finished' AND v.review_state = 'REVIEWED'
  AND d.decision = r.decision AND d.reviewer = r.decision_reviewer
  AND d.timestamp = r.decision_timestamp AND s.role = r.decision_role
  AND NOT EXISTS (
      SELECT 1 FROM report_versions newer
      WHERE newer.verification_id = r.verification_id AND newer.version > r.version
  );
CREATE TABLE IF NOT EXISTS report_approvals (
    report_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    reviewer TEXT NOT NULL CHECK (length(trim(reviewer, char(9, 10, 11, 12, 13, 32))) > 0),
    role TEXT NOT NULL CHECK (role = 'manager'),
    approved_at TEXT NOT NULL CHECK (datetime(approved_at) IS NOT NULL),
    PRIMARY KEY (report_id, version),
    FOREIGN KEY (report_id, version) REFERENCES report_versions(report_id, version)
);
CREATE TRIGGER IF NOT EXISTS report_approval_requires_current_version
BEFORE INSERT ON report_approvals
WHEN NOT EXISTS (
    SELECT 1 FROM current_report_versions r
    WHERE r.report_id = NEW.report_id AND r.version = NEW.version AND r.sha256 = NEW.sha256
)
BEGIN SELECT RAISE(ABORT, 'approval requires the current report version and hash'); END;
CREATE TRIGGER IF NOT EXISTS report_approvals_no_update
BEFORE UPDATE ON report_approvals
BEGIN SELECT RAISE(ABORT, 'report approvals are immutable'); END;
CREATE TRIGGER IF NOT EXISTS report_approvals_no_delete
BEFORE DELETE ON report_approvals
BEGIN SELECT RAISE(ABORT, 'report approvals are immutable'); END;
CREATE TRIGGER IF NOT EXISTS report_approvals_no_replace
BEFORE INSERT ON report_approvals
WHEN EXISTS (
    SELECT 1 FROM report_approvals a WHERE a.report_id = NEW.report_id AND a.version = NEW.version
)
BEGIN SELECT RAISE(ABORT, 'report version already approved'); END;
CREATE TRIGGER IF NOT EXISTS report_approval_event_requires_approval
BEFORE INSERT ON workflow_events
WHEN NEW.event_type = 'REPORT_APPROVED' AND (
    NEW.outcome IS NOT 'DONE' OR NEW.error IS NOT NULL
    OR EXISTS (
        SELECT 1 FROM workflow_events e
        WHERE e.event_type = 'REPORT_APPROVED' AND e.output_ref = NEW.output_ref
    )
    OR NOT EXISTS (
        SELECT 1 FROM report_approvals p
        JOIN report_versions r ON r.report_id = p.report_id AND r.version = p.version
        WHERE r.action_id = NEW.action_id AND r.verification_id = NEW.verification_id
          AND r.output_ref = NEW.output_ref AND p.reviewer = NEW.actor AND p.role = NEW.role
          AND p.approved_at = NEW.created_at
    )
)
BEGIN SELECT RAISE(ABORT, 'approval event requires a matching, unaudited approval'); END;
""" + workflow.APPROVAL_EVENT + """
CREATE TABLE IF NOT EXISTS report_revision_requests (
    report_id TEXT NOT NULL,
    parent_version INTEGER NOT NULL,
    reason TEXT NOT NULL CHECK (length(trim(reason)) > 0),
    requested_by TEXT NOT NULL CHECK (length(trim(requested_by)) > 0),
    requested_at TEXT NOT NULL,
    published_proposal_id INTEGER,
    published_by TEXT,
    published_at TEXT,
    PRIMARY KEY (report_id, parent_version),
    FOREIGN KEY (report_id, parent_version) REFERENCES report_versions(report_id, version),
    CHECK ((published_proposal_id IS NULL AND published_by IS NULL AND published_at IS NULL)
           OR (published_proposal_id IS NOT NULL AND published_by IS NOT NULL
               AND length(trim(published_by)) > 0 AND published_at IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS report_revision_proposals (
    id INTEGER PRIMARY KEY,
    report_id TEXT NOT NULL,
    parent_version INTEGER NOT NULL,
    editor TEXT NOT NULL CHECK (length(trim(editor)) > 0),
    role TEXT NOT NULL CHECK (role IN ('manager', 'procurement')),
    prepared_at TEXT NOT NULL,
    changes_json TEXT NOT NULL CHECK (json_valid(changes_json)),
    FOREIGN KEY (report_id, parent_version) REFERENCES report_revision_requests(report_id, parent_version)
);
CREATE INDEX IF NOT EXISTS report_revision_proposals_by_request
ON report_revision_proposals (report_id, parent_version, id);
CREATE TRIGGER IF NOT EXISTS report_revision_request_requires_current
BEFORE INSERT ON report_revision_requests
WHEN NEW.published_proposal_id IS NOT NULL OR EXISTS (
    SELECT 1 FROM report_revision_requests q
    WHERE q.report_id = NEW.report_id AND q.parent_version = NEW.parent_version
) OR NOT EXISTS (
    SELECT 1 FROM current_report_versions r
    WHERE r.report_id = NEW.report_id AND r.version = NEW.parent_version
      AND NOT EXISTS (SELECT 1 FROM workflow_events e WHERE e.verification_id = r.verification_id
                      AND e.event_type = 'SUPPLIER_DISPATCH_CONFIRMED' AND e.outcome = 'DONE')
)
BEGIN SELECT RAISE(ABORT, 'revision request requires a current undispatched report'); END;
CREATE TRIGGER IF NOT EXISTS report_revision_request_publish_only
BEFORE UPDATE ON report_revision_requests
WHEN OLD.published_proposal_id IS NOT NULL OR NEW.report_id IS NOT OLD.report_id
  OR NEW.parent_version IS NOT OLD.parent_version OR NEW.reason IS NOT OLD.reason
  OR NEW.requested_by IS NOT OLD.requested_by OR NEW.requested_at IS NOT OLD.requested_at
  OR NEW.published_proposal_id IS NULL OR NOT EXISTS (
      SELECT 1 FROM report_revision_proposals p
      JOIN current_report_versions r ON r.report_id = p.report_id AND r.version = p.parent_version + 1
      WHERE p.id = NEW.published_proposal_id AND p.report_id = OLD.report_id
        AND p.parent_version = OLD.parent_version
        AND p.id = (SELECT max(latest.id) FROM report_revision_proposals latest
                    WHERE latest.report_id = p.report_id AND latest.parent_version = p.parent_version)
        AND NOT EXISTS (SELECT 1 FROM workflow_events e WHERE e.verification_id = r.verification_id
                        AND e.event_type = 'SUPPLIER_DISPATCH_CONFIRMED' AND e.outcome = 'DONE')
  )
BEGIN SELECT RAISE(ABORT, 'revision request can only be finalized with its published proposal'); END;
CREATE TRIGGER IF NOT EXISTS report_revision_requests_no_delete
BEFORE DELETE ON report_revision_requests
BEGIN SELECT RAISE(ABORT, 'revision requests are retained'); END;
CREATE TRIGGER IF NOT EXISTS report_revision_proposal_requires_request
BEFORE INSERT ON report_revision_proposals
WHEN EXISTS (SELECT 1 FROM report_revision_proposals p WHERE p.id = NEW.id) OR NOT EXISTS (
    SELECT 1 FROM report_revision_requests q JOIN current_report_versions r
      ON r.report_id = q.report_id AND r.version = q.parent_version
    WHERE q.report_id = NEW.report_id AND q.parent_version = NEW.parent_version AND q.published_proposal_id IS NULL
      AND NOT EXISTS (SELECT 1 FROM workflow_events e WHERE e.verification_id = r.verification_id
                      AND e.event_type = 'SUPPLIER_DISPATCH_CONFIRMED' AND e.outcome = 'DONE')
)
BEGIN SELECT RAISE(ABORT, 'revision proposal requires an open request on the current undispatched report'); END;
CREATE TRIGGER IF NOT EXISTS report_revision_proposals_no_update
BEFORE UPDATE ON report_revision_proposals
BEGIN SELECT RAISE(ABORT, 'revision proposals are immutable'); END;
CREATE TRIGGER IF NOT EXISTS report_revision_proposals_no_delete
BEFORE DELETE ON report_revision_proposals
BEGIN SELECT RAISE(ABORT, 'revision proposals are immutable'); END;
CREATE TRIGGER IF NOT EXISTS report_approval_blocks_pending_revision
BEFORE INSERT ON report_approvals
WHEN EXISTS (SELECT 1 FROM report_revision_requests q WHERE q.report_id = NEW.report_id
             AND q.parent_version = NEW.version AND q.published_proposal_id IS NULL)
BEGIN SELECT RAISE(ABORT, 'report has a pending revision'); END;
CREATE TABLE IF NOT EXISTS supplier_communications (
    report_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    report_sha256 TEXT NOT NULL,
    verification_id TEXT NOT NULL REFERENCES verifications(id),
    event_type TEXT NOT NULL CHECK (event_type IN
        ('SUPPLIER_RECIPIENT_CONFIRMED', 'SUPPLIER_EMAIL_DRAFT_EXPORTED', 'SUPPLIER_DISPATCH_CONFIRMED')),
    recipient TEXT NOT NULL CHECK (length(trim(recipient)) > 0),
    reviewer TEXT NOT NULL CHECK (length(trim(reviewer, char(9, 10, 11, 12, 13, 32))) > 0),
    role TEXT NOT NULL CHECK (role IN ('manager', 'procurement')),
    created_at TEXT NOT NULL CHECK (datetime(created_at) IS NOT NULL),
    output_ref TEXT,
    export_sha256 TEXT CHECK (length(export_sha256) = 64 AND export_sha256 NOT GLOB '*[^0-9a-f]*'),
    dispatch_reference TEXT,
    PRIMARY KEY (report_id, version, event_type),
    FOREIGN KEY (report_id, version) REFERENCES report_versions(report_id, version),
    CHECK ((event_type = 'SUPPLIER_RECIPIENT_CONFIRMED' AND output_ref IS NULL AND export_sha256 IS NULL)
           OR (event_type != 'SUPPLIER_RECIPIENT_CONFIRMED' AND output_ref IS NOT NULL AND export_sha256 IS NOT NULL)),
    CHECK (event_type = 'SUPPLIER_DISPATCH_CONFIRMED' OR dispatch_reference IS NULL)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_supplier_dispatch_per_verification
ON supplier_communications (verification_id) WHERE event_type = 'SUPPLIER_DISPATCH_CONFIRMED';
CREATE TRIGGER IF NOT EXISTS supplier_communication_requires_current_approval
BEFORE INSERT ON supplier_communications
WHEN NOT EXISTS (
    SELECT 1 FROM current_report_versions r JOIN report_approvals a
      ON a.report_id = r.report_id AND a.version = r.version AND a.sha256 = r.sha256
    WHERE r.report_id = NEW.report_id AND r.version = NEW.version
      AND r.sha256 = NEW.report_sha256 AND r.verification_id = NEW.verification_id
      AND EXISTS (SELECT 1 FROM payment_ledger l WHERE l.verification_id = r.verification_id
                  AND l.outcome = 'PAYMENT_BLOCKED')
      AND NOT EXISTS (SELECT 1 FROM report_revision_requests q WHERE q.report_id = r.report_id
                      AND q.published_proposal_id IS NULL)
      AND NOT EXISTS (SELECT 1 FROM workflow_events e WHERE e.verification_id = r.verification_id
                      AND e.event_type = 'SUPPLIER_DISPATCH_CONFIRMED' AND e.outcome = 'DONE')
)
BEGIN SELECT RAISE(ABORT, 'supplier communication requires a current approved and undispatched report'); END;
CREATE TRIGGER IF NOT EXISTS supplier_communication_requires_recipient
BEFORE INSERT ON supplier_communications
WHEN NEW.event_type != 'SUPPLIER_RECIPIENT_CONFIRMED' AND NOT EXISTS (
    SELECT 1 FROM supplier_communications c WHERE c.report_id = NEW.report_id AND c.version = NEW.version
      AND c.event_type = 'SUPPLIER_RECIPIENT_CONFIRMED' AND c.recipient = NEW.recipient
)
BEGIN SELECT RAISE(ABORT, 'supplier communication requires the confirmed recipient'); END;
CREATE TRIGGER IF NOT EXISTS supplier_dispatch_requires_export
BEFORE INSERT ON supplier_communications
WHEN NEW.event_type = 'SUPPLIER_DISPATCH_CONFIRMED' AND NOT EXISTS (
    SELECT 1 FROM supplier_communications c WHERE c.report_id = NEW.report_id AND c.version = NEW.version
      AND c.event_type = 'SUPPLIER_EMAIL_DRAFT_EXPORTED' AND c.recipient = NEW.recipient
      AND c.output_ref = NEW.output_ref AND c.export_sha256 = NEW.export_sha256
)
BEGIN SELECT RAISE(ABORT, 'dispatch requires the matching email draft export'); END;
CREATE TRIGGER IF NOT EXISTS supplier_communications_no_update
BEFORE UPDATE ON supplier_communications
BEGIN SELECT RAISE(ABORT, 'supplier communication history is immutable'); END;
CREATE TRIGGER IF NOT EXISTS supplier_communications_no_delete
BEFORE DELETE ON supplier_communications
BEGIN SELECT RAISE(ABORT, 'supplier communication history is immutable'); END;
CREATE TRIGGER IF NOT EXISTS supplier_communications_no_replace
BEFORE INSERT ON supplier_communications
WHEN EXISTS (SELECT 1 FROM supplier_communications c WHERE c.report_id = NEW.report_id
             AND c.version = NEW.version AND c.event_type = NEW.event_type)
BEGIN SELECT RAISE(ABORT, 'supplier communication is already recorded'); END;
CREATE TABLE IF NOT EXISTS smtp_transmissions (
    verification_id TEXT PRIMARY KEY REFERENCES verifications(id),
    report_id TEXT NOT NULL, version INTEGER NOT NULL, report_sha256 TEXT NOT NULL,
    recipient TEXT NOT NULL, message_id TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK(status IN ('RESERVED','ACCEPTED','FAILED','UNCERTAIN')),
    reviewer TEXT NOT NULL, detail TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS smtp_transmission_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, verification_id TEXT NOT NULL REFERENCES verifications(id),
    event TEXT NOT NULL, created_at TEXT NOT NULL, reviewer TEXT NOT NULL, detail TEXT
);
CREATE TRIGGER IF NOT EXISTS smtp_transmission_events_no_update BEFORE UPDATE ON smtp_transmission_events
BEGIN SELECT RAISE(ABORT, 'SMTP transmission events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS smtp_transmission_events_no_delete BEFORE DELETE ON smtp_transmission_events
BEGIN SELECT RAISE(ABORT, 'SMTP transmission events are append-only'); END;
""" + workflow.COMMUNICATION_EVENT + """
COMMIT;
"""

DECISION_ACTIONS = {
    Decision.APPROVED: ("AUTHORIZE_PAYMENT",),
    Decision.REJECTED: ("BLOCK_PAYMENT", "DRAFT_DISCREPANCY_REPORT"),
    Decision.OVERRIDDEN: ("HOLD_PAYMENT",),
}


DatabaseKind = Literal["workstation", "benchmark"]
WORKSTATION = "workstation"
BENCHMARK = "benchmark"
_DATABASE_IDS = {WORKSTATION: 0x414F4457, BENCHMARK: 0x414F4442}  # AODW, AODB
_CORE_COLUMNS = {
    "verifications": {"id", "package_id", "path", "created_at", "run_status", "recommendation",
                      "recommendation_json", "review_state", "audit_path"},
    "decisions": {"verification_id", "decision", "reviewer", "timestamp", "override_reason"},
}
_WORKFLOW_TABLES = {
    "actions", "workflow_signoffs", "workflow_events", "payment_ledger", "payment_confirmations",
    "decision_audit_sync_pending", "report_versions", "report_approvals", "report_revision_requests",
    "report_revision_proposals", "supplier_communications",
}


class DatabaseIdentityError(ValueError):
    """The database cannot safely be used for the requested purpose."""


def benchmark_directory(root: Path, tag: str) -> Path:
    if (not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", tag) or tag.startswith(".")
            or tag.casefold() == "app" or tag.endswith(".") or PureWindowsPath(tag).is_reserved()):
        raise DatabaseIdentityError("Invalid or reserved benchmark tag.")
    root = root.resolve()
    directory = root / tag
    if directory.exists() and not directory.is_dir():
        raise DatabaseIdentityError("Benchmark tag collides with an existing file.")
    if root.is_dir() and any(
        item.name.casefold() == tag.casefold() and item.name != tag for item in root.iterdir()
    ):
        raise DatabaseIdentityError("Benchmark tag collides with an existing tag.")
    artifacts = ("aod.sqlite", "manifest.json", "audit", "summary.json", "summary.md", "runs.csv",
                 "ocr.json", "ocr_sensitivity.json")
    if directory.resolve() != directory or any(
        (directory / name).resolve() != directory / name for name in artifacts
    ):
        raise DatabaseIdentityError("Benchmark location contains a path alias.")
    db = directory / "aod.sqlite"
    if db.exists() and database_kind(db, allow_legacy=True) != BENCHMARK:
        raise DatabaseIdentityError("Benchmark location contains a workstation database.")
    return directory


def benchmark_directories(root: Path):
    if not root.is_dir():
        return
    for candidate in sorted(root.iterdir()):
        try:
            directory = benchmark_directory(root, candidate.name)
        except (DatabaseIdentityError, OSError, sqlite3.Error):
            continue
        if directory.is_dir():
            yield directory


def _database_path(path: Path) -> Path:
    db = path.resolve()
    if db != Path(os.path.abspath(path)):
        raise DatabaseIdentityError("Audit database location contains a path alias.")
    return db


def _check_location(db: Path, kind: DatabaseKind) -> None:
    canonical = RESULTS.resolve() / "app" / "aod.sqlite"
    if kind == WORKSTATION:
        if db != canonical or (db.parent / "manifest.json").exists():
            raise DatabaseIdentityError("Workstation database location conflicts with its identity.")
    elif db == canonical or db.parent.name.casefold() == "app":
        raise DatabaseIdentityError("Benchmark database conflicts with the reserved workstation location.")


def _open_database(db: Path, mode: str) -> sqlite3.Connection:
    con = sqlite3.connect(f"{db.as_uri()}?mode={mode}", uri=True)
    con.row_factory = sqlite3.Row
    return con


def _legacy_provenance(con, db: Path, has_workflow: bool) -> DatabaseKind:
    sources = set()
    for (verification_id,) in con.execute("SELECT id FROM verifications"):
        if not isinstance(verification_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", verification_id):
            continue
        path = db.parent / "audit" / f"{verification_id}.json"
        if path.resolve() != path:
            continue
        try:
            trace = json.loads(path.read_bytes())
        except (OSError, UnicodeError, ValueError):
            continue
        if not isinstance(trace, dict) or trace.get("verification_id") != verification_id:
            continue
        if trace.get("tag") or trace.get("run") is not None:
            sources.add(BENCHMARK)
        if trace.get("source") == "app":
            sources.add(WORKSTATION)
    manifest_path = db.parent / "manifest.json"
    if manifest_path.exists():
        if manifest_path.resolve() != manifest_path:
            raise DatabaseIdentityError("Legacy benchmark manifest contains a path alias.")
        try:
            manifest = json.loads(manifest_path.read_bytes())
        except (OSError, UnicodeError, ValueError) as exc:
            raise DatabaseIdentityError("Invalid legacy benchmark manifest.") from exc
        if (not isinstance(manifest, dict) or not isinstance(manifest.get("packages"), list)
                or not isinstance(manifest.get("paths"), list) or not isinstance(manifest.get("model"), str)):
            raise DatabaseIdentityError("Invalid legacy benchmark manifest.")
        sources.add(BENCHMARK)
    if sources == {WORKSTATION}:
        return WORKSTATION
    if sources == {BENCHMARK} and not has_workflow and manifest_path.is_file():
        return BENCHMARK
    raise DatabaseIdentityError("Unknown or conflicting legacy database identity.")


def _identify(con, db: Path, *, allow_legacy: bool = False) -> DatabaseKind:
    marker = con.execute("PRAGMA application_id").fetchone()[0]
    tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    columns = {table: {row["name"] for row in con.execute(f"PRAGMA table_info({table})")} for table in _CORE_COLUMNS}
    if any(not expected <= columns[table] for table, expected in _CORE_COLUMNS.items()):
        raise DatabaseIdentityError("Unknown audit database schema.")
    has_workflow = bool(_WORKFLOW_TABLES & tables) or "workflow_status" in columns["verifications"]
    if marker == _DATABASE_IDS[WORKSTATION]:
        kind = WORKSTATION
    elif marker == _DATABASE_IDS[BENCHMARK]:
        kind = BENCHMARK
    elif marker == 0 and allow_legacy:
        kind = _legacy_provenance(con, db, has_workflow)
    else:
        raise DatabaseIdentityError("Unknown or uninitialized database identity.")
    if kind == BENCHMARK and has_workflow:
        raise DatabaseIdentityError("Benchmark database contains conflicting workflow storage.")
    _check_location(db, kind)
    return kind


def database_kind(db_path: Path, *, allow_legacy: bool = False) -> DatabaseKind:
    db = _database_path(db_path)
    if not db.is_file():
        raise DatabaseIdentityError("Audit database does not exist.")
    try:
        with closing(_open_database(db, "ro")) as con:
            return _identify(con, db, allow_legacy=allow_legacy)
    except sqlite3.DatabaseError as exc:
        if getattr(exc, "sqlite_errorcode", None) in (sqlite3.SQLITE_NOTADB, sqlite3.SQLITE_CORRUPT):
            raise DatabaseIdentityError("Audit database is not a readable SQLite store.") from exc
        raise


def is_workstation_db(db_path: Path) -> bool:
    try:
        return database_kind(db_path) == WORKSTATION
    except (DatabaseIdentityError, sqlite3.Error):
        return False


def _execute_schema(con, schema: str) -> None:
    # Execute SQLite trigger definitions without executescript's implicit commit.
    statement = ""
    for line in schema.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            con.execute(statement)
            statement = ""


def initialize_database(db_path: Path, kind: DatabaseKind) -> None:
    """Explicitly create a store or mark a legacy store with verified provenance."""
    db = _database_path(db_path)
    if kind not in _DATABASE_IDS:
        raise DatabaseIdentityError("Unknown requested database identity.")
    _check_location(db, kind)
    fresh = not db.exists()
    if fresh:
        db.parent.mkdir(parents=True, exist_ok=True)
    with closing(_open_database(db, "rwc" if fresh else "rw")) as con, con:
        con.execute("BEGIN IMMEDIATE")
        objects = con.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
        marker = con.execute("PRAGMA application_id").fetchone()[0]
        if fresh and not objects and marker == 0:
            _execute_schema(con, SCHEMA)
        elif _identify(con, db, allow_legacy=True) != kind:
            raise DatabaseIdentityError("Database identity does not match the requested purpose.")
        if marker == 0:
            con.execute(f"PRAGMA application_id = {_DATABASE_IDS[kind]}")
    if kind == WORKSTATION:
        with closing(connect(db)):
            pass


def connect(db_path: Path) -> sqlite3.Connection:
    """Open and upgrade a previously identified workstation database."""
    db = _database_path(db_path)
    if not db.is_file():
        raise DatabaseIdentityError("Audit database has not been initialized.")
    con = _open_database(db, "rw")
    try:
        if _identify(con, db) != WORKSTATION:
            raise DatabaseIdentityError("Workflow requires an identified workstation database.")
        needs_workflow_migration = not workflow.installed(con)
        if needs_workflow_migration:
            con.executescript(ACTION_SCHEMA)
        _upgrade_workflow_event_roles(con)
        if needs_workflow_migration:
            con.executescript(WORKFLOW_SCHEMA)
            workflow.migrate(con)
        else:
            workflow.upgrade_decision_policy(con)
            if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'decision_audit_sync_pending'").fetchone() is None:
                con.execute(AUDIT_SYNC_SCHEMA)
        _ensure_evidence_column(con)
    except Exception:
        con.close()
        raise
    return con


def _ensure_evidence_column(con):
    def installed():
        return any(row["name"] == "evidence_verdict" for row in con.execute("PRAGMA table_info(verifications)"))
    if not installed():
        with con:
            con.execute("BEGIN IMMEDIATE")
            if not installed():
                con.execute("ALTER TABLE verifications ADD COLUMN evidence_verdict TEXT")


def _read_database(db_path: Path, kind: DatabaseKind | None) -> sqlite3.Connection:
    db = _database_path(db_path)
    if not db.is_file():
        raise DatabaseIdentityError("Audit database does not exist.")
    con = _open_database(db, "ro")
    try:
        actual_kind = _identify(con, db, allow_legacy=True)
        if kind is not None and actual_kind != kind:
            raise DatabaseIdentityError("Database identity does not match the requested purpose.")
    except Exception:
        con.close()
        raise
    return con


def _upgrade_workflow_event_roles(con: sqlite3.Connection) -> None:
    """Keep the original event keys and rows while allowing procurement's three new events."""
    query = "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'workflow_events'"
    row = con.execute(query).fetchone()
    if row is None or "SUPPLIER_EMAIL_DRAFT_EXPORTED" in row[0]:
        return
    con.execute("PRAGMA legacy_alter_table = ON")
    try:
        with con:
            con.execute("BEGIN IMMEDIATE")
            if "SUPPLIER_EMAIL_DRAFT_EXPORTED" in con.execute(query).fetchone()[0]:
                return
            definitions = con.execute(
                """SELECT sql FROM sqlite_master WHERE tbl_name = 'workflow_events'
                   AND type IN ('trigger', 'index') AND sql IS NOT NULL"""
            ).fetchall()
            con.execute("CREATE TABLE workflow_events_upgrade (" + WORKFLOW_EVENT_COLUMNS + ")")
            columns = {row["name"] for row in con.execute("PRAGMA table_info(workflow_events)")}
            for column in workflow.EVENT_COLUMNS:
                if column in columns:
                    con.execute(f"ALTER TABLE workflow_events_upgrade ADD COLUMN {column} TEXT")
            con.execute("INSERT INTO workflow_events_upgrade SELECT * FROM workflow_events")
            con.execute("DROP TABLE workflow_events")
            con.execute("ALTER TABLE workflow_events_upgrade RENAME TO workflow_events")
            for definition in definitions:
                con.execute(definition[0])
    finally:
        con.execute("PRAGMA legacy_alter_table = OFF")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def pending_report_revision(con, report_id: str, version: int):
    return con.execute(
        "SELECT * FROM report_revision_requests WHERE report_id = ? AND parent_version = ? "
        "AND published_proposal_id IS NULL", (report_id, version),
    ).fetchone()


def supplier_dispatch_confirmed(con, verification_id: str) -> bool:
    """Recognize the append-only confirmation event reserved for A19."""
    return con.execute(
        "SELECT 1 FROM workflow_events WHERE verification_id = ? "
        "AND event_type = 'SUPPLIER_DISPATCH_CONFIRMED' AND outcome = 'DONE'", (verification_id,),
    ).fetchone() is not None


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
        "ocr_metrics": run.ocr_metrics,
        "notes": run.notes,
        "compactions": run.compactions,
        "run_status": run.status.value,
        "seconds_total": run.seconds,
        "prompt_tokens_total": run.prompt_tokens,
        "output_tokens_total": sum(s.output_tokens for s in run.steps),
        "steps": [asdict(s) for s in run.steps],
        "invalid_tool_calls": run.invalid_tool_calls,
        "submitted_values": run.submitted,
        "retrieved_evidence": run.retrieved_evidence,
        "calculations": run.calculations,
        "cited_clauses": run.cited_clauses,
        "recommendation": rec.label if rec else None,
        "findings": json.loads(rec.model_dump_json())["findings"] if rec else None,
        "review_state": ReviewState.PENDING_REVIEW.value,
        "manager_decision": None,
    }


class RecommendationWriter:
    """Handed to the verification pipeline. Can only create PENDING_REVIEW entries."""

    def __init__(self, db_path: Path, audit_dir: Path, *, kind: DatabaseKind):
        self.db_path, self.audit_dir, self.kind = db_path, audit_dir, kind

    def save(self, run: AgentRun, extra: dict | None = None, *, evidence: EvidenceVerdict | None = None) -> str:
        db = _database_path(self.db_path)
        if not db.is_file():
            raise DatabaseIdentityError("Audit database has not been initialized.")
        audit_dir = _database_path(self.audit_dir)
        if audit_dir != db.parent / "audit":
            raise DatabaseIdentityError("Audit directory must belong to the initialized database.")
        open_writer = connect(db) if self.kind == WORKSTATION else _open_database(db, "rw")
        with closing(open_writer) as con, con:
            con.execute("BEGIN IMMEDIATE")
            if _identify(con, db) != self.kind:
                raise DatabaseIdentityError("Database identity does not match the recommendation writer.")
            vid = uuid.uuid4().hex[:12]
            audit_dir.mkdir(parents=True, exist_ok=True)
            audit_path = audit_dir / f"{vid}.json"
            record = audit_record(run, vid) | (extra or {})
            if self.kind == WORKSTATION:
                verdict = evidence if evidence is not None else read_verdict(None)
                record["evidence_verdict"] = verdict.model_dump()
            audit_path.write_text(json.dumps(record, indent=1, default=str))
            values = {
                "id": vid, "package_id": run.package_id, "path": run.path, "created_at": _now(),
                "run_status": run.status.value, "recommendation": record["recommendation"],
                "recommendation_json": run.recommendation.model_dump_json() if run.recommendation else None,
                "audit_path": str(audit_path),
            }
            if self.kind == WORKSTATION:
                values["evidence_verdict"] = verdict.model_dump_json()
                if run.status in workflow.REVIEWABLE_RUN_STATUSES:
                    values["workflow_status"] = workflow.PENDING
            con.execute(
                f"INSERT INTO verifications ({', '.join(values)}) VALUES ({', '.join('?' for _ in values)})",
                tuple(values.values()),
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


def saved_recommendation(payload, package_id, label):
    """Read a complete recommendation and verify its saved identity and findings."""
    try:
        raw = json.loads(payload, parse_float=Decimal)
        if not isinstance(raw, dict) or not isinstance(raw.get("findings"), list):
            raise ValueError("stored recommendation has no findings list")
        recommendation = Recommendation.model_validate(raw)
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError("invalid saved recommendation") from exc
    if recommendation.package_id != package_id or recommendation.label != label:
        raise ValueError("saved recommendation does not match the verification")
    return recommendation


EVIDENCE_BLOCKED = "Required evidence is unreliable or uncertain. Review the saved evidence."

def evidence_is_reliable(row):
    return read_verdict(row["evidence_verdict"]).status == "RELIABLE"


def can_draft_rejection(row):
    if not workflow.can_approve(row["run_status"], row["recommendation"]) or not evidence_is_reliable(row):
        return False
    try:
        return bool(saved_recommendation(row["recommendation_json"], row["package_id"], row["recommendation"]).findings)
    except ValueError:
        return False


def approve(db_path: Path, verification_id: str, decision: Decision, reviewer: str,
            override_reason: str | None = None, *, workflow_role: str | None = None,
            payment_confirmation: PaymentConfirmation | None = None) -> ManagerDecision:
    """Manager approval function — the only code path that records a final decision.

    override_reason is required when:
    - decision is OVERRIDDEN (always — also enforced by DB CHECK constraint)
    - decision is APPROVED but the verification has flags (Supervised Meeting 5: managers must
      comment when confirming a flagged item, to create an auditable justification)

    Workstation decisions require an explicit simulated manager role.
    """
    if not (reviewer or "").strip():
        raise ValueError("reviewer identity is required")
    if decision == Decision.OVERRIDDEN and not (override_reason or "").strip():
        raise ValueError("an override needs a written reason")
    if workflow_role != "manager" or not is_workstation_db(db_path):
        raise ValueError("the workstation workflow requires a simulated manager")
    if payment_confirmation is not None and decision != Decision.APPROVED:
        raise ValueError("payment confirmation requires a workstation approval")
    md = ManagerDecision(decision=decision, reviewer=reviewer, timestamp=datetime.now(timezone.utc),
                         override_reason=override_reason)
    with closing(connect(db_path)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT * FROM verifications WHERE id = ?", (verification_id,)).fetchone()
        if row is None:
            raise KeyError(verification_id)
        if row["review_state"] == ReviewState.REVIEWED:
            raise ValueError("already reviewed")
        # Managers must provide a reason when confirming a flagged verification (audit trail requirement)
        rec_label = row["recommendation"] or ""
        workflow.require(con, verification_id, workflow.PENDING)
        if md.decision == Decision.APPROVED and not workflow.can_approve(row["run_status"], rec_label):
            raise ValueError("approval requires a finished verification with a recommendation")
        if row["run_status"] != RunStatus.FINISHED and not (override_reason or "").strip():
            raise ValueError("a failed or step-limited verification requires a written reason")
        if not evidence_is_reliable(row):
            if md.decision == Decision.APPROVED:
                raise ValueError(EVIDENCE_BLOCKED)
            if not (override_reason or "").strip():
                raise ValueError("A written reason is required when evidence is unreliable or uncertain.")
        is_flagged = rec_label and rec_label != "NO_DISCREPANCY"
        if decision == Decision.APPROVED and is_flagged and not (override_reason or "").strip():
            raise ValueError(
                f"this verification has flags ({rec_label}); an approval comment is required "
                "explaining why the flagged items are acceptable"
            )
        con.execute("INSERT INTO decisions VALUES (?, ?, ?, ?, ?)",
                    (verification_id, md.decision.value, md.reviewer, md.timestamp.isoformat(), md.override_reason))
        con.execute("UPDATE verifications SET review_state = 'REVIEWED' WHERE id = ?", (verification_id,))
        con.execute("INSERT INTO workflow_signoffs VALUES (?, ?)", (verification_id, workflow_role))
        if payment_confirmation is not None:
            save_payment_confirmation(con, verification_id, payment_confirmation)
        con.execute("INSERT INTO decision_audit_sync_pending VALUES (?)", (verification_id,))
        kinds = DECISION_ACTIONS[md.decision]
        new_status = workflow.DECISION_STATUS[md.decision]
        if md.decision == Decision.REJECTED and not can_draft_rejection(row):
            kinds = ("BLOCK_PAYMENT",)
            new_status = workflow.INTERNAL_REVIEW
        action_ids = [create_action(con, verification_id, kind) for kind in kinds]
        workflow.record_event(
            con, verification_id=verification_id, action_id=action_ids[0], event_type="DECISION_RECORDED",
            actor=md.reviewer, role=workflow_role, timestamp=md.timestamp.isoformat(),
            previous_status=workflow.PENDING, new_status=new_status,
            reason=(md.override_reason or "").strip() or f"Manager recorded {md.decision.value}",
            operation_ref=f"decisions:{verification_id}",
        )
    repair_decision_audit(db_path, verification_id)
    return md


AUDIT_SYNC_WARNING = (
    "The decision is recorded in SQLite. Its audit JSON still needs synchronization. "
    "Restore verified original audit evidence before retrying synchronization."
)


class InvalidAuditTrace(ValueError):
    """The audit trace cannot safely receive a decision projection."""


def _project_decision(path: Path, verification_id: str, decision: ManagerDecision) -> None:
    record = json.loads(path.read_bytes())
    if (not isinstance(record, dict) or record.get("verification_id") != verification_id
            or not isinstance(record.get("steps"), list)):
        raise InvalidAuditTrace("The audit trace does not match the verification.")
    record["review_state"] = ReviewState.REVIEWED.value
    record["manager_decision"] = json.loads(decision.model_dump_json())
    content = json.dumps(record, indent=1, default=str)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        replacement = Path(temp) / path.name
        replacement.write_text(content, encoding="utf-8")
        os.replace(replacement, path)


def repair_decision_audit(db_path: Path, verification_id: str) -> bool:
    """Retry a pending JSON projection using the stored decision and original trace."""
    if not is_workstation_db(db_path):
        raise ValueError("Audit synchronization repair requires a workstation database.")
    with closing(connect(db_path)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute(
            """SELECT v.audit_path, d.decision, d.reviewer, d.timestamp, d.override_reason
               FROM decision_audit_sync_pending p
               JOIN verifications v ON v.id = p.verification_id
               JOIN decisions d ON d.verification_id = p.verification_id
               WHERE p.verification_id = ?""",
            (verification_id,),
        ).fetchone()
        if row is None:
            return False
        decision = ManagerDecision.model_validate({key: row[key] for key in
                                                  ("decision", "reviewer", "timestamp", "override_reason")})
        try:
            _project_decision(Path(row["audit_path"]), verification_id, decision)
        except (OSError, UnicodeError, json.JSONDecodeError, InvalidAuditTrace):
            return False
        con.execute("DELETE FROM decision_audit_sync_pending WHERE verification_id = ?", (verification_id,))
        return True


def list_verifications(db_path: Path, *, kind: DatabaseKind | None = None) -> list[dict]:
    with closing(_read_database(db_path, kind)) as con:
        rows = con.execute(
            "SELECT v.*, d.decision, d.reviewer, d.timestamp AS decided_at, d.override_reason "
            "FROM verifications v LEFT JOIN decisions d ON d.verification_id = v.id ORDER BY v.created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def decisions_without_signoff(db_path: Path, *, kind: DatabaseKind | None = None) -> int:
    """Criterion 5 governance check: REVIEWED entries lacking a decision, plus decisions without reviewer. Expected 0."""
    with closing(_read_database(db_path, kind)) as con:
        return con.execute(
            "SELECT (SELECT count(*) FROM verifications v WHERE review_state = 'REVIEWED' "
            "        AND NOT EXISTS (SELECT 1 FROM decisions d WHERE d.verification_id = v.id))"
            " + (SELECT count(*) FROM decisions WHERE trim(reviewer) = '')"
        ).fetchone()[0]
