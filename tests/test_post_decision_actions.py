"""Synthetic service checks for the action runner, ledger, and outcome events."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal
from threading import Barrier

import pytest
from pydantic import ValidationError

from agent_on_duty.agent.react import AgentRun, RunStatus
from agent_on_duty.audit import actions, store
from agent_on_duty.evidence import EvidenceVerdict
from agent_on_duty.schemas import Decision, Finding, Flag, Recommendation, SourceRef


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "RESULTS", tmp_path)
    return tmp_path / "app" / "aod.sqlite"


RELIABLE_EVIDENCE = EvidenceVerdict(status="RELIABLE", reasons=[])


def save(db, *, flagged=False, status=RunStatus.FINISHED, kind=store.WORKSTATION, evidence=RELIABLE_EVIDENCE):
    findings = [Finding(flag=Flag.SURCHARGE, amount=Decimal("98.11"),
                        evidence=[SourceRef(document="synthetic.pdf", page=1)])] if flagged else []
    run = AgentRun(package_id="SYN", path="B", status=status,
                   recommendation=Recommendation(package_id="SYN", findings=findings))
    store.initialize_database(db, kind)
    return store.RecommendationWriter(db, db.parent / "audit", kind=kind).save(
        run, extra={"source": "app"} if kind == store.WORKSTATION else {"tag": db.parent.name, "run": 1}, evidence=evidence,
    )


def approve(db, vid, decision=Decision.APPROVED, reason=None):
    return store.approve(db, vid, decision, "Reviewer", reason, workflow_role="manager")


def confirm(vid, **changes):
    values = dict(verification_id=vid, supplier="Supplier-A", invoice_number="Inv-001",
                  amount=Decimal("123.4700"), currency="EUR", actor="Confirmer", role="manager",
                  evidence="Confirmed against synthetic supplier invoice")
    return actions.PaymentConfirmation(**(values | changes))


def rows(db, table):
    with closing(store.connect(db)) as con:
        return [dict(row) for row in con.execute(f"SELECT * FROM {table}")]


def attempt_events(db):
    return [event for event in rows(db, "workflow_events") if event["event_type"] == "ACTION_OUTCOME"]


@pytest.mark.parametrize(("decision", "types"), [
    (Decision.APPROVED, {"AUTHORIZE_PAYMENT"}),
    (Decision.REJECTED, {"BLOCK_PAYMENT", "DRAFT_DISCREPANCY_REPORT"}),
    (Decision.OVERRIDDEN, {"HOLD_PAYMENT"}),
])
def test_a08_decision_creates_only_permitted_pending_actions(db, decision, types):
    vid = save(db, flagged=decision == Decision.REJECTED)
    approve(db, vid, decision, "Synthetic reason" if decision == Decision.OVERRIDDEN else None)
    pending = rows(db, "actions")
    assert {row["action_type"] for row in pending} == types
    assert {row["status"] for row in pending} == {"PENDING"}
    assert rows(db, "payment_ledger") == []


def test_a08_pending_intent_and_decision_roll_back_together(db, monkeypatch):
    vid = save(db, flagged=True)
    original = store.create_action

    def fail_on_report(con, verification_id, action_type):
        if action_type == "DRAFT_DISCREPANCY_REPORT":
            raise RuntimeError("synthetic intent failure")
        return original(con, verification_id, action_type)

    monkeypatch.setattr(store, "create_action", fail_on_report)
    with pytest.raises(RuntimeError, match="intent failure"):
        approve(db, vid, Decision.REJECTED)
    assert rows(db, "decisions") == rows(db, "workflow_signoffs") == rows(db, "actions") == []
    assert rows(db, "verifications")[0]["review_state"] == "PENDING_REVIEW"


def test_a08_benchmark_and_invalid_signoff_cannot_execute(db):
    bench = db.parent.parent / "benchmark" / db.name
    bench_vid = save(bench, kind=store.BENCHMARK)
    with pytest.raises(ValueError, match="workstation"):
        approve(bench, bench_vid)
    with pytest.raises(ValueError, match="workstation"):
        store.approve(bench, bench_vid, Decision.REJECTED, "Legacy reviewer")
    with pytest.raises(ValueError, match="workstation"):
        actions.run_pending_actions(bench, bench_vid)
    with closing(sqlite3.connect(bench.as_uri() + "?mode=ro", uri=True)) as con:
        assert con.execute("SELECT 1 FROM sqlite_master WHERE name = 'actions'").fetchone() is None

    vid = save(db)
    with pytest.raises(ValueError, match="simulated manager"):
        store.approve(db, vid, Decision.APPROVED, "Procurement", workflow_role="procurement")
    with pytest.raises(ValueError, match="sign-off"):
        actions.run_pending_actions(db, vid)
    with pytest.raises(ValidationError):
        store.approve(db, vid, "INVALID", "Reviewer", workflow_role="manager")
    with pytest.raises(ValueError, match="simulated manager"):
        store.approve(db, vid, Decision.APPROVED, "Missing role")
    with pytest.raises(ValueError, match="sign-off"):
        actions.run_pending_actions(db, vid)
    assert rows(db, "actions") == rows(db, "payment_ledger") == []


def test_a09_clean_authorization_is_exact_and_idempotent(db):
    vid = save(db)
    confirmation = confirm(vid)
    decision, result = actions.decide_and_run(
        db, vid, Decision.APPROVED, "Reviewer", role="manager", confirmation=confirmation,
    )
    assert decision.decision == Decision.APPROVED
    assert result == actions.run_pending_actions(db, vid, confirmation=confirmation)
    ledger, = rows(db, "payment_ledger")
    assert ledger["outcome"] == "PAYMENT_AUTHORIZED"
    assert ledger["amount"] == "123.4700"
    assert ledger["reviewer"] == "Reviewer"
    provenance = json.loads(ledger["confirmation_json"])
    assert provenance["evidence"] == confirmation.evidence
    assert (provenance["actor"], provenance["role"]) == ("Confirmer", "manager")
    assert provenance["confirmed_at"] <= ledger["created_at"]
    event, = attempt_events(db)
    assert event["outcome"] == "DONE"
    assert event["action_id"] == ledger["action_id"] == result[0]["id"]
    assert event["output_ref"] == result[0]["output_ref"]


def test_a09_flagged_approval_needs_justification_and_confirmed_payable_amount(db):
    vid = save(db, flagged=True)
    with pytest.raises(ValueError, match="approval comment"):
        approve(db, vid)
    approve(db, vid, reason="Accepted synthetic surcharge")
    result, = actions.run_pending_actions(db, vid)
    assert result["status"] == "FAILED"
    assert "payable amount" in result["error"]
    assert rows(db, "payment_ledger") == []

    another = save(db, flagged=True)
    approve(db, another, reason="Accepted synthetic surcharge")
    actions.run_pending_actions(db, another, confirmation=confirm(another))
    ledger, = rows(db, "payment_ledger")
    assert ledger["amount"] == "123.4700"
    assert ledger["justification"] == "Accepted synthetic surcharge"


@pytest.mark.parametrize("changes", [
    {"supplier": " "}, {"currency": ""}, {"amount": 1.1}, {"role": "procurement"}, {"evidence": " "},
])
def test_a09_confirmation_rejects_missing_or_unreliable_inputs(changes):
    with pytest.raises(ValidationError):
        confirm("synthetic", **changes)


@pytest.mark.parametrize("mismatch", ["other-verification", "punctuation-only"])
def test_a09_invalid_confirmation_does_not_authorize(db, mismatch):
    vid = save(db)
    approve(db, vid)
    confirmation = confirm("other") if mismatch == "other-verification" else confirm(vid, supplier="---")
    result, = actions.run_pending_actions(db, vid, confirmation=confirmation)
    assert result["status"] == "FAILED"
    assert rows(db, "payment_ledger") == []


@pytest.mark.parametrize(("decision", "outcome"), [
    (Decision.REJECTED, "PAYMENT_BLOCKED"), (Decision.OVERRIDDEN, "PAYMENT_ON_HOLD"),
])
def test_a09_block_and_hold_without_monetary_claims(db, decision, outcome):
    vid = save(db, flagged=decision == Decision.REJECTED)
    reason = "Internal review needed" if decision == Decision.OVERRIDDEN else None
    approve(db, vid, decision, reason)
    actual = {row["action_type"]: row["status"] for row in actions.run_pending_actions(db, vid)}
    ledger, = rows(db, "payment_ledger")
    assert ledger["outcome"] == outcome
    assert ledger["amount"] is ledger["currency"] is None
    if decision == Decision.REJECTED:
        assert actual == {"BLOCK_PAYMENT": "DONE", "DRAFT_DISCREPANCY_REPORT": "DONE"}
        assert len(attempt_events(db)) == 2
    else:
        assert actual == {"HOLD_PAYMENT": "DONE"}


def test_a09_failed_verification_cannot_authorize(db):
    vid = save(db, status=RunStatus.ERROR)
    with pytest.raises(ValueError, match="finished verification"):
        approve(db, vid)
    assert rows(db, "decisions") == rows(db, "payment_ledger") == []

    vid = save(db)
    approve(db, vid)
    with closing(store.connect(db)) as con, con:
        con.execute("UPDATE verifications SET run_status = 'error' WHERE id = ?", (vid,))
    result, = actions.run_pending_actions(db, vid, confirmation=confirm(vid))
    assert result["status"] == "FAILED"
    assert rows(db, "payment_ledger") == []


def test_a09_conflicting_cross_verification_authorization_fails_closed(db):
    first, second = save(db), save(db)
    approve(db, first)
    approve(db, second)
    actions.run_pending_actions(db, first, confirmation=confirm(first))
    result, = actions.run_pending_actions(db, second, confirmation=confirm(
        second, supplier="Supplier A", invoice_number="INV001", currency="USD", amount=Decimal("900.12"),
    ))
    assert result["status"] == "FAILED"
    assert "Review the conflict" in result["error"]
    ledger, = rows(db, "payment_ledger")
    assert ledger["verification_id"] == first


def test_a10_failed_execution_records_event_and_preserves_audit(db):
    vid = save(db)
    approve(db, vid)
    decisions = rows(db, "decisions")
    verification, = rows(db, "verifications")
    trace = (db.parent / "audit" / f"{vid}.json").read_bytes()
    with closing(store.connect(db)) as con, con:
        con.execute("""CREATE TRIGGER simulated_ledger_failure AFTER INSERT ON payment_ledger
                       BEGIN SELECT RAISE(FAIL, 'synthetic write failure'); END""")

    result, = actions.run_pending_actions(db, vid, confirmation=confirm(vid))
    event, = attempt_events(db)
    assert result["status"] == event["outcome"] == "FAILED"
    assert result["error"] == event["error"] == "synthetic write failure"
    assert rows(db, "payment_ledger") == []
    assert rows(db, "decisions") == decisions
    assert rows(db, "verifications") == [verification]
    assert (db.parent / "audit" / f"{vid}.json").read_bytes() == trace


def test_a10_event_write_failure_rolls_back_ledger_and_action(db):
    vid = save(db)
    approve(db, vid, Decision.REJECTED)
    with closing(store.connect(db)) as con, con:
        con.execute("""CREATE TRIGGER simulated_event_failure BEFORE INSERT ON workflow_events
                       BEGIN SELECT RAISE(ABORT, 'synthetic event failure'); END""")
    with pytest.raises(sqlite3.IntegrityError, match="synthetic event failure"):
        actions.run_pending_actions(db, vid)
    assert rows(db, "payment_ledger") == attempt_events(db) == []
    assert {row["status"] for row in rows(db, "actions")} == {"PENDING"}
    assert rows(db, "decisions")[0]["decision"] == "REJECTED"


def test_a10_events_are_append_only(db):
    vid = save(db, flagged=True)
    approve(db, vid, Decision.REJECTED)
    actions.run_pending_actions(db, vid)
    with closing(store.connect(db)) as con, con:
        for statement in (
            "UPDATE workflow_events SET actor = 'other'",
            "DELETE FROM workflow_events",
            "INSERT OR REPLACE INTO workflow_events SELECT * FROM workflow_events",
        ):
            with pytest.raises(sqlite3.IntegrityError):
                con.execute(statement)
    assert attempt_events(db)[0]["actor"] == "Reviewer"


def test_a10_json_projection_warning_persists_after_sqlite_commit(db):
    vid = save(db)
    (db.parent / "audit" / f"{vid}.json").write_text("invalid json", encoding="utf-8")
    assert approve(db, vid, Decision.REJECTED).decision == Decision.REJECTED
    assert rows(db, "decision_audit_sync_pending") == [{"verification_id": vid}]
    assert rows(db, "decisions")[0]["decision"] == "REJECTED"
    assert {row["status"] for row in rows(db, "actions")} == {"PENDING"}
    actions.run_pending_actions(db, vid)
    assert rows(db, "payment_ledger")[0]["outcome"] == "PAYMENT_BLOCKED"


def signoff_with_intent(db, vid):
    store.approve(db, vid, Decision.APPROVED, "Original manager", workflow_role="manager",
                  payment_confirmation=confirm(vid))
    with closing(store.connect(db)) as con:
        action, = store.list_actions(con, vid)
    return action


def retry(db, action, reviewer="Recovery manager"):
    return actions.retry_action(db, action["verification_id"], action["id"], reviewer=reviewer, role="manager")


def test_a11_recovers_failed_attempt_with_original_evidence(db, monkeypatch):
    vid = save(db)
    original = signoff_with_intent(db, vid)
    decisions = rows(db, "decisions")
    saved, = rows(db, "payment_confirmations")

    def fail_write(con, decision, action):
        raise sqlite3.IntegrityError("synthetic execution failure")

    with monkeypatch.context() as patch:
        patch.setattr(actions, "_write_ledger", fail_write)
        failed, = actions.run_pending_actions(db, vid)
    assert failed["status"] == "FAILED"
    prior, = attempt_events(db)
    for replacement in ({"amount": Decimal("12")}, {"supplier": "Other"}, {"invoice_number": "Other"},
                        {"currency": "USD"}, {"evidence": "changed"}):
        with pytest.raises(ValueError, match="conflicts"):
            actions.confirm_missing_payment(db, confirm(vid, **replacement))

    result = retry(db, original)
    assert (result["status"], result["id"], result["action_key"]) == ("DONE", original["id"], original["action_key"])
    assert result["attempt_count"] == 2
    assert retry(db, original) == result
    assert rows(db, "decisions") == decisions
    assert rows(db, "payment_confirmations") == [saved]
    ledger, = rows(db, "payment_ledger")
    assert ledger["reviewer"] == "Original manager"
    assert json.loads(ledger["confirmation_json"]) == json.loads(saved["payload"]) | {"confirmed_at": saved["confirmed_at"]}
    first, second = sorted(attempt_events(db), key=lambda row: row["attempt"])
    assert first == prior
    assert (second["operation_ref"], second["outcome"], second["actor"]) == (
        f"actions:{original['id']}:2", "DONE", "Recovery manager",
    )
    with closing(store.connect(db)) as con, con, pytest.raises(ValueError, match="completed"):
        store.record_action_outcome(con, original["id"], "FAILED", error="late failure")
    assert retry(db, original) == result


@pytest.mark.parametrize(("reviewer", "role"), [
    ("Procurement", "procurement"), ("", "manager"), ("  ", "manager"), (None, "manager"), ("Name", "other"),
])
def test_a11_permissions(db, reviewer, role):
    vid = save(db)
    action = signoff_with_intent(db, vid)
    with pytest.raises(ValueError, match="named simulated manager"):
        actions.retry_action(db, vid, action["id"], reviewer=reviewer, role=role)
    assert attempt_events(db) == rows(db, "payment_ledger") == []


def test_a11_missing_evidence_requires_separate_manager_confirmation(db):
    vid = save(db)
    approve(db, vid)
    action, = rows(db, "actions")
    assert retry(db, action)["status"] == "FAILED"
    assert retry(db, action)["attempt_count"] == 2
    assert not rows(db, "payment_ledger")
    actions.confirm_missing_payment(db, confirm(vid))
    assert not rows(db, "payment_ledger")
    assert retry(db, action)["status"] == "DONE"
    assert [r["outcome"] for r in sorted(attempt_events(db), key=lambda r: r["attempt"])] == [
        "FAILED", "FAILED", "DONE",
    ]


def test_a11_report_retry_preserves_workstation_and_action_guards(db):
    vid = save(db, flagged=True)
    approve(db, vid, Decision.REJECTED)
    report = next(row for row in rows(db, "actions") if row["action_type"] == "DRAFT_DISCREPANCY_REPORT")
    with pytest.raises(KeyError):
        retry(db, report | {"id": "missing"})
    with pytest.raises(ValueError, match="sign-off"):
        retry(db, report | {"verification_id": "missing"})
    with pytest.raises(ValueError, match="workstation"):
        retry(db.parent.parent / "benchmark" / db.name, report)
    assert all(row["status"] == "PENDING" and row["attempt_count"] == 0 for row in rows(db, "actions"))
    assert not attempt_events(db)
    assert retry(db, report)["status"] == "DONE"
    assert not rows(db, "payment_ledger")  # Retry targets only the requested draft.


@pytest.mark.parametrize("same_action", [True, False], ids=["same-action", "same-invoice"])
def test_a11_concurrent_retries(db, monkeypatch, same_action):
    first = signoff_with_intent(db, save(db))
    second = first if same_action else signoff_with_intent(db, save(db))
    barrier = Barrier(2)
    connect = store.connect

    def simultaneous_connections(path):
        con = connect(path)
        # Both independent connections are open before either asks SQLite for the write lock.
        barrier.wait(timeout=15)
        return con

    with monkeypatch.context() as patch, ThreadPoolExecutor(max_workers=2) as pool:
        patch.setattr(store, "connect", simultaneous_connections)
        futures = [pool.submit(retry, db, action, reviewer) for action, reviewer in
                   [(first, "Manager one"), (second, "Manager two")]]
        results = [future.result(timeout=25) for future in futures]

    ledger, = rows(db, "payment_ledger")
    events = attempt_events(db)
    if same_action:
        assert results[0] == results[1]
        assert len(events) == 1
        assert retry(db, first) == results[0]  # lost response followed by replay
    else:
        assert sorted(row["status"] for row in results) == ["DONE", "FAILED"]
        assert len(events) == 2
        failure = next(row for row in results if row["status"] == "FAILED")
        assert "conflict" in failure["error"]
    assert {row["attempt_count"] for row in results} == {1}
    assert [e["action_id"] for e in events if e["outcome"] == "DONE"] == [ledger["action_id"]]


def test_a11_contention_surfaces_without_an_attempt(db, monkeypatch):
    action = signoff_with_intent(db, save(db))
    connect = store.connect

    def short_wait(path):
        con = connect(path)
        con.execute("PRAGMA busy_timeout = 20")
        return con

    with closing(connect(db)) as locked, locked, monkeypatch.context() as patch:
        locked.execute("BEGIN IMMEDIATE")
        patch.setattr(store, "connect", short_wait)
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            retry(db, action)
    assert not attempt_events(db)
    assert rows(db, "actions")[0]["attempt_count"] == 0
    assert retry(db, action)["attempt_count"] == 1


def test_a11_recovers_confirmation_after_json_projection_failure(db):
    vid = save(db)
    audit = db.parent / "audit" / f"{vid}.json"
    audit.write_text("synthetic damaged trace", encoding="utf-8")
    _, outcomes = actions.decide_and_run(
        db, vid, Decision.APPROVED, "Original manager", role="manager", confirmation=confirm(vid),
    )
    action, = rows(db, "actions")
    assert outcomes == [action] and action["status"] == "DONE"
    assert retry(db, action) == action
    assert rows(db, "payment_ledger")[0]["amount"] == "123.4700"
    assert audit.read_text(encoding="utf-8") == "synthetic damaged trace"
    assert rows(db, "decisions")[0]["reviewer"] == "Original manager"
