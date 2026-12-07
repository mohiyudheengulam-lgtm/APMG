"""Verify the manager request, proposal, publication and evidence boundaries."""

import hashlib
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier

import pymupdf
import pytest

from agent_on_duty.audit import actions, reports, revisions, store
from agent_on_duty.schemas import Decision
from test_post_decision_actions import db, rows, save
from test_report_approval import approve_draft, target
from test_workflow_api import MANAGER, http

EDITOR = {"role": "procurement", "reviewer": "Preparing buyer"}
SOURCE = [{"document": "synthetic.pdf", "page": 1}]
REASON = "Clarify the supplier-facing instructions"
NOTES = {"notes": {"value": "Please review the surcharge with your invoice team."}}


def report_fixture(db, flagged=True):
    vid = save(db, flagged=flagged)
    actions.decide_and_run(db, vid, Decision.REJECTED, "Rejecting manager", role="manager")
    return vid, reports.current_report(db, vid)


def exact(record):
    return record["report_id"], record["version"], record["sha256"]


def request(db, vid, report):
    return revisions.request_revision(db, vid, exact(report), **MANAGER, reason=REASON)


def prepare(db, vid, report, edits=NOTES, proposal_id=None):
    return revisions.prepare_revision(db, vid, exact(report), **EDITOR, proposal_id=proposal_id,
                                      edits=revisions.RevisionEdits.model_validate(edits))


def publish(db, vid, report, proposal):
    return revisions.publish_revision(db, vid, exact(report), **MANAGER, proposal_id=proposal)


def communication(db, vid, report):
    with closing(store.connect(db)) as con, con:
        con.execute("BEGIN")
        return reports.require_communication_eligible(con, db, vid, *exact(report))


def test_revision_api_preserves_findings_and_history(http):
    client, db = http
    vid, original = report_fixture(db)
    approve_draft(db, vid, original)
    assert communication(db, vid, original)["version"] == 1
    base = f"/api/verifications/{vid}/report"
    revision = base + "/revision"
    first_pdf = client.get(base + "/preview", params=target(original)).content
    before = {name: rows(db, name) for name in ("decisions", "actions", "payment_ledger", "verifications")}
    body = target(original) | MANAGER
    assert client.post(revision + "/request", json=body | EDITOR | {"reason": REASON}).status_code == 403
    assert client.post(revision + "/request", json=body | {"reason": "  "}).status_code == 422
    assert client.post(revision + "/proposal", json=body | EDITOR | {"edits": NOTES}).status_code == 409
    requested = client.post(revision + "/request", json=body | {"reason": REASON})
    assert requested.status_code == 200 and requested.json()["request"]["reason"] == REASON
    assert client.post(revision + "/request", json=body | {"reason": REASON}).json() == requested.json()
    assert client.get(revision).json()["citations"] == SOURCE
    with pytest.raises(reports.ReportError, match="pending revision"):
        communication(db, vid, original)
    assert client.get(base).json()["approval"]["reviewer"] == "Approving manager"
    assert client.get(base).json()["communication_eligible"] is False
    assert client.post(base + "/approval", json=body).status_code == 409

    factual = {"supplier_name": "Vendor Example", "invoice_number": "INV-001",
               "po_number": "PO-002", "currency": "EUR"}
    edits = {field: {"value": value, "evidence": SOURCE} for field, value in factual.items()}
    edits.update(NOTES | {"corrective_actions": {"value": "Send the supporting charge calculation."}})
    response = client.post(revision + "/proposal", json=body | EDITOR | {"edits": edits})
    assert response.status_code == 200
    proposal = response.json()["proposal"]
    assert proposal["editor"] == EDITOR["reviewer"] and proposal["role"] == EDITOR["role"]
    assert set(proposal["changes"]) == set(edits)
    assert client.post(revision + "/proposal", json=body | EDITOR | {"edits": edits}).json() == response.json()
    payload = {"proposal_id": proposal["id"]}
    assert client.post(revision + "/publish", json=body | EDITOR | payload).status_code == 403
    assert client.post(revision + "/publish?source=benchmark", json=body | payload).status_code == 403
    response = client.post(revision + "/publish", json=body | payload)
    assert response.status_code == 200
    revised = response.json()
    assert (revised["version"], revised["approval"], revised["communication_eligible"]) == (2, None, False)
    assert client.post(revision + "/publish", json=body | payload).json() == revised
    assert client.post(base + "/approval", json=body).status_code == 409
    assert client.get(base + "/preview", params=target(original)).status_code == 409
    pdf = client.get(base + "/preview", params=target(revised)).content
    assert revised["sha256"] == hashlib.sha256(pdf).hexdigest() != original["sha256"]
    with pymupdf.open(stream=pdf) as document:
        text = "".join(page.get_text() for page in document)
    for expected in (*factual.values(), "Discrepancy impact: 98.11", "Source: synthetic.pdf (page 1)",
                     "Revision evidence: synthetic.pdf (page 1)", "Send the supporting charge calculation."):
        assert expected in text
    initial = next(row for row in rows(db, "report_versions") if row["version"] == 1)
    assert (db.parent / initial["output_ref"]).read_bytes() == first_pdf
    assert all(rows(db, name) == saved for name, saved in before.items())
    assert [row["version"] for row in rows(db, "report_approvals")] == [1]
    with pytest.raises(reports.ReportError, match="current approved"):
        communication(db, vid, revised)
    assert client.post(base + "/approval", json=MANAGER | target(revised)).status_code == 200
    assert communication(db, vid, revised)["version"] == 2
    saved, = rows(db, "report_revision_requests")
    assert (saved["parent_version"], saved["reason"], saved["published_proposal_id"], saved["published_by"]) == (
        1, REASON, proposal["id"], MANAGER["reviewer"],
    )
    kinds = [row["event_type"] for row in rows(db, "workflow_events")]
    assert kinds.count("REPORT_REVISION_REQUESTED") == kinds.count("REPORT_REVISION_PUBLISHED") == 1


@pytest.mark.parametrize(("edits", "status"), [
    ({"findings": {"value": "Alter findings"}}, 422),
    ({"expected": {"value": "999"}}, 422),
    ({"supplier_name": {"value": "Unknown vendor"}}, 409),
    ({"invoice_number": {"value": "INV-1", "evidence": [{"document": "synthetic.pdf", "page": 2}]}}, 409),
    ({"currency": {"value": "EURO", "evidence": SOURCE}}, 409),
    ({"notes": {"value": r"Read C:\private\document.txt"}}, 409),
])
def test_protected_and_unsupported_edits_are_rejected(http, edits, status):
    client, db = http
    vid, report = report_fixture(db)
    request(db, vid, report)
    response = client.post(f"/api/verifications/{vid}/report/revision/proposal",
                           json=EDITOR | target(report) | {"edits": edits})
    assert response.status_code == status and rows(db, "report_revision_proposals") == []


def test_changed_package_file_cannot_supply_factual_evidence(http):
    from agent_on_duty import api

    client, db = http
    vid, report = report_fixture(db, flagged=False)
    request(db, vid, report)
    changed = api.PACKAGES / "SYN" / "synthetic.pdf"
    changed.parent.mkdir(parents=True)
    changed.write_bytes(b"synthetic replacement package")
    base = f"/api/verifications/{vid}/report/revision"
    assert client.get(base).json()["citations"] == []
    assert client.post(base + "/proposal", json=EDITOR | target(report) | {
        "edits": {"supplier_name": {"value": "Vendor", "evidence": SOURCE}},
    }).status_code == 409
    assert prepare(db, vid, report)["proposal"]


def test_proposal_compare_and_swap_and_concurrent_publication(db):
    vid, report = report_fixture(db)
    request(db, vid, report)
    first = prepare(db, vid, report)["proposal"]
    second = prepare(db, vid, report, NOTES | {"corrective_actions": {"value": "Explain the fee."}},
                     proposal_id=first["id"])["proposal"]
    assert first["id"] != second["id"]
    with pytest.raises(reports.ReportError, match="proposed edits have changed"):
        prepare(db, vid, report, proposal_id=None, edits={"notes": {"value": "Overwrite"}})
    with pytest.raises(reports.ReportError, match="proposed edits have changed"):
        publish(db, vid, report, first["id"])
    barrier = Barrier(2)

    def run():
        barrier.wait(timeout=15)
        return publish(db, vid, report, second["id"])

    with ThreadPoolExecutor(max_workers=2) as executor:
        one, two = executor.submit(run), executor.submit(run)
        assert one.result(timeout=30) == two.result(timeout=30)
    assert sorted(row["version"] for row in rows(db, "report_versions")) == [1, 2]
    assert sum(row["event_type"] == "REPORT_REVISION_PUBLISHED" for row in rows(db, "workflow_events")) == 1


def test_publish_failure_leaves_parent_and_recovers_exact_orphan(db, monkeypatch):
    vid, report = report_fixture(db)
    request(db, vid, report)
    proposal = prepare(db, vid, report)["proposal"]

    def fail(*args):
        raise OSError("private local path")

    with monkeypatch.context() as ctx:
        ctx.setattr(reports, "_publish", fail)
        with pytest.raises(reports.ReportError, match="existing report is still available"):
            publish(db, vid, report, proposal["id"])
    assert reports.current_report(db, vid)["version"] == 1
    assert revisions.revision_state(db, vid)["proposal"] == proposal
    with closing(store.connect(db)) as con, con:
        con.execute("""CREATE TRIGGER reject_revision_event BEFORE INSERT ON workflow_events
                       WHEN NEW.event_type = 'REPORT_REVISION_PUBLISHED'
                       BEGIN SELECT RAISE(ABORT, 'synthetic event failure'); END""")
    with pytest.raises(sqlite3.IntegrityError, match="synthetic event failure"):
        publish(db, vid, report, proposal["id"])
    active, = rows(db, "report_versions")
    assert active["version"] == 1 and rows(db, "report_revision_requests")[0]["published_at"] is None
    path = reports._coordinates(db, active["action_id"], version=2)[2]
    original = path.read_bytes()
    with pytest.raises(reports.ReportError, match="publication must be recovered"):
        prepare(db, vid, report, edits={"notes": {"value": "Different edit"}}, proposal_id=proposal["id"])
    with closing(store.connect(db)) as con, con:
        con.execute("DROP TRIGGER reject_revision_event")
    assert publish(db, vid, report, proposal["id"])["sha256"] == hashlib.sha256(original).hexdigest()
    assert path.read_bytes() == original
    assert rows(db, "payment_ledger")[0]["outcome"] == "PAYMENT_BLOCKED"
    assert rows(db, "decisions")[0]["decision"] == "REJECTED"


def test_conflicting_future_file_and_confirmed_dispatch_fail_closed(db):
    vid, report = report_fixture(db)
    request(db, vid, report)
    proposal = prepare(db, vid, report)["proposal"]
    version, = rows(db, "report_versions")
    path = reports._coordinates(db, version["action_id"], version=2)[2]
    path.write_bytes(b"synthetic conflict")
    with pytest.raises(reports.ReportError, match="conflicts"):
        publish(db, vid, report, proposal["id"])
    assert path.read_bytes() == b"synthetic conflict"
    with closing(store.connect(db)) as con, con:
        con.execute(
            """INSERT INTO workflow_events (verification_id, action_id, event_type, attempt, actor, role,
                                            created_at, outcome, output_ref)
               VALUES (?, ?, 'SUPPLIER_DISPATCH_CONFIRMED', 99, 'Fixture manager', 'manager', ?, 'DONE', ?)""",
            (vid, version["action_id"], store._now(), version["output_ref"]),
        )
    assert revisions.revision_state(db, vid)["dispatched"] is True
    for attempt in (lambda: request(db, vid, report), lambda: prepare(db, vid, report),
                    lambda: publish(db, vid, report, proposal["id"])):
        with pytest.raises(reports.ReportError, match="dispatch is confirmed"):
            attempt()
    assert rows(db, "report_versions") == [version]


def test_later_revision_inherits_edits_and_may_clear_a_fact(db):
    vid, original = report_fixture(db)
    request(db, vid, original)
    first = prepare(db, vid, original, NOTES | {"invoice_number": {"value": "INV-OLD", "evidence": SOURCE}})
    v2 = publish(db, vid, original, first["proposal"]["id"])
    request(db, vid, v2)
    second = prepare(db, vid, v2, {"invoice_number": {"value": None},
                                   "corrective_actions": {"value": "Confirm the current invoice reference."}})
    v3 = publish(db, vid, v2, second["proposal"]["id"])
    state = revisions.revision_state(db, vid)
    assert state["version"] == v3["version"] == 3
    assert set(state["fields"]) == {"notes", "corrective_actions"}
    stored = [json.loads(row["changes_json"]) for row in rows(db, "report_revision_proposals")]
    assert stored[1]["invoice_number"]["value"] is None
