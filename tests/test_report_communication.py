"""Synthetic recipient, local email artifact, and manual dispatch checks."""

import hashlib
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from email import policy
from email.parser import BytesParser
from threading import Barrier

import pytest

from agent_on_duty.audit import communication, reports, store
from agent_on_duty.audit import smtp_dispatch
from agent_on_duty.audit import actions
from agent_on_duty.schemas import Decision
from test_post_decision_actions import db, rows, save
from test_report_approval import approve_draft, target
from test_report_revisions import exact, prepare, publish, report_fixture, request
from test_workflow_api import MANAGER, http

BUYER = {"reviewer": "Synthetic buyer", "role": "procurement"}
RECIPIENT = "supplier+test@example.test"


def approved(db):
    vid, report = report_fixture(db)
    return vid, approve_draft(db, vid, report)


def confirm(db, vid, report, actor=BUYER):
    return communication.confirm_recipient(db, vid, exact(report), **actor, recipient=RECIPIENT, confirmed=True)


def export(db, vid, report, actor=BUYER):
    return communication.export_email_draft(db, vid, exact(report), **actor, recipient=RECIPIENT)


def dispatch(db, vid, report, digest, actor=BUYER, **extra):
    return communication.confirm_dispatch(db, vid, exact(report), **actor, recipient=RECIPIENT,
                                          export_sha256=digest, confirmed=True, **extra)


def recorded(db, kind):
    return [row for row in rows(db, "supplier_communications") if row["event_type"] == kind]


def events(db, kind):
    return [row for row in rows(db, "workflow_events") if row["event_type"] == kind]


def test_email_attachment_and_dispatch_are_separate_api_operations(http):
    client, db = http
    vid, report = approved(db)
    base = f"/api/verifications/{vid}/report"
    url = base + "/communication"
    payload = target(report) | {"recipient": RECIPIENT}
    before = {name: rows(db, name) for name in ("decisions", "actions", "payment_ledger", "verifications")}
    assert client.get(url).json()["recipient"] is None
    assert client.post(url + "/export", json=payload | BUYER).status_code == 409
    response = client.post(url + "/recipient", json=payload | BUYER | {"confirmed": True})
    assert response.status_code == 200 and response.json()["recipient"]["reviewer"] == BUYER["reviewer"]
    assert client.post(url + "/recipient", json=payload | MANAGER | {"confirmed": True}).json() == response.json()
    assert client.post(url + "/recipient", json=payload | BUYER | {
        "confirmed": True, "recipient": "other@example.test",
    }).status_code == 409
    assert client.post(url + "/dispatch", json=payload | MANAGER | {
        "confirmed": True, "export_sha256": "0" * 64,
    }).status_code == 409

    response = client.post(url + "/export", json=payload | MANAGER)
    assert response.status_code == 200
    exported = response.json()
    assert exported["export"]["reviewer"] == MANAGER["reviewer"] and exported["dispatch"] is None
    assert client.post(url + "/export", json=payload | BUYER).json() == exported
    assert not events(db, communication.DISPATCHED)
    artifact = payload | {"export_sha256": exported["export"]["export_sha256"]}
    download = client.post(url + "/download", json=artifact | BUYER)
    assert download.status_code == 200 and download.headers["content-type"] == "message/rfc822"
    assert download.headers["cache-control"] == "no-store"
    assert download.headers["content-disposition"] == f'attachment; filename="{report["report_id"]}-v1.eml"'
    assert hashlib.sha256(download.content).hexdigest() == artifact["export_sha256"]
    message = BytesParser(policy=policy.default).parsebytes(download.content)
    assert str(message["To"]) == RECIPIENT and message["X-Unsent"] == "1"
    assert message["From"] is None and message["Bcc"] is None
    assert str(message["Subject"]).startswith(f"Discrepancy report {report['report_id']} v1")
    email_body = message.get_body().get_content()
    assert "Dear Supplier," in email_body
    assert "Payment hold: payment remains blocked" in email_body
    assert "Expected:" in email_body and "Actual:" in email_body and "Discrepancy impact:" in email_body
    assert "currency not verified in the saved report" in email_body
    assert "Procurement Department" in email_body and "Agent on Duty" in email_body
    assert "Rejecting manager" not in message.get_body().get_content()
    attachment, = message.iter_attachments()
    assert attachment.get_content_type() == "application/pdf"
    assert attachment.get_filename() == f"Discrepancy_Report_{report['report_id']}_v1.pdf"
    assert attachment.get_payload(decode=True) == client.get(base + "/preview", params=target(report)).content
    saved, = recorded(db, communication.EXPORTED)
    assert saved["report_sha256"] == report["sha256"]
    assert (db.parent / saved["output_ref"]).read_bytes() == download.content
    assert all(rows(db, name) == data for name, data in before.items())

    assert client.post(url + "/dispatch", json=artifact | BUYER | {"confirmed": False}).status_code == 409
    assert client.post(url + "/dispatch", json=artifact | BUYER | {
        "confirmed": True, "export_sha256": "0" * 64,
    }).status_code == 409
    assert client.post(url + "/dispatch", json=artifact | BUYER | {
        "confirmed": True, "recipient": "other@example.test",
    }).status_code == 409
    attestation = artifact | BUYER | {"confirmed": True, "dispatch_reference": "Synthetic manual reference"}
    response = client.post(url + "/dispatch", json=attestation)
    assert response.status_code == 200 and response.json()["eligible"] is False
    assert response.json()["dispatch"]["role"] == "procurement"
    assert response.json()["dispatch"]["dispatch_reference"] == "Synthetic manual reference"
    assert client.post(url + "/dispatch", json=attestation | MANAGER).json() == response.json()
    assert client.post(url + "/dispatch", json=attestation | {"dispatch_reference": "Changed"}).status_code == 409
    dispatch_row, = recorded(db, communication.DISPATCHED)
    assert (dispatch_row["version"], dispatch_row["report_sha256"], dispatch_row["recipient"],
            dispatch_row["export_sha256"]) == (report["version"], report["sha256"], RECIPIENT, artifact["export_sha256"])
    assert len(events(db, communication.RECIPIENT)) == len(events(db, communication.EXPORTED)) == 1
    event, = events(db, communication.DISPATCHED)
    assert (event["actor"], event["role"], event["created_at"]) == (
        dispatch_row["reviewer"], dispatch_row["role"], dispatch_row["created_at"],
    )
    assert client.post(url + "/download", json=artifact | BUYER).status_code == 409
    assert client.post(url + "/export", json=payload | BUYER).status_code == 409
    assert client.post(base + "/revision/request", json=target(report) | MANAGER | {"reason": "Synthetic"}).status_code == 409
    assert rows(db, "verifications") == [
        before["verifications"][0] | {"workflow_status": "AWAITING_CORRECTED_INVOICE"}
    ]
    assert all(rows(db, name) == before[name] for name in ("decisions", "actions", "payment_ledger"))


def test_email_template_uses_only_manager_approved_metadata(db):
    vid, first = approved(db)
    request(db, vid, first)
    refs = [{"document": "synthetic.pdf", "page": 1}]
    proposal = prepare(db, vid, first, {
        "supplier_name": {"value": "Verified Supplier Ltd", "evidence": refs},
        "invoice_number": {"value": "INV-SYN-42", "evidence": refs},
        "currency": {"value": "EUR", "evidence": refs},
        "corrective_actions": {"value": "Please send the corrected invoice.", "evidence": []},
    })
    current = publish(db, vid, first, proposal["proposal"]["id"])
    current = approve_draft(db, vid, current)
    confirm(db, vid, current)
    with closing(store.connect(db)) as con:
        con.execute("BEGIN")
        row = reports._current_version(con, vid)
        pdf = reports._read_matching_pdf(db, row)
        content = communication._email_bytes(con, row, RECIPIENT, pdf,
                                             communication._attachment_name(row), unsent=False)
    message = BytesParser(policy=policy.default).parsebytes(content)
    body = message.get_body().get_content()
    assert str(message["Subject"]) == f"Invoice INV-SYN-42 — discrepancy report {current['report_id']} v2"
    assert "Dear Verified Supplier Ltd," in body
    assert "Discrepancy impact: 98.11 EUR" in body
    assert "Please send the corrected invoice." in body
    assert "currency not verified" not in body


@pytest.mark.parametrize("recipient", [
    "two@example.test,other@example.test", "Name <supplier@example.test>",
    "supplier@example.test\r\nBcc: other@example.test", "x..y@example.test",
    "supplier@-example.test", "supplier@local", "supplier@127.0.0.1",
])
def test_invalid_recipient_format_is_rejected(db, recipient):
    vid, report = approved(db)
    with pytest.raises(reports.ReportError, match="valid supplier email"):
        communication.confirm_recipient(db, vid, exact(report), **MANAGER, recipient=recipient, confirmed=True)
    assert rows(db, "supplier_communications") == []


def test_approval_workstation_and_named_role_are_required(http):
    client, db = http
    vid, report = report_fixture(db)
    path = f"/api/verifications/{vid}/report/communication"
    body = target(report) | MANAGER | {"recipient": RECIPIENT, "confirmed": True}
    assert client.post(path + "/recipient", json=body).status_code == 409
    approve_draft(db, vid, report)
    for changed, status in (
        ({"confirmed": False}, 409), ({"confirmed": 1}, 422),
        ({"reviewer": "  "}, 422), ({"role": "vendor"}, 422), ({"sha256": "0" * 64}, 409),
    ):
        assert client.post(path + "/recipient", json=body | changed).status_code == status
    for operation, extra in (("recipient", {}), ("export", {}), ("download", {"export_sha256": "0" * 64}),
                             ("dispatch", {"export_sha256": "0" * 64})):
        base = body if operation in ("recipient", "dispatch") else {k: v for k, v in body.items() if k != "confirmed"}
        assert client.post(path + "/" + operation + "?source=benchmark", json=base | extra).status_code == 403
        assert client.post(path + "/" + operation, json=base | extra | {"role": "vendor"}).status_code == 422
    assert rows(db, "supplier_communications") == []


def test_pending_revision_blocks_export_and_dispatch_and_new_version_needs_its_own_recipient(db):
    vid, report = approved(db)
    confirm(db, vid, report)
    saved = export(db, vid, report)
    digest = saved["export"]["export_sha256"]
    request(db, vid, report)
    for operation in (lambda: confirm(db, vid, report), lambda: export(db, vid, report),
                      lambda: dispatch(db, vid, report, digest)):
        with pytest.raises(reports.ReportError, match="pending revision"):
            operation()
    current = publish(db, vid, report, prepare(db, vid, report)["proposal"]["id"])
    approve_draft(db, vid, current)
    with pytest.raises(reports.ReportError, match="stale or mismatched"):
        dispatch(db, vid, report, digest)
    with pytest.raises(reports.ReportError, match="Confirm the supplier recipient"):
        export(db, vid, current)
    assert communication.communication_state(db, vid)["export"] is None
    confirm(db, vid, current)
    assert export(db, vid, current)["export"]["export_sha256"] != digest
    assert len(recorded(db, communication.EXPORTED)) == 2
    assert not recorded(db, communication.DISPATCHED)


def test_smtp_send_reserves_and_records_success(db, monkeypatch):
    vid, report = approved(db)
    confirm(db, vid, report)
    monkeypatch.setenv("AOD_SMTP_ENABLED", "true")
    monkeypatch.setenv("AOD_SMTP_HOST", "loopback.test")
    monkeypatch.setenv("AOD_SMTP_FROM", "apmg@example.test")
    captured = {}
    def fake(host, port, sender, recipient, content):
        captured.update(host=host, recipient=recipient, content=content)
    result = smtp_dispatch.send(db, vid, exact(report), reviewer="Authorized manager", role="manager",
                                recipient=RECIPIENT, transport=fake)
    assert result["status"] == "ACCEPTED"
    assert captured["recipient"] == RECIPIENT
    sent_message = BytesParser(policy=policy.default).parsebytes(captured["content"])
    assert str(sent_message["From"]) == "apmg@example.test"
    assert str(sent_message["Message-ID"]) == result["message_id"]
    sent_attachment, = sent_message.iter_attachments()
    assert sent_attachment.get_filename() == f"Discrepancy_Report_{report['report_id']}_v1.pdf"
    assert hashlib.sha256(sent_attachment.get_payload(decode=True)).hexdigest() == report["sha256"]
    assert "Payment hold" in sent_message.get_body().get_content()
    with store.connect(db) as con:
        row = con.execute("SELECT status,report_sha256,recipient,message_id FROM smtp_transmissions").fetchone()
        assert row["status"] == "ACCEPTED" and row["report_sha256"] == report["sha256"]
        assert row["recipient"] == RECIPIENT and result["message_id"] == row["message_id"]
    with pytest.raises(smtp_dispatch.DispatchError, match="transmission already exists"):
        smtp_dispatch.send(db, vid, exact(report), reviewer="Authorized manager", role="manager",
                           recipient=RECIPIENT, transport=fake)


def test_smtp_definitive_failure_allows_fresh_checked_retry(db, monkeypatch):
    vid, report = approved(db)
    confirm(db, vid, report)
    for key, value in {"AOD_SMTP_ENABLED": "true", "AOD_SMTP_HOST": "relay.test",
                       "AOD_SMTP_FROM": "agent@example.test"}.items():
        monkeypatch.setenv(key, value)
    def rejected(*_args):
        raise smtp_dispatch.smtplib.SMTPRecipientsRefused({RECIPIENT: (550, b"rejected")})
    failed = smtp_dispatch.send(db, vid, exact(report), reviewer="Authorized manager", role="manager",
                                recipient=RECIPIENT, transport=rejected)
    assert failed["status"] == "FAILED"
    retried = smtp_dispatch.send(db, vid, exact(report), reviewer="Authorized manager", role="manager",
                                 recipient=RECIPIENT, transport=lambda *_: None)
    assert retried["status"] == "ACCEPTED" and retried["message_id"] != failed["message_id"]


def test_smtp_uncertain_requires_evidence_reconciliation_before_retry(db, monkeypatch):
    vid, report = approved(db)
    confirm(db, vid, report)
    for key, value in {"AOD_SMTP_ENABLED": "true", "AOD_SMTP_HOST": "relay.test",
                       "AOD_SMTP_FROM": "agent@example.test"}.items():
        monkeypatch.setenv(key, value)
    uncertain = smtp_dispatch.send(db, vid, exact(report), reviewer="Authorized manager", role="manager",
                                   recipient=RECIPIENT, transport=lambda *_: (_ for _ in ()).throw(TimeoutError()))
    assert uncertain["status"] == "UNCERTAIN"
    with pytest.raises(smtp_dispatch.DispatchError, match="reconcile"):
        smtp_dispatch.send(db, vid, exact(report), reviewer="Authorized manager", role="manager",
                           recipient=RECIPIENT, transport=lambda *_: None)
    outcome = smtp_dispatch.reconcile(db, vid, reviewer="Authorized manager", role="manager",
        outcome="NOT_ACCEPTED", evidence="Gmail relay log ref synthetic-123 confirms no queued message")
    assert outcome["status"] == "FAILED"
    retried = smtp_dispatch.send(db, vid, exact(report), reviewer="Authorized manager", role="manager",
                                 recipient=RECIPIENT, transport=lambda *_: None)
    assert retried["status"] == "ACCEPTED"


def test_smtp_api_requires_header_token_and_workstation_only(http, monkeypatch):
    client, db = http
    vid, report = approved(db)
    confirm(db, vid, report)
    path = f"/api/verifications/{vid}/report/communication/send"
    body = target(report) | MANAGER | {"recipient": RECIPIENT}
    monkeypatch.setenv("AOD_MANAGER_TOKEN", "synthetic-manager-secret")
    assert client.post(path, json=body).status_code == 403
    assert client.post(path, json=body, headers={"Authorization": "Bearer wrong"}).status_code == 403
    assert client.post(path + "?source=benchmark", json=body,
                       headers={"Authorization": "Bearer synthetic-manager-secret"}).status_code == 403
    # Correct authorization reaches the default-disabled transport without attempting SMTP.
    monkeypatch.delenv("AOD_SMTP_ENABLED", raising=False)
    response = client.post(path, json=body,
                           headers={"Authorization": "Bearer synthetic-manager-secret"})
    assert response.status_code == 409 and "disabled" in response.json()["detail"]


def test_smtp_uncertain_acceptance_reconciliation_closes_workflow(db, monkeypatch):
    vid, report = approved(db)
    confirm(db, vid, report)
    for key, value in {"AOD_SMTP_ENABLED": "true", "AOD_SMTP_HOST": "relay.test",
                       "AOD_SMTP_FROM": "agent@example.test"}.items():
        monkeypatch.setenv(key, value)
    smtp_dispatch.send(db, vid, exact(report), reviewer="Authorized manager", role="manager",
        recipient=RECIPIENT, transport=lambda *_: (_ for _ in ()).throw(TimeoutError()))
    result = smtp_dispatch.reconcile(db, vid, reviewer="Authorized manager", role="manager",
        outcome="ACCEPTED", evidence="Gmail relay log ref synthetic-accepted-987 confirms queue id")
    assert result["status"] == "ACCEPTED"
    assert rows(db, "verifications")[0]["workflow_status"] == "AWAITING_CORRECTED_INVOICE"
    with pytest.raises(smtp_dispatch.DispatchError, match="Only reserved or uncertain"):
        smtp_dispatch.reconcile(db, vid, reviewer="Authorized manager", role="manager",
            outcome="NOT_ACCEPTED", evidence="Contradictory synthetic relay evidence reference")


def test_report_approval_without_recorded_payment_block_is_ineligible(db):
    vid = save(db, flagged=True)
    store.approve(db, vid, Decision.REJECTED, "Synthetic manager", workflow_role="manager")
    draft = next(row for row in rows(db, "actions") if row["action_type"] == reports.ACTION_TYPE)
    actions.retry_action(db, vid, draft["id"], **MANAGER)
    report = reports.current_report(db, vid)
    assert report["approval"] is None and not report["communication_eligible"]
    with pytest.raises(reports.ReportError, match="REPORT_DRAFT_PENDING"):
        approve_draft(db, vid, report)
    assert not rows(db, "report_approvals")


@pytest.mark.parametrize("damage", ["pdf", "email", "missing-email"])
def test_integrity_gates_export_retry_download_and_dispatch(db, damage):
    vid, report = approved(db)
    confirm(db, vid, report)
    digest = export(db, vid, report)["export"]["export_sha256"]
    row, = rows(db, "report_versions")
    saved, = recorded(db, communication.EXPORTED)
    path = db.parent / (row["output_ref"] if damage == "pdf" else saved["output_ref"])
    if damage == "missing-email":
        path.unlink()
    else:
        path.write_bytes(b"synthetic damage")
    for operation in (
        lambda: export(db, vid, report), lambda: dispatch(db, vid, report, digest),
        lambda: communication.download_email_draft(db, vid, exact(report), **BUYER, recipient=RECIPIENT,
                                                    export_sha256=digest),
    ):
        with pytest.raises(reports.ReportError, match="missing, unreadable or has changed"):
            operation()
    assert not recorded(db, communication.DISPATCHED)


def test_concurrent_export_and_manual_confirmation_deduplicate(db):
    vid, report = approved(db)
    confirm(db, vid, report)

    def race(callback):
        barrier = Barrier(2)

        def run(actor):
            barrier.wait(timeout=15)
            return callback(actor)

        with ThreadPoolExecutor(max_workers=2) as pool:
            a, b = pool.submit(run, BUYER), pool.submit(run, MANAGER)
            first = a.result(timeout=30)
            assert first == b.result(timeout=30)
            return first

    digest = race(lambda actor: export(db, vid, report, actor))["export"]["export_sha256"]
    assert race(lambda actor: dispatch(db, vid, report, digest, actor))["dispatch"]
    assert len(recorded(db, communication.EXPORTED)) == len(events(db, communication.EXPORTED)) == 1
    assert len(recorded(db, communication.DISPATCHED)) == len(events(db, communication.DISPATCHED)) == 1


def test_staged_export_recovers_from_database_failure_and_never_overwrites(db, monkeypatch):
    vid, report = approved(db)
    confirm(db, vid, report)
    row, = rows(db, "report_versions")
    _, path = communication._coordinates(db, row)

    def fail_write(*args):
        raise OSError("private path")

    with monkeypatch.context() as ctx:
        ctx.setattr(reports, "_publish", fail_write)
        with pytest.raises(reports.ReportError, match="could not be saved"):
            export(db, vid, report)
    path.write_bytes(b"synthetic conflict")
    with pytest.raises(reports.ReportError, match="different contents"):
        export(db, vid, report)
    assert path.read_bytes() == b"synthetic conflict"
    path.unlink()
    with closing(store.connect(db)) as con, con:
        con.execute("""CREATE TRIGGER test_export_audit_failure BEFORE INSERT ON workflow_events
                       WHEN NEW.event_type = 'SUPPLIER_EMAIL_DRAFT_EXPORTED' BEGIN SELECT RAISE(IGNORE); END""")
    with pytest.raises(sqlite3.IntegrityError, match="event was not recorded"):
        export(db, vid, report)
    pdf_attachment_draft = path.read_bytes()
    assert recorded(db, communication.EXPORTED) == events(db, communication.EXPORTED) == []
    with closing(store.connect(db)) as con, con:
        con.execute("DROP TRIGGER test_export_audit_failure")
    assert export(db, vid, report)["export"]["export_sha256"] == hashlib.sha256(pdf_attachment_draft).hexdigest()
    assert path.read_bytes() == pdf_attachment_draft


def test_dispatch_audit_failure_rolls_back_record_and_can_retry(db):
    vid, report = approved(db)
    confirm(db, vid, report)
    digest = export(db, vid, report)["export"]["export_sha256"]
    with closing(store.connect(db)) as con, con:
        con.execute("""CREATE TRIGGER test_dispatch_audit_failure BEFORE INSERT ON workflow_events
                       WHEN NEW.event_type = 'SUPPLIER_DISPATCH_CONFIRMED' BEGIN SELECT RAISE(ABORT, 'fixture failure'); END""")
    with pytest.raises(sqlite3.IntegrityError, match="fixture failure"):
        dispatch(db, vid, report, digest)
    assert not recorded(db, communication.DISPATCHED)
    assert reports.current_report(db, vid)["dispatched"] is False
    with closing(store.connect(db)) as con, con:
        con.execute("DROP TRIGGER test_dispatch_audit_failure")
    assert dispatch(db, vid, report, digest)["dispatch"]["reviewer"] == BUYER["reviewer"]


def test_legacy_manager_event_table_migrates_with_rows_triggers_and_keys(db, monkeypatch):
    columns = store.WORKFLOW_EVENT_COLUMNS
    start = columns.index("    role TEXT NOT NULL")
    end = columns.index("    created_at", start)
    legacy = columns[:start] + "    role TEXT NOT NULL CHECK (role = 'manager'),\n" + columns[end:]
    with monkeypatch.context() as ctx:
        ctx.setattr(store, "_upgrade_workflow_event_roles", lambda con: None)
        ctx.setattr(store, "WORKFLOW_SCHEMA", store.WORKFLOW_SCHEMA.replace(columns, legacy, 1))
        vid, report = approved(db)
        before = rows(db, "workflow_events")
        with closing(store.connect(db)) as con, con:
            con.execute("CREATE INDEX retained_event_index ON workflow_events (verification_id)")
    assert rows(db, "workflow_events") == before
    confirm(db, vid, report)
    assert events(db, communication.RECIPIENT)[0]["role"] == "procurement"
    with closing(store.connect(db)) as con, con:
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []
        assert con.execute("SELECT 1 FROM sqlite_master WHERE name = 'retained_event_index'").fetchone()
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            con.execute("DELETE FROM workflow_events")
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            con.execute(
                """INSERT INTO workflow_events
                   (verification_id, action_id, event_type, attempt, actor, role, created_at, outcome, error, output_ref)
                   SELECT verification_id, action_id, 'ACTION_OUTCOME', 99, 'Buyer', 'procurement',
                          created_at, 'DONE', NULL, output_ref FROM workflow_events LIMIT 1"""
            )
    assert rows(db, "workflow_events")[:len(before)] == before
