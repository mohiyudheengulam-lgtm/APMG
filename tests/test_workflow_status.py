"""A21–A23 status and history checks on synthetic workstation databases."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime
from threading import Barrier

import pytest

from agent_on_duty.agent.react import RunStatus
from agent_on_duty.audit import actions, reports, store, workflow
from agent_on_duty.schemas import Decision
from test_post_decision_actions import approve, confirm as payment, db, retry, rows, save
from test_report_approval import approve_draft, draft
from test_report_communication import confirm as recipient, dispatch, export
from test_report_revisions import prepare, publish, request
from test_workflow_api import http


def state(db, vid):
    with closing(store.connect(db)) as con:
        return workflow.status(con, vid)


def history(db, vid):
    with closing(store.connect(db)) as con:
        return [dict(e) for e in con.execute(
            "SELECT * FROM workflow_events WHERE verification_id = ? ORDER BY rowid", (vid,),
        )]


def edges(db, vid):
    return [(e["previous_status"], e["new_status"]) for e in history(db, vid) if e["new_status"]]


def test_authorization_and_override_status_follow_durable_operations(db):
    vid = save(db)
    assert state(db, vid) == workflow.PENDING
    approve(db, vid)
    assert state(db, vid) == workflow.AUTHORIZATION_PENDING
    failed, = actions.run_pending_actions(db, vid)
    assert failed["status"] == "FAILED" and failed["error"]
    assert state(db, vid) == workflow.AUTHORIZATION_PENDING
    actions.confirm_missing_payment(db, payment(vid))
    assert retry(db, failed)["status"] == "DONE"
    assert state(db, vid) == workflow.RESOLVED
    events = history(db, vid)
    assert retry(db, failed)["status"] == "DONE"
    assert history(db, vid) == events
    assert edges(db, vid) == [
        (workflow.PENDING, workflow.AUTHORIZATION_PENDING), (workflow.AUTHORIZATION_PENDING, workflow.RESOLVED),
    ]
    decision, attempt, resolved = events
    assert (decision["event_type"], decision["actor"], decision["role"], decision["operation_ref"]) == (
        "DECISION_RECORDED", "Reviewer", "manager", f"decisions:{vid}",
    )
    assert attempt["outcome"] == "FAILED" and attempt["new_status"] is None
    assert resolved["actor"] == "Recovery manager" and resolved["operation_ref"] == f"actions:{failed['id']}:2"

    override = save(db)
    approve(db, override, Decision.OVERRIDDEN, "Internal evidence needs review")
    assert state(db, override) == workflow.INTERNAL_REVIEW
    with closing(store.connect(db)) as con, con:
        con.execute("""CREATE TRIGGER fail_hold BEFORE INSERT ON payment_ledger
                       WHEN NEW.outcome = 'PAYMENT_ON_HOLD'
                       BEGIN SELECT RAISE(ABORT, 'fixture hold failure'); END""")
    hold, = actions.run_pending_actions(db, override)
    assert hold["status"] == "FAILED" and state(db, override) == workflow.INTERNAL_REVIEW
    with closing(store.connect(db)) as con, con:
        con.execute("DROP TRIGGER fail_hold")
    assert retry(db, hold)["status"] == "DONE"
    assert edges(db, override) == [(workflow.PENDING, workflow.INTERNAL_REVIEW)]
    assert history(db, override)[0]["reason"] == "Internal evidence needs review"


def test_rejection_waits_for_both_actions_even_when_block_is_retried_last(db):
    vid = save(db, flagged=True)
    approve(db, vid, Decision.REJECTED)
    assert state(db, vid) == workflow.DRAFT_PENDING
    with closing(store.connect(db)) as con, con:
        con.execute("""CREATE TRIGGER fail_block BEFORE INSERT ON payment_ledger
                       BEGIN SELECT RAISE(IGNORE); END""")
    block, pdf = actions.run_pending_actions(db, vid)
    assert block["status"] == "FAILED" and pdf["status"] == "DONE"
    assert state(db, vid) == workflow.DRAFT_PENDING
    report = reports.current_report(db, vid)
    with pytest.raises(reports.ReportError, match=workflow.DRAFT_PENDING):
        approve_draft(db, vid, report)
    with pytest.raises(reports.ReportError, match=workflow.DRAFT_PENDING):
        request(db, vid, report)
    with closing(store.connect(db)) as con, con:
        con.execute("DROP TRIGGER fail_block")
    assert retry(db, block)["status"] == "DONE"
    assert state(db, vid) == workflow.AWAITING_APPROVAL
    assert history(db, vid)[-1]["action_id"] == block["id"]


@pytest.mark.parametrize("approve_first", [False, True])
def test_revision_edges_and_concurrent_dispatch_replay(db, approve_first):
    vid, first = draft(db)
    assert edges(db, vid) == [
        (workflow.PENDING, workflow.DRAFT_PENDING), (workflow.DRAFT_PENDING, workflow.AWAITING_APPROVAL),
    ]
    if approve_first:
        approve_draft(db, vid, first)
    before = workflow.AWAITING_DISPATCH if approve_first else workflow.AWAITING_APPROVAL
    assert state(db, vid) == before
    request(db, vid, first)
    request(db, vid, first)
    assert edges(db, vid)[-1] == (before, workflow.DRAFT_PENDING)
    proposal = prepare(db, vid, first)["proposal"]["id"]
    assert state(db, vid) == workflow.DRAFT_PENDING
    second = publish(db, vid, first, proposal)
    assert publish(db, vid, first, proposal) == second
    assert edges(db, vid)[-1] == (workflow.DRAFT_PENDING, workflow.AWAITING_APPROVAL)
    with pytest.raises(reports.ReportError, match="stale or mismatched"):
        approve_draft(db, vid, first)
    approve_draft(db, vid, second)
    approve_draft(db, vid, second)
    before_export = edges(db, vid)
    recipient(db, vid, second)
    digest = export(db, vid, second)["export"]["export_sha256"]
    assert export(db, vid, second)["export"]["export_sha256"] == digest
    assert edges(db, vid) == before_export
    assert state(db, vid) == workflow.AWAITING_DISPATCH

    barrier = Barrier(2)

    def attest():
        barrier.wait(timeout=15)
        return dispatch(db, vid, second, digest)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first_dispatch, second_dispatch = [pool.submit(attest) for _ in range(2)]
        assert first_dispatch.result(timeout=30) == second_dispatch.result(timeout=30)
    assert edges(db, vid) == before_export + [(workflow.AWAITING_DISPATCH, workflow.CORRECTED_INVOICE)]
    assert state(db, vid) == workflow.CORRECTED_INVOICE
    with pytest.raises(reports.ReportError, match="dispatch is confirmed"):
        request(db, vid, second)
    events = [e for e in history(db, vid) if e["new_status"]]
    assert sum(e["event_type"] == "REPORT_REVISION_REQUESTED" for e in events) == 1
    assert sum(e["event_type"] == "REPORT_REVISION_PUBLISHED" for e in events) == 1
    assert all(e["reason"] and e["operation_ref"] and e["actor"] and e["role"] for e in events)
    assert all(datetime.fromisoformat(e["created_at"]).utcoffset().total_seconds() == 0 for e in events)
    assert len({(e["event_type"], e["operation_ref"]) for e in events}) == len(events)
    assert events[-1]["event_type"] == "SUPPLIER_DISPATCH_CONFIRMED"
    assert events[-1]["role"] == "procurement"


def test_decision_rolls_back_if_event_is_ignored_then_concurrent_requests_commit_once(db):
    vid = save(db)
    with closing(store.connect(db)) as con, con:
        con.execute("""CREATE TRIGGER ignore_decision_event BEFORE INSERT ON workflow_events
                       WHEN NEW.event_type = 'DECISION_RECORDED' BEGIN SELECT RAISE(IGNORE); END""")
    with pytest.raises(sqlite3.IntegrityError, match="event was not recorded"):
        approve(db, vid)
    assert state(db, vid) == workflow.PENDING
    assert rows(db, "decisions") == rows(db, "workflow_signoffs") == rows(db, "actions") == history(db, vid) == []
    with closing(store.connect(db)) as con, con:
        con.execute("DROP TRIGGER ignore_decision_event")
    barrier = Barrier(2)

    def decide():
        barrier.wait(timeout=15)
        try:
            approve(db, vid)
        except ValueError as exc:
            return str(exc)
        return "committed"

    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = [pool.submit(decide) for _ in range(2)]
        assert sorted(attempt.result(timeout=30) for attempt in attempts) == ["already reviewed", "committed"]
    assert edges(db, vid) == [(workflow.PENDING, workflow.AUTHORIZATION_PENDING)]


def test_status_update_failure_rolls_back_authorization_and_leaves_retryable_action(db):
    vid = save(db)
    store.approve(db, vid, Decision.APPROVED, "Original manager", workflow_role="manager",
                  payment_confirmation=payment(vid))
    initial = history(db, vid)
    with closing(store.connect(db)) as con, con:
        con.execute("""CREATE TRIGGER ignore_status BEFORE UPDATE OF workflow_status ON verifications
                       WHEN NEW.workflow_status = 'RESOLVED' BEGIN SELECT RAISE(IGNORE); END""")
    with pytest.raises(sqlite3.IntegrityError, match="status was not recorded"):
        actions.run_pending_actions(db, vid)
    assert state(db, vid) == workflow.AUTHORIZATION_PENDING
    assert history(db, vid) == initial and rows(db, "payment_ledger") == []
    action, = rows(db, "actions")
    assert (action["status"], action["attempt_count"]) == ("PENDING", 0)
    with closing(store.connect(db)) as con, con:
        con.execute("DROP TRIGGER ignore_status")
    assert retry(db, action)["status"] == "DONE"
    assert state(db, vid) == workflow.RESOLVED


def test_database_rejects_arbitrary_status_forged_transition_and_replacement(db):
    vid = save(db)
    approve(db, vid)
    original, = history(db, vid)
    with closing(store.connect(db)) as con, con:
        with pytest.raises(sqlite3.IntegrityError, match="requires a transition event"):
            con.execute("UPDATE verifications SET workflow_status = 'RESOLVED' WHERE id = ?", (vid,))
        with pytest.raises(sqlite3.IntegrityError, match="requires its durable operation"):
            workflow.record_event(
                con, verification_id=vid, action_id=original["action_id"], event_type="ACTION_OUTCOME",
                actor="Forged", role="manager", timestamp=store._now(), previous_status=workflow.AUTHORIZATION_PENDING,
                new_status=workflow.RESOLVED, reason="Forged", operation_ref=f"actions:{original['action_id']}:1",
            )
        with pytest.raises(sqlite3.IntegrityError, match="already recorded"):
            con.execute("INSERT OR REPLACE INTO workflow_events SELECT * FROM workflow_events")
    with pytest.raises(ValueError, match="already reviewed"):
        approve(db, vid, Decision.REJECTED)
    assert history(db, vid) == [original]


def test_migration_seeds_only_evidenced_states_without_rewriting_history(http):
    client, db = http
    pending = save(db)
    error = save(db, status=RunStatus.ERROR)
    historical = save(db)
    waiting = save(db)
    approve(db, waiting)
    authorized = save(db)
    actions.decide_and_run(db, authorized, Decision.APPROVED, "Legacy manager",
                           role="manager", confirmation=payment(authorized))
    ready, report = draft(db)
    early, early_report = draft(db)
    approve_draft(db, early, early_report)
    sent, sent_report = draft(db)
    approve_draft(db, sent, sent_report)
    recipient(db, sent, sent_report)
    sent_digest = export(db, sent, sent_report)["export"]["export_sha256"]
    dispatch(db, sent, sent_report, sent_digest)
    evidence = {path.name: path.read_bytes() for path in (db.parent / "audit").glob("*.json")}

    # Assemble a pre-M4 database using the old columns and the existing synthetic durable rows.
    source = db.with_suffix(".source.sqlite")
    db.replace(source)
    with closing(sqlite3.connect(db)) as con, con:
        con.executescript(store.SCHEMA)
        con.executescript(store.ACTION_SCHEMA)
        con.executescript(store.WORKFLOW_SCHEMA.replace(workflow.APPROVAL_EVENT, "")
                          .replace(workflow.COMMUNICATION_EVENT, ""))
        triggers = con.execute("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'").fetchall()
        for name, _ in triggers:
            con.execute(f"DROP TRIGGER {name}")
        con.execute("ATTACH DATABASE ? AS source", (str(source),))
        for table in ("verifications", "decisions", "actions", "workflow_signoffs", "payment_confirmations",
                      "payment_ledger", "workflow_events", "report_versions", "report_approvals",
                      "supplier_communications"):
            fields = ", ".join(row[1] for row in con.execute(f"PRAGMA table_info({table})"))
            where = " WHERE event_type != 'DECISION_RECORDED'" if table == "workflow_events" else ""
            con.execute(f"INSERT INTO {table} ({fields}) SELECT {fields} FROM source.{table}{where}")
        con.execute("INSERT INTO decisions VALUES (?, 'REJECTED', 'Historical manager', 'then', NULL)", (historical,))
        con.execute("UPDATE verifications SET review_state = 'REVIEWED' WHERE id = ?", (historical,))
        # M3 allowed approval after the draft completed even with the payment block still pending.
        block_id = con.execute(
            "SELECT id FROM actions WHERE verification_id = ? AND action_type = 'BLOCK_PAYMENT'", (early,),
        ).fetchone()[0]
        con.execute("DELETE FROM payment_ledger WHERE action_id = ?", (block_id,))
        con.execute("DELETE FROM workflow_events WHERE action_id = ?", (block_id,))
        con.execute("UPDATE actions SET status = 'PENDING', attempt_count = 0, output_ref = NULL WHERE id = ?",
                    (block_id,))
        for _, definition in triggers:
            con.execute(definition)
        con.execute("CREATE INDEX retained_workflow_index ON workflow_events (verification_id)")
        saved_events = con.execute("SELECT * FROM workflow_events ORDER BY rowid").fetchall()

    expected = {pending: workflow.PENDING, error: workflow.PENDING, historical: None, waiting: workflow.AUTHORIZATION_PENDING,
                authorized: workflow.RESOLVED, ready: workflow.AWAITING_APPROVAL,
                early: workflow.DRAFT_PENDING, sent: workflow.CORRECTED_INVOICE}

    def reopen():
        store.initialize_database(db, store.WORKSTATION)
        with closing(store.connect(db)) as con:
            return {r["id"]: r["workflow_status"] for r in con.execute("SELECT id, workflow_status FROM verifications")}

    with ThreadPoolExecutor(max_workers=2) as pool:
        opens = [pool.submit(reopen) for _ in range(2)]
        assert [opened.result(timeout=30) for opened in opens] == [expected, expected]
    with closing(store.connect(db)) as con:
        assert con.execute("SELECT 1 FROM sqlite_master WHERE name = 'retained_workflow_index'").fetchone()
        assert [tuple(row) for row in con.execute("SELECT * FROM workflow_events ORDER BY rowid")] == [
            event + (None,) * 4 for event in saved_events
        ]
        assert store.list_actions(con, historical) == []
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    assert evidence == {path.name: path.read_bytes() for path in (db.parent / "audit").glob("*.json")}
    approve_draft(db, ready, report)
    assert edges(db, ready) == [(workflow.AWAITING_APPROVAL, workflow.AWAITING_DISPATCH)]
    assert dispatch(db, sent, sent_report, sent_digest)["dispatch"]
    assert edges(db, sent) == []

    historical_view = client.get(f"/api/workflows/{historical}").json()
    assert historical_view["status"] is None and historical_view["decision"] == "REJECTED"
    assert client.get(f"/api/workflows/{historical}/history").json() == []
    view_url = f"/api/workflows/{early}"
    early_view = client.get(view_url).json()
    assert early_view["status"] == workflow.DRAFT_PENDING
    assert early_view["report"]["approval"] and not early_view["report"]["eligible"]
    with pytest.raises(reports.ReportError, match=workflow.DRAFT_PENDING):
        recipient(db, early, early_report)
    block = next(action for action in early_view["actions"] if action["id"] == block_id)
    assert retry(db, block | {"verification_id": early})["status"] == "DONE"
    assert client.get(view_url).json()["status"] == workflow.AWAITING_APPROVAL
    with pytest.raises(reports.ReportError, match=workflow.AWAITING_APPROVAL):
        recipient(db, early, early_report)
    with pytest.raises(reports.ReportError, match="unreliable or uncertain"):
        request(db, early, early_report)
    assert client.get(view_url).json()["report"]["version"] == 1
    assert edges(db, early) == [(workflow.DRAFT_PENDING, workflow.AWAITING_APPROVAL)]


def test_benchmark_database_remains_outside_workflow_status_migration(db):
    benchmark = db.parent.parent / "bench" / db.name
    vid = save(benchmark, kind=store.BENCHMARK)
    with pytest.raises(ValueError, match="workstation"):
        store.approve(benchmark, vid, Decision.APPROVED, "Benchmark reviewer", workflow_role="manager")
    with closing(sqlite3.connect(benchmark.as_uri() + "?mode=ro", uri=True)) as con:
        assert "workflow_status" not in {r[1] for r in con.execute("PRAGMA table_info(verifications)")}
        assert con.execute("SELECT 1 FROM sqlite_master WHERE name = 'workflow_events'").fetchone() is None


def test_installed_policy_upgrade_enables_undecided_failures_without_rewriting_history(db):
    vid = save(db, status=RunStatus.STEP_LIMIT)
    existing = save(db)
    approve(db, existing, Decision.OVERRIDDEN, "Synthetic reason")
    before = history(db, existing)
    with closing(sqlite3.connect(db)) as con, con:
        status_guard = con.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'verification_workflow_requires_event'"
        ).fetchone()[0]
        con.execute("DROP TRIGGER verification_workflow_requires_event")
        con.execute("UPDATE verifications SET workflow_status = NULL WHERE id = ?", (vid,))
        con.execute(status_guard)
        con.execute("DROP TRIGGER verification_workflow_starts_pending")
        con.execute("""CREATE TRIGGER verification_workflow_starts_pending BEFORE INSERT ON verifications
                       WHEN NEW.workflow_status IS NOT NULL AND NEW.run_status != 'finished'
                       BEGIN SELECT RAISE(ABORT, 'requires finished'); END""")
        con.execute("DROP TABLE decision_audit_sync_pending")
    assert state(db, vid) == workflow.PENDING
    assert history(db, vid) == []
    assert history(db, existing) == before
    approve(db, vid, Decision.REJECTED, "Synthetic step limit")
    assert state(db, vid) == workflow.INTERNAL_REVIEW
    assert edges(db, vid) == [(workflow.PENDING, workflow.INTERNAL_REVIEW)]
