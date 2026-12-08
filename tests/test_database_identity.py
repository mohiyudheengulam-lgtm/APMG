"""Persistent workstation and benchmark identities on disposable SQLite stores."""

import json
import shutil
import sqlite3
from contextlib import closing

import pytest

from agent_on_duty.agent.react import AgentRun, RunStatus
from agent_on_duty.audit import actions, store
from agent_on_duty.schemas import Decision, Recommendation
from test_benchmark_validation import benchmark_module
from test_workflow_api import MANAGER, http


def _legacy_store(path, *, source=None, manifest=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    audit = path.parent / "audit"
    audit.mkdir()
    trace = audit / "legacy.json"
    evidence = {"verification_id": "legacy", "ocr_metrics": {"synthetic": True}, "steps": []}
    if source == "app":
        evidence["source"] = "app"
    elif source == "benchmark":
        evidence.update(tag="pilot", run=1)
    trace.write_text(json.dumps(evidence), encoding="utf-8")
    if manifest:
        (path.parent / "manifest.json").write_text(
            json.dumps({"packages": ["SYN"], "paths": ["A", "B"], "model": "synthetic"}), encoding="utf-8",
        )
    with closing(sqlite3.connect(path)) as con, con:
        con.executescript(store.SCHEMA)
        con.execute(
            """INSERT INTO verifications (id, package_id, path, created_at, run_status, audit_path)
               VALUES ('legacy', 'SYN', 'B', 'then', 'finished', ?)""", (str(trace),),
        )
    return trace


def test_explicit_initialization_and_reopen_use_persisted_identity(http):
    _, workstation = http
    benchmark = workstation.parent.parent / "pilot" / "aod.sqlite"
    for path, kind in [(workstation, store.WORKSTATION), (benchmark, store.BENCHMARK)]:
        writer = store.RecommendationWriter(path, path.parent / "audit", kind=kind)
        run = AgentRun(package_id="SYN", path="B", status=RunStatus.FINISHED,
                       recommendation=Recommendation(package_id="SYN"), ocr_metrics={"synthetic": True})
        with pytest.raises(store.DatabaseIdentityError, match="initialized"):
            writer.save(run)
        with pytest.raises(store.DatabaseIdentityError, match="initialized"):
            store.connect(path)
        assert not path.parent.exists()
        store.initialize_database(path, kind)
        vid = writer.save(run)
        assert store.database_kind(path) == kind
        audit = json.loads((path.parent / "audit" / f"{vid}.json").read_bytes())
        assert audit["ocr_metrics"] == {"synthetic": True}
        before = path.read_bytes()
        assert store.list_verifications(path, kind=kind)[0]["id"] == vid
        assert path.read_bytes() == before


def test_verified_workstation_and_benchmark_legacy_migration_preserves_records(http):
    client, workstation = http
    benchmark = workstation.parent.parent / "pilot" / "aod.sqlite"
    for path, source, kind in [(workstation, "app", store.WORKSTATION), (benchmark, "benchmark", store.BENCHMARK)]:
        trace = _legacy_store(path, source=source, manifest=kind == store.BENCHMARK)
        original_trace = trace.read_bytes()
        original_db = path.read_bytes()
        assert store.database_kind(path, allow_legacy=True) == kind
        assert store.list_verifications(path, kind=kind)[0]["id"] == "legacy"
        assert path.read_bytes() == original_db
        with pytest.raises(store.DatabaseIdentityError, match="uninitialized"):
            store.database_kind(path)
        store.initialize_database(path, kind)
        assert store.database_kind(path) == kind
        assert trace.read_bytes() == original_trace
        assert store.list_verifications(path, kind=kind)[0]["id"] == "legacy"
    with closing(sqlite3.connect(benchmark)) as con:
        assert con.execute("SELECT name FROM sqlite_master WHERE name = 'actions'").fetchone() is None
    response = client.post("/api/verifications/legacy/decision", json=MANAGER | {
        "decision": "REJECTED", "override_reason": "Legacy evidence requires review",
    })
    assert response.status_code == 200 and response.json()["actions"][0]["ledger"]["outcome"] == "PAYMENT_BLOCKED"


@pytest.mark.parametrize("evidence", ["none", "benchmark", "conflict", "foreign-marker"])
def test_legacy_or_foreign_identity_cannot_be_claimed_by_workstation(http, evidence):
    client, workstation = http
    _legacy_store(workstation, source={"benchmark": "benchmark", "conflict": "app"}.get(evidence),
                  manifest=evidence == "conflict")
    if evidence == "foreign-marker":
        with closing(sqlite3.connect(workstation)) as con, con:
            con.execute("PRAGMA application_id = 123456")
    original = workstation.read_bytes()
    with pytest.raises(store.DatabaseIdentityError):
        store.initialize_database(workstation, store.WORKSTATION)
    assert client.post("/api/verifications/legacy/decision", json=MANAGER | {"decision": "REJECTED"}).status_code == 403
    assert workstation.read_bytes() == original


def test_marked_benchmark_survives_move_and_cannot_become_workstation(http):
    client, workstation = http
    result_root = workstation.parent.parent
    benchmark = result_root / "pilot" / "aod.sqlite"
    store.initialize_database(benchmark, store.BENCHMARK)
    relocated = result_root / "renamed" / "copied.sqlite"
    relocated.parent.mkdir()
    benchmark.rename(relocated)
    assert store.database_kind(relocated) == store.BENCHMARK
    original = relocated.read_bytes()
    with pytest.raises(store.DatabaseIdentityError, match="workstation"):
        store.connect(relocated)
    workstation.parent.mkdir()
    shutil.copyfile(relocated, workstation)
    for operation in [
        lambda: store.initialize_database(workstation, store.WORKSTATION),
        lambda: store.connect(workstation),
        lambda: store.RecommendationWriter(workstation, workstation.parent / "audit", kind=store.WORKSTATION).save(
            AgentRun(package_id="SYN", path="B")
        ),
        lambda: actions.run_pending_actions(workstation, "legacy"),
        lambda: store.approve(workstation, "legacy", Decision.REJECTED, "Synthetic manager", workflow_role="manager"),
    ]:
        with pytest.raises(ValueError):
            operation()
    assert client.get("/api/workflows").status_code == 403
    assert client.get("/api/verifications").status_code == 409
    assert client.post("/api/verifications/legacy/decision", json=MANAGER | {"decision": "REJECTED"}).status_code == 403
    assert workstation.read_bytes() == original == relocated.read_bytes()


def test_marked_workstation_cannot_be_used_as_benchmark(http):
    _, workstation = http
    store.initialize_database(workstation, store.WORKSTATION)
    target = workstation.parent.parent / "pilot" / "aod.sqlite"
    target.parent.mkdir()
    shutil.copyfile(workstation, target)
    before = target.read_bytes()
    with pytest.raises(store.DatabaseIdentityError):
        store.benchmark_directory(target.parent.parent, "pilot")
    with pytest.raises(store.DatabaseIdentityError):
        store.initialize_database(target, store.BENCHMARK)
    assert target.read_bytes() == before


@pytest.mark.parametrize("tag", ["app", "APP", "app.", "../outside", "nested/run", "NUL"])
def test_benchmark_cli_rejects_reserved_or_unsafe_tags_before_ollama(tag, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["run_benchmark", f"--tag={tag}"])
    monkeypatch.setattr(benchmark_module, "ollama_num_parallel", lambda: pytest.fail("Ollama should not be queried"))
    with pytest.raises(SystemExit) as exc:
        benchmark_module.main()
    assert exc.value.code == 2 and "Invalid or reserved benchmark tag" in capsys.readouterr().err
    assert not (tmp_path / "results").exists()


def test_benchmark_tag_collision_and_workflow_schema_conflict(http):
    _, workstation = http
    root = workstation.parent.parent
    benchmark = root / "Pilot" / "aod.sqlite"
    store.initialize_database(benchmark, store.BENCHMARK)
    with pytest.raises(store.DatabaseIdentityError, match="collides"):
        store.benchmark_directory(root, "pilot")
    with closing(sqlite3.connect(benchmark)) as con, con:
        con.execute("CREATE TABLE workflow_events (id INTEGER PRIMARY KEY)")
    before = benchmark.read_bytes()
    with pytest.raises(store.DatabaseIdentityError, match="conflicting workflow"):
        store.initialize_database(benchmark, store.BENCHMARK)
    with pytest.raises(store.DatabaseIdentityError, match="conflicting workflow"):
        store.list_verifications(benchmark, kind=store.BENCHMARK)
    assert benchmark.read_bytes() == before


def test_benchmark_writer_cannot_write_into_workstation_audit_location(http):
    _, workstation = http
    benchmark = workstation.parent.parent / "pilot" / "aod.sqlite"
    store.initialize_database(benchmark, store.BENCHMARK)
    writer = store.RecommendationWriter(benchmark, workstation.parent / "audit", kind=store.BENCHMARK)
    with pytest.raises(store.DatabaseIdentityError, match="Audit directory"):
        writer.save(AgentRun(package_id="SYN", path="B"))
    assert not workstation.parent.exists()


def test_benchmark_runner_refuses_orphaned_records_before_ollama(http, tmp_path, monkeypatch, capsys):
    _, workstation = http
    database = workstation.parent.parent / "pilot" / "aod.sqlite"
    store.initialize_database(database, store.BENCHMARK)
    store.RecommendationWriter(database, database.parent / "audit", kind=store.BENCHMARK).save(
        AgentRun(package_id="SYN", path="B", status=RunStatus.FINISHED)
    )
    before = database.read_bytes()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["run_benchmark", "--tag=pilot"])
    monkeypatch.setattr(benchmark_module, "ollama_num_parallel", lambda: pytest.fail("Ollama should not be queried"))
    with pytest.raises(SystemExit) as exc:
        benchmark_module.main()
    assert exc.value.code == 2 and "original run manifest" in capsys.readouterr().err
    assert database.read_bytes() == before and not (database.parent / "manifest.json").exists()


def test_legacy_manifest_cannot_claim_an_unrelated_schema(http):
    _, workstation = http
    benchmark = workstation.parent.parent / "pilot" / "aod.sqlite"
    _legacy_store(benchmark, source="benchmark", manifest=True)
    with closing(sqlite3.connect(benchmark)) as con, con:
        con.execute("DROP TABLE decisions")
        con.execute("CREATE TABLE decisions (id INTEGER PRIMARY KEY)")
    before = benchmark.read_bytes()
    with pytest.raises(store.DatabaseIdentityError, match="Unknown audit database schema"):
        store.initialize_database(benchmark, store.BENCHMARK)
    assert benchmark.read_bytes() == before
