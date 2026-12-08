"""Connect the verified M3 stages through one synthetic workstation case."""

import hashlib
import sqlite3
from contextlib import closing
from email import policy
from email.parser import BytesParser

import pymupdf

from agent_on_duty.audit import communication
from test_discrepancy_reports import fixture_recommendation, save_report_evidence
from test_post_decision_actions import rows
from test_report_approval import target
from test_report_communication import BUYER, RECIPIENT
from test_workflow_api import MANAGER, http


def _json_ok(response):
    assert response.status_code == 200, response.text
    return response.json()


def _pdf_text(content):
    with pymupdf.open(stream=content) as document:
        return "".join(page.get_text() for page in document)


def test_workstation_rejection_to_manual_dispatch(http):
    client, db = http
    vid = save_report_evidence(db, fixture_recommendation(source="Receipt.pdf"))
    base = f"/api/verifications/{vid}"
    report = base + "/report"
    revision = report + "/revision"
    supplier = report + "/communication"

    pending = _json_ok(client.get(base + "/actions"))
    assert pending["decision_eligible"] and pending["actions"] == []
    rejected = _json_ok(client.post(base + "/decision", json=MANAGER | {"decision": "REJECTED"}))
    assert rejected["decision"] == "REJECTED"
    outcomes = {action["type"]: action for action in rejected["actions"]}
    assert outcomes["BLOCK_PAYMENT"]["ledger"]["outcome"] == "PAYMENT_BLOCKED"
    assert outcomes["DRAFT_DISCREPANCY_REPORT"]["status"] == "DONE"

    financial_snapshot = {name: rows(db, name) for name in ("decisions", "actions", "payment_ledger")}
    verification, = rows(db, "verifications")
    assert verification.pop("workflow_status") == "REPORT_AWAITING_APPROVAL"

    first = _json_ok(client.get(report))
    assert first["version"] == 1 and first["approval"] is None
    first_target = target(first)
    original_response = client.get(report + "/preview", params=first_target)
    assert original_response.status_code == 200
    original_pdf = original_response.content
    assert hashlib.sha256(original_pdf).hexdigest() == first["sha256"]
    protected_text = (
        "Łódź 001", "Expected: 0.0000", "Actual: 99.123456789012345678901234567890",
        "Discrepancy impact: 0.00", "Discrepancy impact: -5.1200",
        "Source: Receipt.pdf (page 12)", "Source: Eintrag.pdf (page 2)", "Source: Contrat.pdf (page 9)",
        "Actual: Not recorded", "Purchase order number: Unverified in saved evidence",
    )
    original_text = _pdf_text(original_pdf)
    assert all(value in original_text for value in protected_text)
    assert "Invoice number: Unverified in saved evidence" in original_text
    assert "Internal private note" not in original_text
    original_approval = _json_ok(client.post(report + "/approval", json=first_target | MANAGER))["approval"]

    request = _json_ok(client.post(revision + "/request", json=first_target | MANAGER | {
        "reason": "Add the buyer's verified invoice identifier and supplier instructions",
    }))
    assert request["request"]["requested_by"] == MANAGER["reviewer"]
    assert _json_ok(client.get(report))["communication_eligible"] is False
    edits = {
        "invoice_number": {"value": "SYN-INV-204", "evidence": [{"document": "Receipt.pdf", "page": 12}]},
        "corrective_actions": {"value": "Please review the listed discrepancies."},
    }
    proposal = _json_ok(client.post(revision + "/proposal", json=first_target | BUYER | {"edits": edits}))["proposal"]
    revised = _json_ok(client.post(revision + "/publish", json=first_target | MANAGER | {"proposal_id": proposal["id"]}))
    revised_target = target(revised)
    assert revised["version"] == 2 and revised["approval"] is None
    assert revised["sha256"] != first["sha256"]
    preserved, = rows(db, "report_approvals")
    assert preserved["version"] == 1 and preserved["sha256"] == first["sha256"]
    assert preserved["approved_at"] == original_approval["approved_at"]
    assert client.get(report + "/preview", params=first_target).status_code == 409
    assert client.post(report + "/approval", json=first_target | MANAGER).status_code == 409

    response = client.get(report + "/preview", params=revised_target)
    assert response.status_code == 200
    revised_pdf = response.content
    revised_text = _pdf_text(revised_pdf)
    assert hashlib.sha256(revised_pdf).hexdigest() == revised["sha256"]
    assert all(value in revised_text for value in protected_text)
    assert "Invoice number: SYN-INV-204" in revised_text
    assert "Revision evidence: Receipt.pdf (page 12)" in revised_text
    assert "Please review the listed discrepancies." in revised_text
    payload = revised_target | {"recipient": RECIPIENT}
    assert client.post(supplier + "/export", json=payload | BUYER).status_code == 409
    approved = _json_ok(client.post(report + "/approval", json=revised_target | MANAGER))
    assert approved["approval"]["reviewer"] == MANAGER["reviewer"]
    confirmed = _json_ok(client.post(supplier + "/recipient", json=payload | BUYER | {"confirmed": True}))
    assert confirmed["recipient"]["recipient"] == RECIPIENT

    exported = _json_ok(client.post(supplier + "/export", json=payload | BUYER))
    assert exported["dispatch"] is None
    export_hash = exported["export"]["export_sha256"]
    recorded_export = next(row for row in rows(db, "supplier_communications")
                           if row["event_type"] == communication.EXPORTED)
    local_email = (db.parent / recorded_export["output_ref"]).read_bytes()
    bound_export = payload | {"export_sha256": export_hash}
    download = client.post(supplier + "/download", json=bound_export | BUYER)
    assert download.status_code == 200 and download.content == local_email
    assert hashlib.sha256(local_email).hexdigest() == export_hash
    email = BytesParser(policy=policy.default).parsebytes(local_email)
    pdf_attachment, = email.iter_attachments()
    assert str(email["To"]) == RECIPIENT and email["X-Unsent"] == "1"
    assert pdf_attachment.get_payload(decode=True) == revised_pdf

    assert financial_snapshot == {name: rows(db, name) for name in financial_snapshot}
    assert rows(db, "verifications")[0]["workflow_status"] == "REPORT_APPROVED_AWAITING_DISPATCH"

    dispatch = _json_ok(client.post(supplier + "/dispatch", json=bound_export | BUYER | {
        "confirmed": True, "dispatch_reference": "Synthetic A20 attestation",
    }))
    assert dispatch["dispatch"]["reviewer"] == BUYER["reviewer"] and not dispatch["eligible"]
    assert client.post(revision + "/request", json=revised_target | MANAGER | {"reason": "After dispatch"}).status_code == 409

    workflow_url = f"/api/workflows/{vid}"
    persisted = _json_ok(client.get(workflow_url))
    assert persisted["status"] == "AWAITING_CORRECTED_INVOICE"
    assert persisted["report"]["dispatch"]["dispatch_reference"] == "Synthetic A20 attestation"
    history = _json_ok(client.get(workflow_url + "/history"))
    assert [event["new_status"] for event in history if event["new_status"]] == [
        "REPORT_DRAFT_PENDING", "REPORT_AWAITING_APPROVAL", "REPORT_APPROVED_AWAITING_DISPATCH",
        "REPORT_DRAFT_PENDING", "REPORT_AWAITING_APPROVAL", "REPORT_APPROVED_AWAITING_DISPATCH",
        "AWAITING_CORRECTED_INVOICE",
    ]
    assert all(event["new_status"] is None for event in history if event["event_type"] == communication.EXPORTED)
    for operation in ("correction", "reopen", "authorization-replacement"):
        assert client.post(workflow_url + "/" + operation, json=MANAGER).status_code == 404
    assert client.post(base + "/decision", json=MANAGER | {"decision": "OVERRIDDEN", "override_reason": "Reopen"}).status_code == 409
    assert _json_ok(client.get(workflow_url)) == persisted
    assert _json_ok(client.get(workflow_url + "/history")) == history

    # Read the committed state through an independent read-only connection.
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as reopened:
        versions = reopened.execute(
            "SELECT version, sha256, output_ref FROM report_versions WHERE verification_id = ? ORDER BY version", (vid,),
        ).fetchall()
        assert [(version, digest) for version, digest, _ in versions] == [(1, first["sha256"]), (2, revised["sha256"])]
        assert [(db.parent / ref).read_bytes() for _, _, ref in versions] == [original_pdf, revised_pdf]
        assert reopened.execute(
            "SELECT version FROM report_approvals WHERE report_id = ? ORDER BY version", (revised["report_id"],),
        ).fetchall() == [(1,), (2,)]
        assert reopened.execute(
            """SELECT version, report_sha256, recipient, export_sha256 FROM supplier_communications
               WHERE verification_id = ? AND event_type = ?""", (vid, communication.DISPATCHED),
        ).fetchall() == [(2, revised["sha256"], RECIPIENT, export_hash)]
        ordered_events = reopened.execute(
            "SELECT event_type FROM workflow_events WHERE verification_id = ? AND event_type NOT IN ('ACTION_OUTCOME', 'DECISION_RECORDED') "
            "ORDER BY rowid", (vid,),
        ).fetchall()
        assert [event for event, in ordered_events] == [
            "REPORT_APPROVED", "REPORT_REVISION_REQUESTED", "REPORT_REVISION_PUBLISHED", "REPORT_APPROVED",
            communication.RECIPIENT, communication.EXPORTED, communication.DISPATCHED,
        ]
    assert financial_snapshot == {name: rows(db, name) for name in financial_snapshot}

    final, = rows(db, "verifications")
    assert final.pop("workflow_status") == "AWAITING_CORRECTED_INVOICE"
    assert final == verification
