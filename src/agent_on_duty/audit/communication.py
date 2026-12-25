"""Export an approved report locally and record a human's separate dispatch confirmation."""

import hashlib
import re
import sqlite3
import unicodedata
from contextlib import closing, contextmanager
from email import policy
from email.headerregistry import Address
from email.message import EmailMessage
from pathlib import Path

from agent_on_duty.audit import reports, store

RECIPIENT = "SUPPLIER_RECIPIENT_CONFIRMED"
EXPORTED = "SUPPLIER_EMAIL_DRAFT_EXPORTED"
DISPATCHED = "SUPPLIER_DISPATCH_CONFIRMED"
RECIPIENT_REQUIRED = "Confirm the supplier recipient for this report version first."
RECIPIENT_CHANGED = "The submitted recipient does not match the confirmed recipient."
EXPORT_REQUIRED = "Generate a local email draft for this approved report first."
EXPORT_CHANGED = "The submitted email draft does not match the recorded export."
EXPORT_UNAVAILABLE = "The local email draft is missing, unreadable or has changed."
EXPORT_CONFLICT = "A local email draft already exists with different contents. Review the artifact."
EXPORT_WRITE_ERROR = "The local email draft could not be saved. Check workstation storage and retry."

_ATOM = r"[A-Za-z0-9!#$%&'*+/=?^_\x60{|}~-]+"
_LOCAL = re.compile(rf"{_ATOM}(?:\.{_ATOM})*", re.ASCII)
_DOMAIN_LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", re.ASCII)


def _address(recipient: str) -> str:
    value = recipient.strip(" ")
    local, sep, domain = value.partition("@")
    labels = domain.split(".")
    if (len(value) > 254 or not sep or len(local) > 64 or not _LOCAL.fullmatch(local)
            or len(labels) < 2 or not all(_DOMAIN_LABEL.fullmatch(label) for label in labels)
            or not any(char.isalpha() for char in labels[-1])):
        raise reports.ReportError("Enter one valid supplier email address.")
    return f"{local}@{domain.lower()}"


@contextmanager
def _transaction(db_path, *, reviewer=None, role=None, write=False):
    if not store.is_workstation_db(db_path):
        raise reports.ReportError("Supplier communication requires the workstation database.")
    if write:
        _require_actor(reviewer, role)
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield con


def _require_actor(reviewer, role):
    if role not in ("manager", "procurement") or not isinstance(reviewer, str) or not reviewer.strip():
        raise reports.ReportError("A named manager or procurement reviewer is required.")


def _records(con, row):
    return {entry["event_type"]: entry for entry in con.execute(
        "SELECT * FROM supplier_communications WHERE report_id = ? AND version = ?",
        (row["report_id"], row["version"]),
    )}


def _public(entry, *fields) -> dict | None:
    if entry is None:
        return None
    return {key: entry[key] for key in ("reviewer", "role", "created_at", *fields)}


def _state(con, row):
    records = _records(con, row)
    tables = {r["name"] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    transmission = None
    if "smtp_transmissions" in tables:
        sent = con.execute("SELECT status,detail,message_id FROM smtp_transmissions WHERE verification_id=?",
                           (row["verification_id"],)).fetchone()
        transmission = dict(sent) if sent else None
    return {
        "report_id": row["report_id"], "version": row["version"], "sha256": row["sha256"],
        "eligible": reports._review_record(con, row)["communication_eligible"],
        "recipient": _public(records.get(RECIPIENT), "recipient"),
        "export": _public(records.get(EXPORTED), "export_sha256"),
        "dispatch": _public(records.get(DISPATCHED), "recipient", "export_sha256", "dispatch_reference"),
        "transmission": transmission,
    }


def communication_state(db_path: Path, verification_id: str) -> dict:
    with _transaction(db_path) as con:
        row = reports._current_version(con, verification_id)
        reports._require_matching_pdf(db_path, row)
        return _state(con, row)


def _record(con, row, kind, recipient, reviewer, role, *, ref=None, digest=None, dispatch_reference=None):
    result = con.execute(
        """INSERT INTO supplier_communications
           (report_id, version, report_sha256, verification_id, event_type, recipient, reviewer,
            role, created_at, output_ref, export_sha256, dispatch_reference)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (row["report_id"], row["version"], row["sha256"], row["verification_id"], kind, recipient,
         reviewer.strip(), role, store._now(), ref, digest, dispatch_reference),
    )
    if result.rowcount != 1:
        raise sqlite3.IntegrityError("supplier communication was not recorded")


def confirm_recipient(db_path, verification_id, target, *, reviewer, role, recipient, confirmed):
    if confirmed is not True:
        raise reports.ReportError("Explicitly confirm that you verified the supplier recipient.")
    recipient = _address(recipient)
    with _transaction(db_path, reviewer=reviewer, role=role, write=True) as con:
        row = reports.require_communication_eligible(con, db_path, verification_id, *target)
        prior = _records(con, row).get(RECIPIENT)
        if prior is None:
            _record(con, row, RECIPIENT, recipient, reviewer, role)
        elif prior["recipient"] != recipient:
            raise reports.ReportError("A different recipient is already confirmed for this version.")
        return _state(con, row)


def _require_recipient(records, recipient):
    confirmed = records.get(RECIPIENT)
    if confirmed is None:
        raise reports.ReportError(RECIPIENT_REQUIRED)
    if confirmed["recipient"] != recipient:
        raise reports.ReportError(RECIPIENT_CHANGED)


def _coordinates(db_path, row) -> tuple[str, Path]:
    _, pdf_ref, pdf_path = reports._coordinates(db_path, row["action_id"], row["version"])
    path = pdf_path.with_suffix(".eml")
    if path.is_symlink() or path.resolve() != path:
        raise reports.ReportError(EXPORT_CONFLICT)
    return Path(pdf_ref).with_suffix(".eml").as_posix(), path


def _email_bytes(con, row, recipient, pdf, pdf_name, *, message_id=None, sender=None, unsent=True) -> bytes:
    from agent_on_duty.audit import revisions

    edits = revisions._published_fields(con, row)
    invoice = edits.get("invoice_number", {}).get("value")
    supplier = edits.get("supplier_name", {}).get("value")
    currency = edits.get("currency", {}).get("value")
    identity = f"{row['report_id']}:{row['version']}:{row['sha256']}:{recipient}"
    message = EmailMessage(policy=policy.SMTP)
    if sender:
        message["From"] = Address(addr_spec=sender)
    message["To"] = Address(addr_spec=recipient)
    message["Subject"] = (f"Invoice {invoice} — discrepancy report {row['report_id']} v{row['version']}"
                          if invoice else f"Discrepancy report {row['report_id']} v{row['version']}")
    message["Message-ID"] = message_id or f"<aod-report-{hashlib.sha256(identity.encode('utf-8')).hexdigest()}@local.agent-on-duty>"
    if unsent:
        message["X-Unsent"] = "1"

    saved = con.execute("SELECT recommendation_json, package_id, recommendation FROM verifications WHERE id=?",
                        (row["verification_id"],)).fetchone()
    findings = reports.prepare_findings(saved["recommendation_json"], saved["package_id"], saved["recommendation"])
    held = con.execute("SELECT 1 FROM payment_ledger WHERE verification_id=? AND outcome='PAYMENT_BLOCKED'",
                       (row["verification_id"],)).fetchone() is not None
    lines = [f"Dear {supplier}," if supplier else "Dear Supplier,", "",
             f"Our procurement review identified invoice discrepancies in report {row['report_id']} (version {row['version']}).",
             "The verified findings are:"]
    for number, finding in enumerate(findings, 1):
        lines += [f"{number}. {reports.FINDING_LABELS[finding.flag]}",
                  f"   Item: {reports._display(finding.item_no)}",
                  f"   Expected: {reports._display(finding.expected)}",
                  f"   Actual: {reports._display(finding.actual)}"]
        if finding.amount is not None:
            suffix = f" {currency}" if currency else " (currency not verified in the saved report)"
            lines.append(f"   Discrepancy impact: {finding.amount}{suffix}")
        for document, page in finding.sources:
            lines.append(f"   Source: {document} (page {page})")
    if not findings:
        lines.append("No structured findings were available in the saved verification.")
    lines += [""]
    if held:
        lines += ["Payment hold: payment remains blocked while this discrepancy is under review.", ""]
    requested = edits.get("corrective_actions", {}).get("value")
    lines += [requested if requested else "Please provide a corrected invoice or supporting clarification addressing the findings above.",
              "", f"The approved discrepancy report {row['report_id']} (version {row['version']}) is attached.",
              "", "Regards,", "Procurement Department", "Agent on Duty"]
    message.set_content("\n".join(lines) + "\n")
    message.add_attachment(pdf, maintype="application", subtype="pdf", filename=pdf_name)
    message.set_boundary("aod-" + hashlib.sha256(identity.encode("utf-8")).hexdigest())
    return message.as_bytes()


def _attachment_name(row) -> str:
    return f"Discrepancy_Report_{row['report_id']}_v{row['version']}.pdf"


def _read_export(db_path, row, entry) -> tuple[str, bytes]:
    try:
        reference, path = _coordinates(db_path, row)
        if entry["output_ref"] != reference or not path.is_file():
            raise reports.ReportError(EXPORT_UNAVAILABLE)
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != entry["export_sha256"]:
            raise reports.ReportError(EXPORT_UNAVAILABLE)
        return path.name, content
    except (OSError, RuntimeError, ValueError) as exc:
        raise reports.ReportError(EXPORT_UNAVAILABLE) from exc


def _require_export(records, recipient, digest):
    _require_recipient(records, recipient)
    exported = records.get(EXPORTED)
    if exported is None:
        raise reports.ReportError(EXPORT_REQUIRED)
    if exported["recipient"] != recipient or exported["export_sha256"] != digest:
        raise reports.ReportError(EXPORT_CHANGED)
    return exported


def export_email_draft(db_path, verification_id, target, *, reviewer, role, recipient):
    recipient = _address(recipient)
    with _transaction(db_path, reviewer=reviewer, role=role, write=True) as con:
        row = reports.require_communication_eligible(con, db_path, verification_id, *target)
        records = _records(con, row)
        _require_recipient(records, recipient)
        if EXPORTED in records:
            _read_export(db_path, row, records[EXPORTED])
            return _state(con, row)
        pdf = reports._read_matching_pdf(db_path, row)
        try:
            reference, path = _coordinates(db_path, row)
            content = _email_bytes(con, row, recipient, pdf, _attachment_name(row))
            digest = hashlib.sha256(content).hexdigest()
            reports._publish(path, content, digest)
        except reports.ReportError as exc:
            raise reports.ReportError(EXPORT_CONFLICT) from exc
        except (OSError, RuntimeError, ValueError) as exc:
            raise reports.ReportError(EXPORT_WRITE_ERROR) from exc
        _record(con, row, EXPORTED, recipient, reviewer, role, ref=reference, digest=digest)
        return _state(con, row)


def download_email_draft(db_path, verification_id, target, *, reviewer, role, recipient,
                         export_sha256) -> tuple[str, bytes]:
    _require_actor(reviewer, role)
    recipient = _address(recipient)
    with _transaction(db_path) as con:
        row = reports.require_communication_eligible(con, db_path, verification_id, *target)
        exported = _require_export(_records(con, row), recipient, export_sha256)
        return _read_export(db_path, row, exported)


def confirm_dispatch(db_path, verification_id, target, *, reviewer, role, recipient, export_sha256,
                     confirmed, dispatch_reference=None):
    if confirmed is not True:
        raise reports.ReportError("Explicitly confirm that you already dispatched the report outside the app.")
    recipient = _address(recipient)
    if dispatch_reference is not None:
        dispatch_reference = dispatch_reference.strip() or None
        if dispatch_reference and (len(dispatch_reference) > 240
                                   or any(unicodedata.category(char).startswith("C") for char in dispatch_reference)):
            raise reports.ReportError("Enter a single-line dispatch reference of up to 240 characters.")
    with _transaction(db_path, reviewer=reviewer, role=role, write=True) as con:
        if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='smtp_transmissions'").fetchone():
            prior = con.execute("SELECT status FROM smtp_transmissions WHERE verification_id=?", (verification_id,)).fetchone()
            if prior:
                raise reports.ReportError("SMTP transmission is already reserved or recorded; manual dispatch is blocked.")
        row, state = reports._approved_communication_report(con, db_path, verification_id, *target)
        records = _records(con, row)
        prior = records.get(DISPATCHED)
        if state["dispatched"] and prior is None:
            raise reports.ReportError("Dispatch has already been confirmed.")
        exported = _require_export(records, recipient, export_sha256)
        _read_export(db_path, row, exported)
        if prior is None:
            _record(con, row, DISPATCHED, recipient, reviewer, role, ref=exported["output_ref"],
                    digest=export_sha256, dispatch_reference=dispatch_reference)
        elif prior["dispatch_reference"] != dispatch_reference:
            raise reports.ReportError("Dispatch has already been confirmed with a different reference.")
        return _state(con, row)
