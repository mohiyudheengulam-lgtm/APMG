"""Verify that the workstation preview serves only the exact reviewable report."""

import hashlib
from contextlib import closing

import pytest

from agent_on_duty.audit import reports, store
from test_post_decision_actions import rows, save
from test_report_approval import approval_events, draft, target
from test_workflow_api import MANAGER, http


def test_preview_is_inline_exact_and_workstation_scoped(http):
    client, db = http
    vid, report = draft(db)
    other, _ = draft(db)
    path = f"/api/verifications/{vid}/report/preview"
    response = client.get(path, params=target(report))
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == f'inline; filename="{report["report_id"]}-v1.pdf"'
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert str(db.parent) not in str(response.headers)
    assert response.content.startswith(b"%PDF-")
    assert hashlib.sha256(response.content).hexdigest() == report["sha256"]
    assert client.get(path, params=target(report) | {"source": "benchmark"}).status_code == 403
    assert client.get(f"/api/verifications/{other}/report/preview", params=target(report)).status_code == 409
    assert client.get(path, params=target(report) | {"report_id": "../../outside.pdf"}).status_code == 422
    assert client.get(path, params={"version": 1}).status_code == 422
    assert not approval_events(db)


def test_preview_rejects_missing_report_and_verification(http):
    client, db = http
    _, report = draft(db)
    for vid, status in ((save(db), 409), ("unknown", 404)):
        response = client.get(f"/api/verifications/{vid}/report/preview", params=target(report))
        assert response.status_code == status and response.headers["content-type"].startswith("application/json")


@pytest.mark.parametrize("damage", ["missing", "corrupt"])
def test_preview_integrity_error_is_safe(http, damage):
    client, db = http
    vid, report = draft(db)
    version, = rows(db, "report_versions")
    path = db.parent / version["output_ref"]
    if damage == "missing":
        path.unlink()
    else:
        path.write_bytes(b"synthetic damaged report")
    response = client.get(f"/api/verifications/{vid}/report/preview", params=target(report))
    assert response.status_code == 409 and response.json()["detail"] == reports.ARTIFACT_UNAVAILABLE
    assert str(path) not in response.text


def test_newer_version_invalidates_an_older_preview_and_keeps_approval_history(http):
    client, db = http
    vid, original = draft(db)
    base = f"/api/verifications/{vid}/report"
    first_pdf = client.get(base + "/preview", params=target(original))
    assert first_pdf.status_code == 200
    first_approval = client.post(base + "/approval", json=MANAGER | target(original))
    assert first_approval.status_code == 200

    # Seed a newer immutable version in the fixture, independent of any revision API.
    initial, = rows(db, "report_versions")
    report_id, output_ref, path = reports._coordinates(db, initial["action_id"], version=2)
    pdf = reports.render_pdf(report_id, 2, ())
    path.write_bytes(pdf)
    with closing(store.connect(db)) as con, con:
        con.execute(
            """INSERT INTO report_versions
               SELECT report_id, 2, action_id, verification_id, ?, ?, decision, decision_reviewer,
                      decision_role, decision_timestamp FROM report_versions WHERE version = 1""",
            (output_ref, hashlib.sha256(pdf).hexdigest()),
        )

    assert client.get(base + "/preview", params=target(original)).json()["detail"] == reports.REPORT_CHANGED
    assert client.post(base + "/approval", json=MANAGER | target(original)).status_code == 409
    current = client.get(base).json()
    assert (current["version"], current["approval"]) == (2, None)
    wrong_hash = target(current) | {"sha256": original["sha256"]}
    assert client.get(base + "/preview", params=wrong_hash).status_code == 409
    assert client.get(base + "/preview", params=target(current)).content == pdf
    assert (db.parent / initial["output_ref"]).read_bytes() == first_pdf.content
    new_approval = client.post(base + "/approval", json=MANAGER | target(current) | {"reviewer": "Second manager"})
    assert new_approval.status_code == 200 and new_approval.json()["approval"]["reviewer"] == "Second manager"
    assert rows(db, "report_approvals") == [
        target(original) | first_approval.json()["approval"],
        target(current) | new_approval.json()["approval"],
    ]
    assert len(approval_events(db)) == 2
