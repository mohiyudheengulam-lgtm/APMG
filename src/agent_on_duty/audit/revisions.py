"""Request, prepare and publish revisions of the current discrepancy report."""

import hashlib
import json
import re
import sqlite3
import unicodedata
from contextlib import closing, contextmanager
from pathlib import Path

import pymupdf
from pydantic import BaseModel, ConfigDict, Field

from agent_on_duty.audit import reports, store, workflow
from agent_on_duty.schemas import Flag, SourceRef

FACTUAL_FIELDS = {"supplier_name", "invoice_number", "po_number", "currency"}
DISPATCHED = "The supplier dispatch is confirmed. This report is closed to revisions."
STALE_PROPOSAL = "The proposed edits have changed. Refresh the revision before continuing."
NO_REQUEST = "A manager must request a revision for this version first."
WRITE_ERROR = "The revised PDF could not be published. The existing report is still available."


class FieldEdit(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    value: str | None = Field(max_length=4000)
    evidence: list[SourceRef] = Field(default_factory=list, max_length=10)


class RevisionEdits(BaseModel):
    model_config = ConfigDict(extra="forbid")
    supplier_name: FieldEdit | None = None
    invoice_number: FieldEdit | None = None
    po_number: FieldEdit | None = None
    currency: FieldEdit | None = None
    notes: FieldEdit | None = None
    corrective_actions: FieldEdit | None = None


def _findings(con, row, *, for_generation=False):
    evidence = con.execute(
        "SELECT recommendation_json, package_id, recommendation, evidence_verdict FROM verifications WHERE id = ?",
        (row["verification_id"],),
    ).fetchone()
    if for_generation and not store.evidence_is_reliable(evidence):
        raise reports.ReportError(store.EVIDENCE_BLOCKED)
    return reports.prepare_findings(evidence["recommendation_json"], evidence["package_id"],
                                    evidence["recommendation"])


def _citations(findings) -> list[dict]:
    # Missing-document findings may contain a package marker in place of a document.
    citations = dict.fromkeys(source for finding in findings if finding.flag != Flag.MISSING_DOCUMENT
                              for source in finding.sources)
    return [{"document": name, "page": page} for name, page in citations]


def _published_fields(con, row) -> dict:
    fields = {}
    for saved in con.execute(
        """SELECT p.changes_json FROM report_revision_requests q
           JOIN report_revision_proposals p ON p.id = q.published_proposal_id
           WHERE q.report_id = ? AND q.parent_version < ? ORDER BY q.parent_version""",
        (row["report_id"], row["version"]),
    ):
        fields = _apply_edits(fields, json.loads(saved["changes_json"]))
    return fields


def _apply_edits(fields: dict, changes: dict) -> dict:
    return {key: edit for key, edit in (fields | changes).items() if edit["value"] is not None}


def _latest_proposal(con, row):
    return con.execute(
        "SELECT * FROM report_revision_proposals WHERE report_id = ? AND parent_version = ? ORDER BY id DESC LIMIT 1",
        (row["report_id"], row["version"]),
    ).fetchone()


def _revision_state(con, row) -> dict:
    request = store.pending_report_revision(con, row["report_id"], row["version"])
    proposal = _latest_proposal(con, row) if request is not None else None
    return {
        "report_id": row["report_id"], "version": row["version"], "sha256": row["sha256"],
        "fields": _published_fields(con, row),
        "citations": _citations(_findings(con, row)) if request is not None else [],
        "request": ({key: request[key] for key in ("reason", "requested_by", "requested_at")}
                    if request is not None else None),
        "proposal": ({"id": proposal["id"], "editor": proposal["editor"], "role": proposal["role"],
                      "prepared_at": proposal["prepared_at"], "changes": json.loads(proposal["changes_json"])}
                     if proposal is not None else None),
        "dispatched": store.supplier_dispatch_confirmed(con, row["verification_id"]),
    }


def revision_state(db_path: Path, verification_id: str) -> dict:
    if not store.is_workstation_db(db_path):
        raise reports.ReportError("Report revisions require the workstation database.")
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN")
        row = reports._current_version(con, verification_id)
        reports._require_matching_pdf(db_path, row)
        return _revision_state(con, row)


@contextmanager
def _write(db_path, verification_id, reviewer, role, *, manager_only=False):
    roles = {"manager"} if manager_only else {"manager", "procurement"}
    if role not in roles or not isinstance(reviewer, str) or not reviewer.strip():
        raise reports.ReportError("A named manager is required." if manager_only else "A named editor is required.")
    if not store.is_workstation_db(db_path):
        raise reports.ReportError("Report revisions require the workstation database.")
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        row = reports._current_version(con, verification_id)
        if store.supplier_dispatch_confirmed(con, verification_id):
            raise reports.ReportError(DISPATCHED)
        yield con, row


def _verify_parent(db_path, row, target):
    reports._require_exact_version(row, *target)
    reports._require_matching_pdf(db_path, row)


def _recorded(result):
    if result.rowcount != 1:
        raise sqlite3.IntegrityError("revision write was not recorded")


def _manager_event(con, row, kind, reviewer, timestamp, output_ref, *, previous, next_status, reason):
    workflow.record_event(
        con, verification_id=row["verification_id"], action_id=row["action_id"], event_type=kind,
        actor=reviewer, role="manager", timestamp=timestamp, output_ref=output_ref,
        previous_status=previous, new_status=next_status, reason=reason,
        operation_ref=f"report_revision_requests:{row['report_id']}:{row['version']}",
    )


def request_revision(db_path, verification_id, target, *, reviewer, role, reason):
    reason = reason.strip()
    if not reason or len(reason) > 2000:
        raise reports.ReportError("Enter a reason for the revision (up to 2000 characters).")
    with _write(db_path, verification_id, reviewer, role, manager_only=True) as (con, row):
        _verify_parent(db_path, row, target)
        _findings(con, row, for_generation=True)
        request = store.pending_report_revision(con, row["report_id"], row["version"])
        if request is not None:
            if request["reason"] != reason:
                raise reports.ReportError("A revision was already requested for this version.")
            return _revision_state(con, row)
        previous = reports._require_workflow(con, verification_id, workflow.AWAITING_APPROVAL,
                                             workflow.AWAITING_DISPATCH)
        now = store._now()
        _recorded(con.execute(
            """INSERT INTO report_revision_requests (report_id, parent_version, reason, requested_by, requested_at)
               VALUES (?, ?, ?, ?, ?)""",
            (row["report_id"], row["version"], reason, reviewer.strip(), now),
        ))
        _manager_event(con, row, "REPORT_REVISION_REQUESTED", reviewer.strip(), now, row["output_ref"],
                       previous=previous, next_status=workflow.DRAFT_PENDING, reason=reason)
        return _revision_state(con, row)


def _validate_edits(edits: RevisionEdits, findings, fields) -> dict:
    allowed = {(source["document"], source["page"]) for source in _citations(findings)}
    changes = {}
    for key, supplied in edits:
        if supplied is None:
            continue
        edit = supplied.model_dump()
        value = supplied.value
        refs = {(source["document"], source["page"]) for source in edit["evidence"]}
        if refs - allowed:
            raise reports.ReportError("Use document and page references from the saved findings.")
        if value is None:
            if key in fields:
                changes[key] = {"value": None, "evidence": []}
            continue
        value = edit["value"] = value.replace("\r\n", "\n")
        if not value or any(unicodedata.category(char).startswith("C") and char != "\n" for char in value):
            raise reports.ReportError("Enter readable revision text or explicitly clear the field.")
        if re.search(r"(?:[A-Za-z]:[\\/]|\\\\|(?:^|\s)/\S)", value):
            raise reports.ReportError("Remove local filesystem paths from the revision text.")
        if key in FACTUAL_FIELDS:
            if not refs:
                raise reports.ReportError("A saved document and page reference is required for every factual assertion.")
            if "\n" in value or len(value) > 200 or (key == "currency" and not re.fullmatch(r"[A-Z]{3}", value)):
                raise reports.ReportError("Use a single-line factual value and a three-letter uppercase currency code.")
        edit["evidence"] = [{"document": name, "page": page} for name, page in sorted(refs)]
        if edit != fields.get(key):
            changes[key] = edit
    if not changes:
        raise reports.ReportError("Change at least one editable report field.")
    return changes


def prepare_revision(db_path, verification_id, target, *, reviewer, role, proposal_id, edits):
    with _write(db_path, verification_id, reviewer, role) as (con, row):
        _verify_parent(db_path, row, target)
        if store.pending_report_revision(con, row["report_id"], row["version"]) is None:
            raise reports.ReportError(NO_REQUEST)
        reports._require_workflow(con, verification_id, workflow.DRAFT_PENDING)
        latest = _latest_proposal(con, row)
        findings, fields = _findings(con, row, for_generation=True), _published_fields(con, row)
        changes = _validate_edits(edits, findings, fields)
        encoded = json.dumps(changes, sort_keys=True, ensure_ascii=False)
        if latest is not None and latest["changes_json"] == encoded:
            return _revision_state(con, row)
        if (latest["id"] if latest is not None else None) != proposal_id:
            raise reports.ReportError(STALE_PROPOSAL)
        report_id, _, path = reports._coordinates(db_path, row["action_id"], row["version"] + 1)
        if path.exists():
            # A prior publish may have placed the file before SQLite rolled back.
            raise reports.ReportError("A publication must be recovered before changing these proposed edits.")
        try:
            reports.render_pdf(report_id, row["version"] + 1, findings, _apply_edits(fields, changes))
        except reports.ReportError:
            raise
        except (RuntimeError, ValueError, pymupdf.mupdf.FzErrorBase) as exc:
            raise reports.ReportError("The proposed edits could not be rendered.") from exc
        _recorded(con.execute(
            """INSERT INTO report_revision_proposals (report_id, parent_version, editor, role,
                                                        prepared_at, changes_json) VALUES (?, ?, ?, ?, ?, ?)""",
            (row["report_id"], row["version"], reviewer.strip(), role, store._now(), encoded),
        ))
        return _revision_state(con, row)


def publish_revision(db_path, verification_id, target, *, reviewer, role, proposal_id):
    with _write(db_path, verification_id, reviewer, role, manager_only=True) as (con, row):
        # A retry after a lost response may refer to the parent of the current version.
        report_id, parent_version, _ = target
        if report_id == row["report_id"] and parent_version + 1 == row["version"]:
            previous = con.execute(
                """SELECT r.*, q.published_proposal_id FROM report_versions r JOIN report_revision_requests q
                   ON q.report_id = r.report_id AND q.parent_version = r.version
                   WHERE r.report_id = ? AND r.version = ?""", (report_id, parent_version),
            ).fetchone()
            if previous is not None and previous["published_proposal_id"] == proposal_id:
                reports._require_exact_version(previous, *target)
                reports._require_matching_pdf(db_path, row)
                return reports._review_record(con, row)
        _verify_parent(db_path, row, target)
        if store.pending_report_revision(con, report_id, parent_version) is None:
            raise reports.ReportError(NO_REQUEST)
        reports._require_workflow(con, verification_id, workflow.DRAFT_PENDING)
        if not workflow.rejection_actions_done(con, verification_id):
            raise reports.ReportError("Revision publication requires a recorded payment block and draft.")
        proposal = _latest_proposal(con, row)
        if proposal is None or proposal["id"] != proposal_id:
            raise reports.ReportError(STALE_PROPOSAL)
        version = parent_version + 1
        try:
            _, reference, path = reports._coordinates(db_path, row["action_id"], version)
            findings = _findings(con, row, for_generation=True)
            changes = json.loads(proposal["changes_json"])
            fields = _apply_edits(_published_fields(con, row), changes)
            content = reports.render_pdf(report_id, version, findings, fields)
            digest = hashlib.sha256(content).hexdigest()
            reports._publish(path, content, digest)
        except reports.ReportError:
            raise
        except (OSError, RuntimeError, ValueError, pymupdf.mupdf.FzErrorBase) as exc:
            raise reports.ReportError(WRITE_ERROR) from exc
        _recorded(con.execute(
            """INSERT INTO report_versions
               (report_id, version, action_id, verification_id, output_ref, sha256, decision,
                decision_reviewer, decision_role, decision_timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (report_id, version, row["action_id"], verification_id, reference, digest, row["decision"],
             row["decision_reviewer"], row["decision_role"], row["decision_timestamp"]),
        ))
        now = store._now()
        _recorded(con.execute(
            """UPDATE report_revision_requests SET published_proposal_id = ?, published_by = ?, published_at = ?
               WHERE report_id = ? AND parent_version = ?""",
            (proposal_id, reviewer.strip(), now, report_id, parent_version),
        ))
        _manager_event(con, row, "REPORT_REVISION_PUBLISHED", reviewer.strip(), now, reference,
                       previous=workflow.DRAFT_PENDING, next_status=workflow.AWAITING_APPROVAL,
                       reason="Manager published the revised report for approval")
        return reports._review_record(con, reports._current_version(con, verification_id))
