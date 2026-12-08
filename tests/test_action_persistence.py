"""A07 storage and migration checks with isolated, synthetic SQLite data."""

import sqlite3
from contextlib import closing

import pytest

from agent_on_duty.agent.react import AgentRun, RunStatus
from agent_on_duty.audit import store
from agent_on_duty.schemas import Decision, Recommendation


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    results = tmp_path / "results"
    monkeypatch.setattr(store, "RESULTS", results)
    return results / "app" / "aod.sqlite"


def _save_verification(db_path, *, kind=store.WORKSTATION):
    run = AgentRun(package_id="SYNTHETIC", path="B", status=RunStatus.FINISHED,
                   recommendation=Recommendation(package_id="SYNTHETIC"))
    store.initialize_database(db_path, kind)
    return store.RecommendationWriter(db_path, db_path.parent / "audit", kind=kind).save(
        run, extra={"source": "app"} if kind == store.WORKSTATION else {"tag": db_path.parent.name, "run": 1},
    )


def _legacy_signoff(db_path, verification_id, decision, reason=None):
    """Seed a historical decision without modern action intents for storage-level checks."""
    with closing(sqlite3.connect(db_path)) as con, con:
        con.execute("INSERT INTO decisions VALUES (?, ?, 'Reviewer', 'then', ?)",
                    (verification_id, decision, reason))
        con.execute("UPDATE verifications SET review_state = 'REVIEWED' WHERE id = ?", (verification_id,))


def _insert_action(con, verification_id, action_type, status="PENDING"):
    con.execute(
        "INSERT INTO actions (id, verification_id, action_type, status, created_at, updated_at) "
        "VALUES ('raw-id', ?, ?, ?, 'now', 'now')",
        (verification_id, action_type, status),
    )


def _actions_table_exists(con):
    return con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'actions'").fetchone() is not None


def test_fresh_workstation_database(db_path):
    store.initialize_database(db_path, store.WORKSTATION)
    with closing(store.connect(db_path)) as con:
        assert _actions_table_exists(con)
        assert store.list_actions(con, "unknown") == []
        assert con.execute("SELECT count(*) FROM decisions").fetchone()[0] == 0
        references = {row["table"] for row in con.execute("PRAGMA foreign_key_list(actions)")}
        assert references == {"verifications", "decisions"}


def test_legacy_migration_preserves_rows_and_foreign_key_mode(db_path):
    db_path.parent.mkdir(parents=True)
    with closing(sqlite3.connect(db_path)) as legacy, legacy:
        legacy.executescript(store.SCHEMA)
        legacy.execute(
            "INSERT INTO verifications (id, package_id, path, created_at, run_status, audit_path) "
            "VALUES ('historical', 'p', 'B', 'then', 'finished', 'audit.json')"
        )
        legacy.execute("INSERT INTO decisions VALUES ('historical', 'REJECTED', 'Reviewer', 'then', NULL)")
        legacy.execute("UPDATE verifications SET review_state = 'REVIEWED' WHERE id = 'historical'")
        assert legacy.execute("PRAGMA foreign_keys").fetchone()[0] == 0
        legacy.execute("INSERT INTO decisions VALUES ('orphan', 'REJECTED', 'Reviewer', 'then', NULL)")
        columns = {table: ", ".join(field[1] for field in legacy.execute(f"PRAGMA table_info({table})"))
                   for table in ("verifications", "decisions")}
        before = {table: legacy.execute(f"SELECT {columns[table]} FROM {table} ORDER BY 1").fetchall()
                  for table in ("verifications", "decisions")}
        assert not _actions_table_exists(legacy)

    audit = db_path.parent / "audit"
    audit.mkdir()
    (audit / "historical.json").write_text('{"verification_id":"historical","source":"app"}')
    store.initialize_database(db_path, store.WORKSTATION)
    with closing(store.connect(db_path)) as con, con:
        assert store.list_actions(con, "historical") == []
        with pytest.raises(sqlite3.IntegrityError, match="no manager decision"):
            store.create_action(con, "orphan", "BLOCK_PAYMENT")
        action_id = store.create_action(con, "historical", "BLOCK_PAYMENT")

    for _ in range(2):
        with closing(store.connect(db_path)) as con:
            assert con.execute("PRAGMA foreign_keys").fetchone()[0] == 0
            for table, rows in before.items():
                assert [tuple(row) for row in con.execute(f"SELECT {columns[table]} FROM {table} ORDER BY 1")] == rows
            assert [row["id"] for row in store.list_actions(con, "historical")] == [action_id]


@pytest.mark.parametrize(("decision", "types"), [
    (Decision.APPROVED, ("AUTHORIZE_PAYMENT",)),
    (Decision.REJECTED, ("BLOCK_PAYMENT", "DRAFT_DISCREPANCY_REPORT")),
    (Decision.OVERRIDDEN, ("HOLD_PAYMENT",)),
])
def test_actions_follow_human_decision_and_survive_reopen(db_path, decision, types):
    verification_id = _save_verification(db_path)
    reason = "Synthetic override" if decision == Decision.OVERRIDDEN else None
    _legacy_signoff(db_path, verification_id, decision, reason)

    with closing(store.connect(db_path)) as con, con:
        assert store.list_actions(con, verification_id) == []
        ids = {action_type: store.create_action(con, verification_id, action_type) for action_type in types}
    with closing(store.connect(db_path)) as con:
        actions = {row["action_type"]: row for row in store.list_actions(con, verification_id)}
        assert set(actions) == set(types)
        for action_type, action in actions.items():
            assert action["id"] == ids[action_type]
            assert action["action_key"] == f"{verification_id}:{action_type}"
            assert action["status"] == "PENDING"
            assert action["created_at"] == action["updated_at"]
            assert action["attempt_count"] == 0
            assert action["error"] is None
            assert action["output_ref"] is None


def test_action_requires_existing_decision(db_path):
    verification_id = _save_verification(db_path)
    with closing(store.connect(db_path)) as con, con:
        with pytest.raises(sqlite3.IntegrityError, match="no manager decision"):
            store.create_action(con, verification_id, "AUTHORIZE_PAYMENT")
        assert store.list_actions(con, verification_id) == []


def test_constraints_reject_invalid_actions_and_duplicates(db_path):
    verification_id = _save_verification(db_path)
    _legacy_signoff(db_path, verification_id, Decision.APPROVED)
    with closing(store.connect(db_path)) as con, con:
        for action_type in ("BLOCK_PAYMENT", "UNKNOWN"):
            with pytest.raises(sqlite3.IntegrityError, match="incompatible"):
                store.create_action(con, verification_id, action_type)
        action_id = store.create_action(con, verification_id, "AUTHORIZE_PAYMENT")
        with pytest.raises(sqlite3.IntegrityError, match=r"UNIQUE constraint failed: actions\.action_key"):
            store.create_action(con, verification_id, "AUTHORIZE_PAYMENT")

    with closing(sqlite3.connect(db_path)) as raw, raw:
        with pytest.raises(sqlite3.IntegrityError, match=r"UNIQUE constraint failed: actions\.action_key"):
            _insert_action(raw, verification_id, "AUTHORIZE_PAYMENT")
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            raw.execute("UPDATE actions SET status = 'INVALID' WHERE id = ?", (action_id,))
        assert raw.execute("SELECT id, status FROM actions").fetchall() == [(action_id, "PENDING")]


def test_raw_sql_cannot_break_the_decision_link(db_path):
    verification_id = _save_verification(db_path)
    _legacy_signoff(db_path, verification_id, Decision.APPROVED)
    with closing(store.connect(db_path)) as con, con:
        store.create_action(con, verification_id, "AUTHORIZE_PAYMENT")

    with closing(sqlite3.connect(db_path)) as raw, raw:
        assert raw.execute("PRAGMA foreign_keys").fetchone()[0] == 0
        with pytest.raises(sqlite3.IntegrityError, match="action identity is immutable"):
            raw.execute("UPDATE actions SET action_type = 'BLOCK_PAYMENT'")
        for statement in (
            "DELETE FROM decisions WHERE verification_id = ?",
            "UPDATE decisions SET decision = 'REJECTED' WHERE verification_id = ?",
            "INSERT OR REPLACE INTO decisions VALUES (?, 'REJECTED', 'Reviewer', 'now', NULL)",
            "DELETE FROM verifications WHERE id = ?",
            "UPDATE verifications SET id = 'different' WHERE id = ?",
        ):
            with pytest.raises(sqlite3.IntegrityError, match="has recorded actions"):
                raw.execute(statement, (verification_id,))


def test_outcome_persistence(db_path):
    verification_id = _save_verification(db_path)
    _legacy_signoff(db_path, verification_id, Decision.REJECTED)
    with closing(store.connect(db_path)) as con, con:
        action_id = store.create_action(con, verification_id, "DRAFT_DISCREPANCY_REPORT")
        store.record_action_outcome(con, action_id, "FAILED", error="Synthetic failure")

    with closing(store.connect(db_path)) as con, con:
        action, = store.list_actions(con, verification_id)
        assert (action["status"], action["attempt_count"], action["error"]) == ("FAILED", 1, "Synthetic failure")
        store.record_action_outcome(con, action_id, "DONE", output_ref="synthetic-report.pdf")

    with closing(store.connect(db_path)) as con:
        action, = store.list_actions(con, verification_id)
        assert (action["status"], action["attempt_count"]) == ("DONE", 2)
        assert action["output_ref"] == "synthetic-report.pdf"
        assert action["error"] is None


def test_action_uses_the_callers_decision_transaction(db_path):
    verification_id = _save_verification(db_path)
    with closing(store.connect(db_path)) as con, closing(store.connect(db_path)) as reader:
        with pytest.raises(RuntimeError, match="rollback this transaction"), con:
            # Test fixture for the statements approve() writes in the decision transaction.
            con.execute("INSERT INTO decisions VALUES (?, 'APPROVED', 'Reviewer', 'now', NULL)", (verification_id,))
            con.execute("UPDATE verifications SET review_state = 'REVIEWED' WHERE id = ?", (verification_id,))
            store.create_action(con, verification_id, "AUTHORIZE_PAYMENT")
            assert len(store.list_actions(con, verification_id)) == 1
            assert store.list_actions(reader, verification_id) == []
            raise RuntimeError("rollback this transaction")

        assert con.execute("SELECT * FROM decisions").fetchall() == []
        assert con.execute("SELECT review_state FROM verifications").fetchone()[0] == "PENDING_REVIEW"
        assert store.list_actions(con, verification_id) == []


def test_benchmark_database_stays_outside_action_storage(db_path):
    benchmark_db = db_path.parent.parent / "benchmark" / "aod.sqlite"
    verification_id = _save_verification(benchmark_db, kind=store.BENCHMARK)
    before = benchmark_db.read_bytes()
    with pytest.raises(store.DatabaseIdentityError, match="workstation"):
        store.connect(benchmark_db)
    with pytest.raises(ValueError, match="workstation"):
        store.approve(benchmark_db, verification_id, Decision.REJECTED, "Reviewer", workflow_role="manager")
    with closing(sqlite3.connect(benchmark_db.as_uri() + "?mode=ro", uri=True)) as con:
        assert not _actions_table_exists(con)
    assert benchmark_db.read_bytes() == before
