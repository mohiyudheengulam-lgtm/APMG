"""Prepare, publish and approve versioned discrepancy reports."""

import hashlib
import os
import re
import sqlite3
import tempfile
import unicodedata
from contextlib import closing
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pymupdf

from agent_on_duty.audit import store, workflow

from agent_on_duty.schemas import Flag

ACTION_TYPE = "DRAFT_DISCREPANCY_REPORT"
VERSION = 1
INVALID_EVIDENCE = "Saved findings contain invalid or unsafe report content. Review the saved evidence."
UNSUPPORTED_TEXT = "The draft renderer cannot represent some saved text. Review the saved evidence."
WRITE_ERROR = "The local draft could not be generated. Check the workstation output and retry."
ARTIFACT_CONFLICT = "The saved draft conflicts with the expected report. Review the local artifact."
ARTIFACT_UNAVAILABLE = "The completed draft is missing, unreadable or has changed. Review the local artifact."
REPORT_NOT_READY = "A completed discrepancy report is required for approval."
REPORT_CHANGED = "The submitted report version or SHA-256 is stale or mismatched. Refresh the current report."
REVISION_PENDING = "A revision request is pending for this report."
REPORT_FIELDS = {
    "supplier_name": "Supplier name",
    "invoice_number": "Invoice number",
    "po_number": "Purchase order number",
    "currency": "Report currency",
    "notes": "Supplier-facing notes",
    "corrective_actions": "Requested corrective actions",
}
PUBLIC_ERRORS = {INVALID_EVIDENCE, UNSUPPORTED_TEXT, WRITE_ERROR, ARTIFACT_CONFLICT, ARTIFACT_UNAVAILABLE}

FINDING_LABELS = {
    Flag.PRICE_MISMATCH: "Unit price mismatch",
    Flag.QUANTITY_MISMATCH: "Quantity mismatch",
    Flag.LINE_TOTAL_MISMATCH: "Line total mismatch",
    Flag.SURCHARGE: "Surcharge discrepancy",
    Flag.MISSING_DOCUMENT: "Missing document",
}


class ReportError(ValueError):
    """A report failure that can be shown to workstation users."""


@dataclass(frozen=True)
class ReportFinding:
    flag: Flag
    item_no: str | None
    expected: Decimal | None
    actual: Decimal | None
    amount: Decimal | None
    sources: tuple[tuple[str, int], ...]


def _validate_label(value: str) -> str:
    # These labels are rendered as text. Artifact paths use generated coordinates.
    if not value.strip() or value in {".", ".."} or any(
        unicodedata.category(char)[0] not in "LMN" and char not in " ._()-–—&'’+,©/#:§;"
        for char in value
    ):
        raise ReportError(INVALID_EVIDENCE)
    return value


def prepare_findings(payload: str | None, package_id: str, label: str) -> tuple[ReportFinding, ...]:
    """Project the stored recommendation onto the supplier-facing fields."""
    try:
        recommendation = store.saved_recommendation(payload, package_id, label)
    except ValueError as exc:
        raise ReportError(INVALID_EVIDENCE) from exc
    return tuple(
        ReportFinding(
            finding.flag,
            _validate_label(finding.item_no) if finding.item_no is not None else None,
            finding.expected, finding.actual, finding.amount,
            tuple((_validate_label(source.document), source.page) for source in finding.evidence),
        )
        for finding in recommendation.findings
    )


def _display(value: str | Decimal | None) -> str:
    return "Not recorded" if value is None else str(value)


def _body(findings: tuple[ReportFinding, ...], fields: dict | None):
    for key in ("supplier_name", "invoice_number", "po_number"):
        edit = (fields or {}).get(key)
        if edit:
            yield f"{REPORT_FIELDS[key]}: {edit['value']}"
            yield _support_line(edit)
        else:
            label = "Supplier identifier" if key == "supplier_name" else REPORT_FIELDS[key]
            yield f"{label}: Unverified in saved evidence"
    yield ""
    yield "Discrepancy details"
    currency = (fields or {}).get("currency")
    if currency:
        yield f"Impact amounts describe individual findings. Report currency: {currency['value']}."
        yield _support_line(currency)
    else:
        yield "Impact amounts describe individual findings. Currency is unverified."
    yield "Source labels and pages come from the saved verification."
    for number, finding in enumerate(findings, 1):
        yield ""
        yield f"{number}. {FINDING_LABELS[finding.flag]}"
        yield f"Item: {_display(finding.item_no)}"
        yield f"Expected: {_display(finding.expected)}"
        yield f"Actual: {_display(finding.actual)}"
        yield f"Discrepancy impact: {_display(finding.amount)}"
        for label, page in finding.sources:
            yield f"Source: {label} (page {page})"
    for key in ("notes", "corrective_actions"):
        edit = (fields or {}).get(key)
        if edit:
            yield ""
            yield REPORT_FIELDS[key]
            yield from edit["value"].split("\n")
            if edit["evidence"]:
                yield _support_line(edit)


def _support_line(edit: dict) -> str:
    return "Revision evidence: " + "; ".join(
        f"{source['document']} (page {source['page']})" for source in edit["evidence"]
    )


def _wrap(text: str, font: pymupdf.Font, size: int, width: float):
    advances = font.char_lengths(text, fontsize=size)
    start = 0
    while start < len(text):
        end = start
        used = 0
        last_space = None
        while end < len(text) and used + advances[end] <= width:
            used += advances[end]
            if text[end] == " ":
                last_space = end + 1
            end += 1
        if end == start:
            raise ReportError(UNSUPPORTED_TEXT)
        if end < len(text) and last_space is not None:
            end = last_space
        yield text[start:end]
        start = end


def render_pdf(report_id: str, version: int, findings: tuple[ReportFinding, ...], fields: dict | None = None) -> bytes:
    """Render a deterministic, approval-neutral supplier report with structured sections."""
    if not findings:
        raise ReportError(INVALID_EVIDENCE)
    font = pymupdf.Font("cjk")
    margin, line_height, size = 48, 16, 11
    page_width, page_height = 595, 842
    navy = (0.08, 0.19, 0.31)
    blue = (0.12, 0.35, 0.53)
    pale = (0.91, 0.95, 0.97)
    muted = (0.33, 0.39, 0.44)
    with pymupdf.open() as pdf:
        def new_page():
            page = pdf.new_page(width=page_width, height=page_height)
            page.insert_font(fontname="DraftText", fontbuffer=font.buffer)
            page.draw_rect(pymupdf.Rect(0, 0, page_width, 116), color=navy, fill=navy)
            page.insert_text((margin, 42), "SUPPLIER DISCREPANCY REPORT", fontsize=19,
                             fontname="DraftText", color=(1, 1, 1))
            page.insert_text((margin, 68), f"Reference  {report_id}    |    Version {version}",
                             fontsize=10, fontname="DraftText", color=(0.91, 0.95, 0.97))
            page.insert_text((margin, 91), "Approval is recorded separately in the manager workflow.",
                             fontsize=9, fontname="DraftText", color=(0.91, 0.95, 0.97))
            page.draw_line((margin, 794), (page_width - margin, 794), color=(0.79, 0.83, 0.86), width=0.6)
            page.insert_text((margin, 813), "Agent on Duty  |  Procurement Department", fontsize=8,
                             fontname="DraftText", color=muted)
            page.insert_text((page_width - margin - 48, 813), f"Page {page.number + 1}",
                             fontsize=8, fontname="DraftText", color=muted)
            return page

        page = new_page()
        y = 148
        for paragraph in _body(findings, fields):
            if any(not font.has_glyph(ord(char)) for char in set(paragraph)):
                raise ReportError(UNSUPPORTED_TEXT)
            if paragraph == "Discrepancy details":
                y += 6
                page.draw_rect(pymupdf.Rect(margin - 4, y - 13, page_width - margin + 4, y + 7),
                               color=pale, fill=pale)
                page.insert_text((margin, y + 1), paragraph.upper(), fontsize=10,
                                 fontname="DraftText", color=blue)
                y += line_height + 4
                continue
            lines = _wrap(paragraph, font, size, page_width - 2 * margin) if paragraph else ("",)
            for line in lines:
                if y > 775:
                    page, y = new_page(), 148
                if line.startswith(tuple(f"{i}. " for i in range(1, len(findings) + 1))):
                    page.draw_rect(pymupdf.Rect(margin - 4, y - 12, page_width - margin + 4, y + 5),
                                   color=(0.95, 0.97, 0.98), fill=(0.95, 0.97, 0.98))
                is_source = line.startswith("Source:") or line.startswith("Revision evidence:")
                if line and page.insert_text((margin, y), line, fontsize=9 if is_source else size,
                                             fontname="DraftText", color=muted if is_source else (0, 0, 0)) != 1:
                    raise ReportError(UNSUPPORTED_TEXT)
                y += line_height
        pdf.set_metadata({"title": "Discrepancy report draft"})
        return pdf.tobytes(garbage=4, deflate=True, no_new_id=True, use_objstms=1)


def _coordinates(db_path: Path, action_id: str, version: int = VERSION) -> tuple[str, str, Path]:
    # Use only a stable generated component, even if opening a legacy SQLite row.
    report_id = "DR-" + hashlib.sha256(action_id.encode("utf-8")).hexdigest()[:32]
    reference = f"reports/{report_id}-v{version}.pdf"
    root = db_path.resolve().parent
    path = root / reference
    if path.parent.resolve() != path.parent or path.is_symlink() or path.resolve() != path:
        raise ReportError(ARTIFACT_CONFLICT)
    return report_id, reference, path


def _hash_file(path: Path) -> str:
    if not path.is_file():
        raise ReportError(ARTIFACT_CONFLICT)
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _publish(path: Path, content: bytes, digest: str) -> None:
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".stage", delete=False) as stream:
            staged = Path(stream.name)
            try:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
                # Windows rename and POSIX hard linking both publish atomically
                # and reject an existing destination.
                if os.name == "nt":
                    os.rename(staged, path)
                else:
                    os.link(staged, path)
            except FileExistsError:
                pass
            finally:
                stream.close()
                staged.unlink(missing_ok=True)
    if _hash_file(path) != digest:
        raise ReportError(ARTIFACT_CONFLICT)


def create_draft(con, db_path: Path, decision, action) -> str:
    """Publish a complete PDF and insert immutable metadata in the caller's transaction."""
    try:
        report_id, reference, path = _coordinates(db_path, action["id"])
        findings = prepare_findings(decision["recommendation_json"], decision["package_id"],
                                    decision["recommendation"])
        content = render_pdf(report_id, VERSION, findings)
        digest = hashlib.sha256(content).hexdigest()
        _publish(path, content, digest)
    except ReportError:
        raise
    except (OSError, RuntimeError, ValueError, pymupdf.mupdf.FzErrorBase) as exc:
        raise ReportError(WRITE_ERROR) from exc
    result = con.execute(
        """INSERT INTO report_versions (
               report_id, version, action_id, verification_id, output_ref, sha256,
               decision, decision_reviewer, decision_role, decision_timestamp
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (report_id, VERSION, action["id"], decision["verification_id"], reference, digest,
         decision["decision"], decision["reviewer"], decision["role"], decision["timestamp"]),
    )
    if result.rowcount != 1:
        raise sqlite3.IntegrityError("report draft was not recorded")
    return reference


def require_valid_draft(con, db_path: Path, action) -> None:
    """Check a completed action against its immutable metadata and canonical PDF."""
    row = con.execute(
        "SELECT * FROM report_versions WHERE action_id = ? AND verification_id = ? AND version = ?",
        (action["id"], action["verification_id"], VERSION),
    ).fetchone()
    if row is None or row["output_ref"] != action["output_ref"]:
        raise ReportError(ARTIFACT_UNAVAILABLE)
    _require_matching_pdf(db_path, row)


def _report_pdf_path(db_path: Path, row) -> Path:
    report_id, reference, path = _coordinates(db_path, row["action_id"], row["version"])
    if row["report_id"] != report_id or row["output_ref"] != reference or not path.is_file():
        raise ReportError(ARTIFACT_UNAVAILABLE)
    return path


def _require_matching_pdf(db_path: Path, row) -> None:
    try:
        if _hash_file(_report_pdf_path(db_path, row)) != row["sha256"]:
            raise ReportError(ARTIFACT_UNAVAILABLE)
    except (OSError, RuntimeError, ValueError) as exc:
        raise ReportError(ARTIFACT_UNAVAILABLE) from exc


def _current_version(con, verification_id: str):
    row = con.execute(
        "SELECT * FROM current_report_versions WHERE verification_id = ?", (verification_id,),
    ).fetchone()
    if row is not None:
        if row["version"] == VERSION and row["draft_ref"] != row["output_ref"]:
            raise ReportError(ARTIFACT_UNAVAILABLE)
        return row
    if con.execute("SELECT 1 FROM verifications WHERE id = ?", (verification_id,)).fetchone() is None:
        raise KeyError(verification_id)
    raise ReportError(REPORT_NOT_READY)


def _require_exact_version(row, report_id: str, version: int, sha256: str) -> None:
    if type(version) is not int or (report_id, version, sha256) != (row["report_id"], row["version"], row["sha256"]):
        raise ReportError(REPORT_CHANGED)


def preview_report(db_path: Path, verification_id: str, report_id: str, version: int, sha256: str) -> bytes:
    """Return only the current, verified PDF bytes for the requested report tuple."""
    if not store.is_workstation_db(db_path):
        raise ValueError("Report review requires the workstation database.")
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN")
        row = _current_version(con, verification_id)
        _require_exact_version(row, report_id, version, sha256)
        return _read_matching_pdf(db_path, row)


def _read_matching_pdf(db_path: Path, row) -> bytes:
    try:
        content = _report_pdf_path(db_path, row).read_bytes()
    except (OSError, RuntimeError, ValueError) as exc:
        raise ReportError(ARTIFACT_UNAVAILABLE) from exc
    # Return the bytes checked here. Reopening the path could serve a different file.
    if hashlib.sha256(content).hexdigest() != row["sha256"]:
        raise ReportError(ARTIFACT_UNAVAILABLE)
    return content


def _review_record(con, row) -> dict:
    approval = con.execute(
        "SELECT reviewer, role, approved_at FROM report_approvals "
        "WHERE report_id = ? AND version = ? AND sha256 = ?",
        (row["report_id"], row["version"], row["sha256"]),
    ).fetchone()
    pending = store.pending_report_revision(con, row["report_id"], row["version"]) is not None
    dispatched = store.supplier_dispatch_confirmed(con, row["verification_id"])
    blocked = con.execute(
        "SELECT 1 FROM payment_ledger WHERE verification_id = ? AND outcome = 'PAYMENT_BLOCKED'",
        (row["verification_id"],),
    ).fetchone() is not None
    return {
        "verification_id": row["verification_id"],
        "report_id": row["report_id"],
        "version": row["version"],
        "sha256": row["sha256"],
        "rejection": {"decision": row["decision"], "reviewer": row["decision_reviewer"],
                      "role": row["decision_role"], "timestamp": row["decision_timestamp"]},
        "approval": dict(approval) if approval is not None else None,
        "revision_pending": pending,
        "dispatched": dispatched,
        "communication_eligible": (
            approval is not None and blocked and not pending and not dispatched
            and workflow.status(con, row["verification_id"]) == workflow.AWAITING_DISPATCH
        ),
    }


def current_report(db_path: Path, verification_id: str) -> dict:
    """Return verified metadata for choosing the exact report to review."""
    if not store.is_workstation_db(db_path):
        raise ValueError("Report review requires the workstation database.")
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN")
        row = _current_version(con, verification_id)
        _require_matching_pdf(db_path, row)
        return _review_record(con, row)


def _require_workflow(con, verification_id, *allowed):
    tables = {r["name"] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "smtp_transmissions" in tables and con.execute(
        "SELECT 1 FROM smtp_transmissions WHERE verification_id=? AND status IN ('RESERVED','UNCERTAIN','ACCEPTED')",
        (verification_id,),
    ).fetchone():
        raise ReportError("An SMTP transmission is pending, uncertain or accepted; report changes are blocked.")
    try:
        return workflow.require(con, verification_id, *allowed)
    except ValueError as exc:
        raise ReportError(str(exc)) from exc


def approve_report(
    db_path: Path, verification_id: str, report_id: str, version: int, sha256: str, *, reviewer: str, role: str,
) -> dict:
    """Approve an exact current PDF once and keep the first manager's sign-off."""
    if role != "manager" or not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("Report approval requires a named simulated manager.")
    if not store.is_workstation_db(db_path):
        raise ValueError("Report approval requires the workstation database.")
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        row = _current_version(con, verification_id)
        _require_exact_version(row, report_id, version, sha256)
        _require_matching_pdf(db_path, row)
        record = _review_record(con, row)
        if record["revision_pending"]:
            raise ReportError(REVISION_PENDING)
        if record["approval"] is None:
            _require_workflow(con, verification_id, workflow.AWAITING_APPROVAL)
            result = con.execute(
                "INSERT INTO report_approvals (report_id, version, sha256, reviewer, role, approved_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (report_id, version, sha256, reviewer.strip(), role, store._now()),
            )
            if result.rowcount != 1:
                raise sqlite3.IntegrityError("report approval was not recorded")
            record = _review_record(con, row)
        return record


def require_communication_eligible(con, db_path: Path, verification_id: str, report_id: str,
                                   version: int, sha256: str):
    """Validate the exact current artifact inside a future communication operation's transaction."""
    row, record = _approved_communication_report(con, db_path, verification_id, report_id, version, sha256)
    if not record["communication_eligible"]:
        raise ReportError("Supplier communication requires a current approved report without a pending revision or dispatch.")
    return row


def _approved_communication_report(con, db_path: Path, verification_id: str, report_id: str,
                                   version: int, sha256: str):
    if not store.is_workstation_db(db_path):
        raise ReportError("Supplier communication requires the workstation database.")
    row = _current_version(con, verification_id)
    _require_exact_version(row, report_id, version, sha256)
    _require_matching_pdf(db_path, row)
    record = _review_record(con, row)
    if record["approval"] is None or record["revision_pending"]:
        raise ReportError("Supplier communication requires a current approved report without a pending revision or dispatch.")
    if not record["dispatched"]:
        _require_workflow(con, verification_id, workflow.AWAITING_DISPATCH)
        if not record["communication_eligible"]:
            raise ReportError("Supplier communication requires a recorded payment block.")
    return row, record
