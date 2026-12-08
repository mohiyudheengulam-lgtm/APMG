"""Verify exact-version manager approval and its durable audit record."""

import hashlib
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier

import pytest

from agent_on_duty.audit import actions, reports, revisions, store
from agent_on_duty.schemas import Decision
from test_post_decision_actions import approve, confirm, db, rows, save
from test_workflow_api import MANAGER, http


def draft(db):
    vid = save(db, flagged=True)
    actions.decide_and_run(db, vid, Decision.REJECTED, "Rejecting manager", role="manager")
    return vid, reports.current_report(db, vid)


def target(report):
    return {key: report[key] for key in ("report_id", "version", "sha256")}


def approve_draft(db, vid, report, reviewer="Approving manager", role="manager"):
    return reports.approve_report(db, vid, **target(report), reviewer=reviewer, role=role)


def revised_draft(db, vid, report):
    parent = (report["report_id"], report["version"], report["sha256"])
    revisions.request_revision(db, vid, parent, **MANAGER, reason="Update the supplier-facing notes")
    edits = revisions.RevisionEdits(notes=revisions.FieldEdit(value="Review the saved discrepancies."))
    proposal = revisions.prepare_revision(db, vid, parent, **MANAGER, proposal_id=None, edits=edits)
    return revisions.publish_revision(db, vid, parent, **MANAGER, proposal_id=proposal["proposal"]["id"])


def approval_events(db):
    return [event for event in rows(db, "workflow_events") if event["event_type"] == "REPORT_APPROVED"]


def test_manager_approval_is_persistent_separate_and_idempotent(db):
    vid, draft_state = draft(db)
    before = {table: rows(db, table) for table in ("decisions", "actions", "payment_ledger", "report_versions")}
    assert draft_state["approval"] is None
    result = approve_draft(db, vid, draft_state)
    assert reports.current_report(db, vid) == result
    assert approve_draft(db, vid, draft_state, reviewer="Second manager") == result
    assert result["rejection"] == {
        "decision": "REJECTED", "reviewer": "Rejecting manager", "role": "manager",
        "timestamp": before["decisions"][0]["timestamp"],
    }
    approval, = rows(db, "report_approvals")
    assert approval == target(draft_state) | result["approval"]
    assert approval["reviewer"] == "Approving manager" and approval["role"] == "manager"
    event, = approval_events(db)
    assert (event["actor"], event["created_at"], event["verification_id"], event["outcome"]) == (
        approval["reviewer"], approval["approved_at"], vid, "DONE",
    )
    initial_version, = before["report_versions"]
    assert (event["action_id"], event["output_ref"]) == (initial_version["action_id"], initial_version["output_ref"])
    assert all(rows(db, table) == saved for table, saved in before.items())
    with closing(store.connect(db)) as con:
        con.execute("PRAGMA foreign_keys = ON")
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("reviewer", "role"), [("Buyer", "procurement"), (" \t", "manager"), (None, "manager")])
def test_service_requires_named_manager(db, reviewer, role):
    vid, report = draft(db)
    with pytest.raises(ValueError, match="named simulated manager"):
        approve_draft(db, vid, report, reviewer=reviewer, role=role)
    assert rows(db, "report_approvals") == approval_events(db) == []


def test_api_can_read_and_approve_only_exact_owned_workstation_report(http):
    client, db = http
    vid, report = draft(db)
    other, _ = draft(db)
    url = f"/api/verifications/{vid}/report"
    body = MANAGER | target(report)
    assert client.get(url).json() == report
    assert client.post(url + "/approval", json=body | {"role": "procurement"}).status_code == 403
    assert client.post(url + "/approval", json=body | {"reviewer": "  "}).status_code == 422
    assert client.post(url + "/approval", json=body | {"version": True}).status_code == 422
    assert client.post(url + "/approval", json=body | {"sha256": "bad"}).status_code == 422
    assert client.get(url + "?source=benchmark").status_code == 403
    assert client.post(url + "/approval?source=benchmark", json=body).status_code == 403
    assert client.post(f"/api/verifications/{other}/report/approval", json=body).status_code == 409
    for changed in ({"version": 2}, {"sha256": "0" * 64}, {"report_id": "DR-" + "0" * 32}):
        response = client.post(url + "/approval", json=body | changed)
        assert response.status_code == 409 and response.json()["detail"] == reports.REPORT_CHANGED
    assert rows(db, "report_approvals") == approval_events(db) == []
    outcome = client.post(url + "/approval", json=body)
    assert outcome.status_code == 200 and outcome.json() == client.get(url).json()
    assert outcome.json()["approval"]["reviewer"] == MANAGER["reviewer"]
    assert "output_ref" not in outcome.json() and str(db.parent) not in outcome.text
    assert client.post(url + "/approval", json=body).json() == outcome.json()
    assert len(approval_events(db)) == 1


def test_api_rejects_missing_or_ineligible_report(http):
    client, db = http
    _, report = draft(db)
    body = MANAGER | target(report)
    assert client.get("/api/verifications/unknown/report").status_code == 404
    undecided, pending, approved = save(db), save(db, flagged=True), save(db)
    approve(db, pending, Decision.REJECTED)
    actions.decide_and_run(db, approved, Decision.APPROVED, "Payment manager",
                           role="manager", confirmation=confirm(approved))
    for vid in (undecided, pending, approved):
        url = f"/api/verifications/{vid}/report"
        assert client.get(url).status_code == 409
        response = client.post(url + "/approval", json=body)
        assert response.status_code == 409 and response.json()["detail"] == reports.REPORT_NOT_READY
    assert any(row["outcome"] == "PAYMENT_AUTHORIZED" for row in rows(db, "payment_ledger"))
    assert rows(db, "report_approvals") == approval_events(db) == []


@pytest.mark.parametrize("damage", ["missing", "corrupted", "hash-of-modified-file"])
def test_api_refuses_unavailable_or_modified_bytes(http, damage):
    client, db = http
    vid, report = draft(db)
    version, = rows(db, "report_versions")
    pdf = db.parent / version["output_ref"]
    url = f"/api/verifications/{vid}/report"
    body = MANAGER | target(report)
    if damage == "missing":
        pdf.unlink()
    else:
        modified = pdf.read_bytes() + b"\n% synthetic change\n"
        pdf.write_bytes(modified)
        if damage == "hash-of-modified-file":
            body["sha256"] = hashlib.sha256(modified).hexdigest()
    expected = reports.REPORT_CHANGED if damage == "hash-of-modified-file" else reports.ARTIFACT_UNAVAILABLE
    assert client.get(url).json()["detail"] == reports.ARTIFACT_UNAVAILABLE
    rejected = client.post(url + "/approval", json=body)
    assert rejected.status_code == 409 and rejected.json()["detail"] == expected
    assert rows(db, "report_approvals") == approval_events(db) == []


def test_existing_approval_cannot_be_used_for_changed_pdf(db):
    vid, report = draft(db)
    approved = approve_draft(db, vid, report)
    version, = rows(db, "report_versions")
    (db.parent / version["output_ref"]).write_bytes(b"synthetic corruption")
    for request in (lambda: reports.current_report(db, vid), lambda: approve_draft(db, vid, report)):
        with pytest.raises(reports.ReportError, match="missing, unreadable or has changed"):
            request()
    assert rows(db, "report_approvals") == [target(report) | approved["approval"]]
    assert len(approval_events(db)) == 1


def test_newer_version_requires_new_approval_and_keeps_old_history(db):
    vid, original = draft(db)
    first = approve_draft(db, vid, original)
    current = revised_draft(db, vid, original)
    assert current["report_id"] == original["report_id"]
    assert (current["version"], current["approval"]) == (2, None)
    with pytest.raises(reports.ReportError, match="stale or mismatched"):
        approve_draft(db, vid, original)
    with pytest.raises(reports.ReportError, match="stale or mismatched"):
        approve_draft(db, vid, current | {"sha256": original["sha256"]})
    second = approve_draft(db, vid, current, reviewer="Fresh manager")
    assert rows(db, "report_approvals") == [target(original) | first["approval"],
                                            target(current) | second["approval"]]
    assert len(approval_events(db)) == 2


def test_simultaneous_managers_get_one_approval_and_event(db):
    vid, report = draft(db)
    barrier = Barrier(2)

    def request(name):
        barrier.wait(timeout=15)
        return approve_draft(db, vid, report, reviewer=name)

    with ThreadPoolExecutor(max_workers=2) as pool:
        one = pool.submit(request, "Manager one")
        two = pool.submit(request, "Manager two")
        assert one.result(timeout=30) == two.result(timeout=30)
    assert len(rows(db, "report_approvals")) == len(approval_events(db)) == 1


@pytest.mark.parametrize("failure", ["RAISE(ABORT, 'synthetic event failure')", "RAISE(IGNORE)"])
def test_event_failure_rolls_back_approval(db, failure):
    vid, report = draft(db)
    with closing(store.connect(db)) as con, con:
        con.execute(
            f"""CREATE TRIGGER test_fail_approval_event BEFORE INSERT ON workflow_events
                WHEN NEW.event_type = 'REPORT_APPROVED' BEGIN SELECT {failure}; END"""
        )
    with pytest.raises(sqlite3.IntegrityError, match="synthetic event failure|event was not recorded"):
        approve_draft(db, vid, report)
    assert reports.current_report(db, vid)["approval"] is None
    assert rows(db, "report_approvals") == approval_events(db) == []
    with closing(store.connect(db)) as con, con:
        con.execute("DROP TRIGGER test_fail_approval_event")
    assert approve_draft(db, vid, report)["approval"]


def test_database_constraints_with_foreign_keys_off(db):
    vid, report = draft(db)
    valid = (report["report_id"], 1, report["sha256"], "Manager", "manager", store._now())
    with closing(store.connect(db)) as con, con:
        assert con.execute("PRAGMA foreign_keys").fetchone()[0] == 0
        for values in (
            (*valid[:4], "procurement", valid[5]),
            (*valid[:3], "\t\n", *valid[4:]),
            (valid[0], 2, *valid[2:]),
            (*valid[:2], "0" * 64, *valid[3:]),
        ):
            with pytest.raises(sqlite3.IntegrityError):
                con.execute("INSERT INTO report_approvals VALUES (?, ?, ?, ?, ?, ?)", values)
        with pytest.raises(sqlite3.IntegrityError, match="invalid workflow transition|matching, unaudited approval"):
            con.execute(
                """INSERT INTO workflow_events
                   (verification_id, action_id, event_type, attempt, actor, role, created_at, outcome, error, output_ref)
                   SELECT verification_id, action_id, 'REPORT_APPROVED', 2, 'Manager', 'manager', ?, 'DONE',
                          NULL, output_ref FROM report_versions""", (store._now(),),
            )
    approve_draft(db, vid, report)
    with closing(store.connect(db)) as con, con:
        for statement in (
            "UPDATE report_approvals SET reviewer = 'Other'",
            "DELETE FROM report_approvals",
            "INSERT OR REPLACE INTO report_approvals SELECT * FROM report_approvals",
            """INSERT OR REPLACE INTO workflow_events
               (verification_id, action_id, event_type, attempt, actor, role, created_at, outcome, error, output_ref)
               SELECT verification_id, action_id, event_type, attempt + 1, actor, role, created_at,
                      outcome, error, output_ref FROM workflow_events WHERE event_type = 'REPORT_APPROVED'""",
        ):
            with pytest.raises(sqlite3.IntegrityError):
                con.execute(statement)
    assert len(rows(db, "report_approvals")) == len(approval_events(db)) == 1


def test_additive_migration_preserves_a15_and_skips_benchmark(db):
    legacy = store.WORKFLOW_SCHEMA.split("CREATE VIEW IF NOT EXISTS current_report_versions AS", 1)[0] + "COMMIT;"
    vid = save(db, flagged=True)
    actions.decide_and_run(db, vid, Decision.REJECTED, "Legacy manager", role="manager")
    tables = ("verifications", "decisions", "actions", "workflow_signoffs", "payment_ledger",
              "report_versions", "workflow_events")
    original = db.with_suffix(".source.sqlite")
    db.replace(original)
    with closing(sqlite3.connect(db)) as con, con:
        con.executescript(store.SCHEMA)
        con.executescript(store.ACTION_SCHEMA)
        con.executescript(legacy)
        con.execute("DROP TRIGGER verification_starts_pending")
        con.execute("ATTACH DATABASE ? AS source", (str(original),))
        before = {}
        for table in tables:
            columns = ", ".join(row[1] for row in con.execute(f"PRAGMA table_info({table})"))
            # Reconstruct the historical schema and its action-only events.
            where = " WHERE event_type = 'ACTION_OUTCOME'" if table == "workflow_events" else ""
            con.execute(f"INSERT INTO {table} ({columns}) SELECT {columns} FROM source.{table}{where}")
            before[table] = columns, con.execute(f"SELECT {columns} FROM {table}").fetchall()
    store.initialize_database(db, store.WORKSTATION)
    with closing(store.connect(db)) as con:
        for table in tables:
            columns, saved = before[table]
            assert [tuple(row) for row in con.execute(f"SELECT {columns} FROM {table}")] == saved
    assert rows(db, "report_approvals") == []
    assert approve_draft(db, vid, reports.current_report(db, vid))["approval"]
    benchmark = db.parent.parent / "benchmark" / db.name
    benchmark_vid = save(benchmark, kind=store.BENCHMARK)
    with closing(sqlite3.connect(benchmark.as_uri() + "?mode=ro", uri=True)) as con:
        assert con.execute("SELECT 1 FROM sqlite_master WHERE name = 'report_approvals'").fetchone() is None
    with pytest.raises(ValueError, match="workstation"):
        approve_draft(benchmark, benchmark_vid, reports.current_report(db, vid))
