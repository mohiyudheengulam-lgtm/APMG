"""Explicit, protected SMTP transmission for an approved supplier report."""
import hashlib
import os
import smtplib
import ssl
import uuid
from datetime import datetime, timezone
from contextlib import closing

from agent_on_duty.audit import communication, reports, store, workflow


class DispatchError(ValueError):
    pass


def enabled():
    return os.getenv("AOD_SMTP_ENABLED", "").lower() == "true"


def _config():
    if not enabled():
        raise DispatchError("SMTP transmission is disabled.")
    host, sender = os.getenv("AOD_SMTP_HOST", "").strip(), os.getenv("AOD_SMTP_FROM", "").strip()
    if not host or not sender:
        raise DispatchError("SMTP host and sender must be configured.")
    return host, int(os.getenv("AOD_SMTP_PORT", "587")), sender


def _schema(con):
    con.execute("""CREATE TABLE IF NOT EXISTS smtp_transmissions (
      verification_id TEXT PRIMARY KEY, report_id TEXT NOT NULL, version INTEGER NOT NULL,
      report_sha256 TEXT NOT NULL, recipient TEXT NOT NULL, message_id TEXT NOT NULL UNIQUE,
      status TEXT NOT NULL CHECK(status IN ('RESERVED','ACCEPTED','FAILED','UNCERTAIN')),
      reviewer TEXT NOT NULL, detail TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
    con.execute("""CREATE TABLE IF NOT EXISTS smtp_transmission_events (
      id INTEGER PRIMARY KEY AUTOINCREMENT, verification_id TEXT NOT NULL, event TEXT NOT NULL,
      created_at TEXT NOT NULL, reviewer TEXT NOT NULL, detail TEXT)""")


def send(db_path, verification_id, target, *, reviewer, role, recipient, transport=None):
    if role != "manager" or not reviewer.strip():
        raise DispatchError("A protected manager authorization is required.")
    host, port, sender = _config()
    recipient = communication._address(recipient)
    now = datetime.now(timezone.utc).isoformat()
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        _schema(con)
        prior = con.execute("SELECT * FROM smtp_transmissions WHERE verification_id=?", (verification_id,)).fetchone()
        if prior and prior["status"] != "FAILED":
            raise DispatchError("A transmission already exists; reconcile its recorded outcome.")
        row = reports.require_communication_eligible(con, db_path, verification_id, *target)
        records = communication._records(con, row)
        communication._require_recipient(records, recipient)
        if communication.EXPORTED in records:
            raise DispatchError("A manual email draft was already exported; reconcile or retire that channel before SMTP sending.")
        if communication.DISPATCHED in records:
            raise DispatchError("A manual dispatch is already recorded.")
        pdf = reports._read_matching_pdf(db_path, row)
        message_id = f"<aod-{uuid.uuid4().hex}@local.agent-on-duty>"
        content = communication._email_bytes(con, row, recipient, pdf, communication._attachment_name(row),
                                             message_id=message_id, sender=sender, unsent=False)
        digest = hashlib.sha256(pdf).hexdigest()
        if prior:
            if (prior["report_id"], prior["version"], prior["report_sha256"], prior["recipient"]) != (row["report_id"], row["version"], row["sha256"], recipient):
                raise DispatchError("Failed transmission no longer matches the current approved report and recipient.")
            con.execute("UPDATE smtp_transmissions SET message_id=?,status='RESERVED',reviewer=?,detail=NULL,updated_at=? WHERE verification_id=? AND status='FAILED'", (message_id,reviewer,now,verification_id))
            event_detail = f"Retry reserved after definitive failure; prior Message-ID {prior['message_id']}"
        else:
            con.execute("INSERT INTO smtp_transmissions VALUES(?,?,?,?,?,?,?,?,?,?,?)", (verification_id,row['report_id'],row['version'],digest,recipient,message_id,'RESERVED',reviewer, None,now,now))
            event_detail = None
        con.execute("INSERT INTO smtp_transmission_events(verification_id,event,created_at,reviewer,detail) VALUES(?,?,?,?,?)", (verification_id,'RESERVED',now,reviewer,event_detail))
    try:
        if transport:
            transport(host, port, sender, recipient, content)
        else:
            with smtplib.SMTP(host, port, timeout=float(os.getenv('AOD_SMTP_TIMEOUT','15'))) as client:
                client.ehlo()
                client.starttls(context=ssl.create_default_context())
                client.ehlo()
                user, password = os.getenv('AOD_SMTP_USER'), os.getenv('AOD_SMTP_PASSWORD')
                if user and password:
                    client.login(user, password)
                client.sendmail(sender, [recipient], content)
    except smtplib.SMTPRecipientsRefused as exc:
        status, detail = 'FAILED', 'SMTP rejected the recipient.'
    except smtplib.SMTPResponseException as exc:
        status, detail = ('FAILED' if 400 <= exc.smtp_code < 500 or exc.smtp_code >= 500 else 'UNCERTAIN'), f"SMTP response {exc.smtp_code}."
    except Exception:
        status, detail = 'UNCERTAIN', 'Transmission outcome is uncertain; automatic retry is blocked.'
    else:
        status, detail = 'ACCEPTED', 'SMTP accepted the message; recipient delivery is not confirmed.'
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        con.execute("UPDATE smtp_transmissions SET status=?,detail=?,updated_at=? WHERE verification_id=? AND status='RESERVED'", (status,detail,datetime.now(timezone.utc).isoformat(),verification_id))
        con.execute("INSERT INTO smtp_transmission_events(verification_id,event,created_at,reviewer,detail) VALUES(?,?,?,?,?)", (verification_id,status,datetime.now(timezone.utc).isoformat(),reviewer,detail))
        if status == 'ACCEPTED':
            current = reports._current_version(con, verification_id)
            if (current['report_id'],current['version'],current['sha256']) != target:
                raise DispatchError("Report changed during transmission; evidence needs reconciliation.")
            v = con.execute("SELECT workflow_status FROM verifications WHERE id=?",(verification_id,)).fetchone()
            if v['workflow_status'] != workflow.CORRECTED_INVOICE:
                workflow.record_event(con, verification_id=verification_id, action_id=current['action_id'],
                    event_type='SUPPLIER_SMTP_ACCEPTED', actor=reviewer, role='manager',
                    timestamp=datetime.now(timezone.utc).isoformat(), output_ref=current['output_ref'],
                    previous_status=v['workflow_status'], new_status=workflow.CORRECTED_INVOICE,
                    reason='SMTP accepted the approved report; recipient delivery is unconfirmed',
                    operation_ref=f"smtp_transmissions:{verification_id}:{message_id}")
        return {"status":status,"message_id":message_id,"detail":detail}


def reconcile(db_path, verification_id, *, reviewer, role, outcome, evidence):
    if role != "manager" or not reviewer.strip():
        raise DispatchError("A protected manager authorization is required.")
    if outcome not in ("ACCEPTED", "NOT_ACCEPTED") or not isinstance(evidence, str) or len(evidence.strip()) < 12:
        raise DispatchError("Choose the evidenced relay outcome and provide a specific reference or summary (at least 12 characters).")
    now = datetime.now(timezone.utc).isoformat()
    with closing(store.connect(db_path)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        _schema(con)
        row = con.execute("SELECT * FROM smtp_transmissions WHERE verification_id=?", (verification_id,)).fetchone()
        if row is None or row["status"] not in ("RESERVED", "UNCERTAIN"):
            raise DispatchError("Only reserved or uncertain transmissions can be reconciled.")
        current = reports._current_version(con, verification_id)
        if (row["report_id"], row["version"], row["report_sha256"]) != (current["report_id"], current["version"], current["sha256"]):
            raise DispatchError("The report changed; stop and escalate this transmission for review.")
        status = "ACCEPTED" if outcome == "ACCEPTED" else "FAILED"
        detail = "Manager reconciliation: " + evidence.strip()
        con.execute("UPDATE smtp_transmissions SET status=?,reviewer=?,detail=?,updated_at=? WHERE verification_id=? AND status IN ('RESERVED','UNCERTAIN')", (status,reviewer,detail,now,verification_id))
        con.execute("INSERT INTO smtp_transmission_events(verification_id,event,created_at,reviewer,detail) VALUES(?,?,?,?,?)", (verification_id,status,now,reviewer,detail))
        if status == "ACCEPTED":
            state = con.execute("SELECT workflow_status FROM verifications WHERE id=?", (verification_id,)).fetchone()["workflow_status"]
            if state != workflow.CORRECTED_INVOICE:
                workflow.record_event(con, verification_id=verification_id, action_id=current["action_id"],
                    event_type="SUPPLIER_SMTP_ACCEPTED", actor=reviewer, role="manager", timestamp=now,
                    output_ref=current["output_ref"], previous_status=state, new_status=workflow.CORRECTED_INVOICE,
                    reason="Manager reconciled SMTP acceptance from relay evidence",
                    operation_ref=f"smtp_transmissions:{verification_id}:{row['message_id']}")
        return {"status":status,"message_id":row["message_id"],"detail":detail}
