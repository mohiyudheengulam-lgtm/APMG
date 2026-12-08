"""Synthetic HTTP integration checks for workstation financial controls."""
import ast
import json
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent_on_duty import api
from agent_on_duty.agent.react import RunStatus
from agent_on_duty.audit import reports, store
from agent_on_duty.schemas import Decision
from test_post_decision_actions import save


MANAGER = {"role": "manager", "reviewer": "Synthetic manager"}
PAYMENT = {"supplier": "Supplier A", "invoice_number": "Inv-1", "amount": "102.3000", "currency": "EUR",
           "evidence": "Synthetic invoice page 1", "confirmed": True}


@pytest.fixture
def http(tmp_path, monkeypatch):
    results = tmp_path / "results"
    monkeypatch.setattr(store, "RESULTS", results)
    monkeypatch.setattr(api, "RESULTS", results)
    monkeypatch.setattr(api, "APP_DIR", results / "app")
    monkeypatch.setattr(api, "PACKAGES", tmp_path / "packages")
    monkeypatch.setattr(api, "UPLOADS", tmp_path / "uploads")
    with TestClient(api.app) as client:
        yield client, api.APP_DIR / "aod.sqlite"


def test_api_confirmed_flagged_and_clean(http):
    client, db = http
    for flagged in (False, True):
        vid = save(db, flagged=flagged)
        url = f"/api/verifications/{vid}"
        body = MANAGER | {"decision": "APPROVED", "payment": PAYMENT | {"invoice_number": vid}}
        if flagged:
            assert client.post(url + "/decision", json=body).status_code == 409
            assert client.get(url + "/actions").json()["decision"] is None
            body["override_reason"] = "Reviewed synthetic finding"
        result = client.post(url + "/decision", json=body)
        assert result.status_code == 200
        assert result.json() == client.get(url + "/actions").json()
        action, = result.json()["actions"]
        assert action["ledger"]["outcome"] == "PAYMENT_AUTHORIZED"
        assert action["ledger"]["amount"] == "102.3000"
        assert (action["type"], action["status"], action["attempt_count"]) == ("AUTHORIZE_PAYMENT", "DONE", 1)
        if not flagged:
            workflow = client.get(f"/api/workflows/{vid}")
            assert workflow.status_code == 200
            assert workflow.json()["status"] == "RESOLVED"
    with store.connect(db) as con:
        assert {r[0] for r in con.execute("SELECT amount FROM payment_ledger")} == {"102.3000"}


@pytest.mark.parametrize(("decision","expected"), [
    ("REJECTED", {"BLOCK_PAYMENT": "DONE", "DRAFT_DISCREPANCY_REPORT": "DONE"}),
    ("OVERRIDDEN", {"HOLD_PAYMENT": "DONE"}),
])
def test_api_block_and_hold(http, decision, expected):
    client, db = http
    vid = save(db, flagged=decision == "REJECTED")
    url = f"/api/verifications/{vid}"
    response = client.post(url + "/decision", json=MANAGER | {"decision": decision, "override_reason": "Review"})
    assert response.status_code == 200
    assert {a["type"]: a["status"] for a in response.json()["actions"]} == expected
    assert all(not a["retryable"] for a in response.json()["actions"])
    if decision == "OVERRIDDEN":
        route = f"/api/workflows/{vid}"
        assert client.get(route).json()["status"] == "INTERNAL_REVIEW"
        assert [event["new_status"] for event in client.get(route + "/history").json()] == ["INTERNAL_REVIEW", None]
        assert client.post(url + "/decision", json=MANAGER | {"decision": "REJECTED"}).status_code == 409
        assert client.get(route).json()["status"] == "INTERNAL_REVIEW"


def test_api_report_retry_checks_role_ownership_and_completed_artifact(http):
    client, db = http
    vid, other = save(db, flagged=True), save(db, flagged=True)
    for verification_id in (vid, other):
        store.approve(db, verification_id, Decision.REJECTED, "Synthetic manager", workflow_role="manager")
    url = f"/api/verifications/{vid}"
    report, = [a for a in client.get(url + "/actions").json()["actions"] if a["type"] == reports.ACTION_TYPE]
    assert report["status"] == "PENDING" and report["retryable"]
    suffix = f"/actions/{report['id']}/retry"
    assert client.post(url + suffix, json=MANAGER | {"role": "procurement"}).status_code == 403
    assert client.post(f"/api/verifications/{other}" + suffix, json=MANAGER).status_code == 404
    assert client.post(url + suffix, json=MANAGER).status_code == 200
    path, = (db.parent / "reports").glob("*.pdf")
    path.write_bytes(b"synthetic corruption")
    report, = [a for a in client.get(url + "/actions").json()["actions"] if a["type"] == reports.ACTION_TYPE]
    assert report["status"] == "DONE" and not report["retryable"] and report["error"] == reports.ARTIFACT_UNAVAILABLE
    retry = client.post(url + suffix, json=MANAGER)
    assert retry.status_code == 409 and retry.json()["detail"] == reports.ARTIFACT_UNAVAILABLE
    assert str(path) not in retry.text and path.read_bytes() == b"synthetic corruption"


@pytest.mark.parametrize("route,extra", [("decision", {"decision":"REJECTED"}),
                                          ("payment-confirmation", {"payment":PAYMENT}), ("actions/abc/retry", {})])
def test_api_permissions_apply_to_each_write(http, route, extra):
    client, db = http
    vid = save(db)
    url = f"/api/verifications/{vid}/"
    for actor, code in [({"role":"procurement","reviewer":"Buyer"},403), ({"reviewer":"X"},422),
                        ({"role":"manager"},422), ({"role":"manager","reviewer":"  "},422),
                        ({"role":"unknown","reviewer":"X"},422)]:
        assert client.post(url + route, json=actor | extra).status_code == code
    assert client.get(url + "actions").json()["decision"] is None
    assert client.get("/api/verifications").status_code == 200


def test_api_benchmark_and_failed_verification(http):
    client, db = http
    vid = save(db, status=RunStatus.ERROR)
    url = f"/api/verifications/{vid}"
    assert not client.get(url+"/actions").json()["approval_eligible"]
    assert client.post(url+"/decision", json=MANAGER | {"decision":"APPROVED","payment":PAYMENT}).status_code == 409
    benchmark = db.parent.parent / "benchmark" / db.name
    bid = save(benchmark, kind=store.BENCHMARK)
    url = f"/api/verifications/{bid}"
    original = benchmark.read_bytes()
    assert client.get("/api/verifications?source=benchmark").status_code == 200
    for route, extra in [("decision", {"decision":"REJECTED"}), ("payment-confirmation", {"payment": PAYMENT}),
                         ("actions/example/retry", {})]:
        assert client.post(url+"/"+route+"?source=benchmark", json=MANAGER | extra).status_code == 403
    assert client.get(url+"/actions?source=benchmark").status_code == 403
    assert benchmark.read_bytes() == original


def test_api_missing_confirmation_and_retry(http):
    client, db = http
    vid, other = save(db), save(db)
    url = f"/api/verifications/{vid}"
    result = client.post(url+"/decision", json=MANAGER | {"decision":"APPROVED"}).json()
    assert result["decision"] == "APPROVED" and result["needs_confirmation"]
    action, = result["actions"]
    assert action["status"] == "FAILED" and action["error"] and action["retryable"]
    saved = f"/api/workflows/{vid}"
    assert client.get(saved).json()["status"] == "PAYMENT_AUTHORIZATION_PENDING"
    failed_history = client.get(saved + "/history").json()
    assert [(e["outcome"], e["new_status"]) for e in failed_history] == [
        ("DONE", "PAYMENT_AUTHORIZATION_PENDING"), ("FAILED", None),
    ]
    confirm = url+"/payment-confirmation"
    assert client.post(confirm, json=MANAGER | {"payment":PAYMENT}).status_code == 200
    assert client.post(confirm, json=MANAGER | {"payment":PAYMENT | {"amount":"110"}}).status_code == 409
    suffix = f"/actions/{action['id']}/retry"
    client.post(f"/api/verifications/{other}/decision", json=MANAGER | {"decision":"REJECTED"})
    assert client.post(f"/api/verifications/{other}"+suffix,json=MANAGER).status_code == 404
    done = client.post(url+suffix,json=MANAGER).json()
    assert done["actions"][0]["id"] == action["id"]
    assert (done["actions"][0]["status"],done["actions"][0]["attempt_count"]) == ("DONE",2)
    finished_history = client.get(saved + "/history").json()
    assert finished_history[:-1] == failed_history and finished_history[-1]["new_status"] == "RESOLVED"
    assert client.get(saved).json()["status"] == "RESOLVED"
    assert client.post(url+suffix,json=MANAGER).json() == done
    assert client.post(confirm, json=MANAGER | {"payment": PAYMENT | {"amount": "110"}}).status_code == 409
    assert client.post(url + "/decision", json=MANAGER | {"decision": "REJECTED"}).status_code == 409
    assert client.get(saved + "/history").json() == finished_history
    assert client.get(saved).json()["actions"][0]["ledger"]["amount"] == PAYMENT["amount"]
    assert client.get(url+"/actions").json() == done


@pytest.mark.parametrize("change", [{"amount":0.1},{"amount":"0"},{"confirmed":False},{"currency":""},{"evidence":" "}])
def test_api_payment_validation(http, change):
    client, db = http
    url = f"/api/verifications/{save(db)}/decision"
    assert client.post(url,json=MANAGER | {"decision":"APPROVED","payment":PAYMENT | change}).status_code == 422


@pytest.mark.parametrize("damage", ["missing", "corrupt", "wrong-verification", "incomplete"])
@pytest.mark.parametrize("decision", ["APPROVED", "REJECTED"])
def test_api_projection_failure_recovers_committed_decision(http, damage, decision):
    client, db = http
    vid = save(db, flagged=decision == "REJECTED")
    path = db.parent / "audit" / f"{vid}.json"
    original_record = json.loads(path.read_bytes())
    original_record["notes"] = ["Synthetic receipt from Zürich"]
    original = json.dumps(original_record, ensure_ascii=False).encode("utf-8")
    path.write_bytes(original)
    if damage == "missing":
        path.rename(path.with_suffix(".backup"))
    elif damage == "corrupt":
        path.write_bytes(b"broken trace")
    elif damage == "wrong-verification":
        path.write_text('{"verification_id": "another-verification", "steps": []}')
    else:
        path.write_text(json.dumps({"verification_id": vid}))
    damaged = path.read_bytes() if path.exists() else None
    url = f"/api/verifications/{vid}"
    body = MANAGER | {"decision": decision}
    if decision == "APPROVED":
        body["payment"] = PAYMENT
    response = client.post(url + "/decision", json=body)
    # The decision and intents already committed. Return their actual outcomes and the pending projection.
    assert response.status_code == 200 and str(db.parent) not in response.text
    stored = client.get(url + "/actions").json()
    assert stored == response.json()
    assert stored["decision"] == decision and not stored["decision_eligible"]
    assert stored["audit_sync_warning"] == store.AUDIT_SYNC_WARNING
    assert {a["type"] for a in stored["actions"]} == (
        {"AUTHORIZE_PAYMENT"} if decision == "APPROVED" else {"BLOCK_PAYMENT", "DRAFT_DISCREPANCY_REPORT"}
    )
    assert all(a["status"] == "DONE" and a["attempt_count"] == 1 for a in stored["actions"])
    expected_ledger = "PAYMENT_AUTHORIZED" if decision == "APPROVED" else "PAYMENT_BLOCKED"
    assert [a["ledger"]["outcome"] for a in stored["actions"] if a["ledger"]] == [expected_ledger]
    detail = client.get(url).json()
    assert detail["row"]["decision"] == decision and "audit_path" not in detail["row"]
    assert "steps" not in detail["audit"]
    assert client.post(url + "/decision", json=body).status_code == 409
    with TestClient(api.app) as reopened:
        workflow = reopened.get(f"/api/workflows/{vid}").json()
        assert workflow["decision"] == decision and workflow["audit_sync_warning"] == store.AUDIT_SYNC_WARNING
    with closing(store.connect(db)) as con:
        for table, count in (("decisions", 1), ("payment_ledger", 1),
                             ("report_versions", int(decision == "REJECTED"))):
            assert con.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == count
    assert not store.repair_decision_audit(db, vid)
    assert (path.read_bytes() if path.exists() else None) == damaged
    if path.exists():
        path.rename(path.with_suffix(".damaged"))
    path.write_bytes(original)
    assert store.repair_decision_audit(db, vid)
    assert client.get(url + "/actions").json() == stored | {"audit_sync_warning": None}
    repaired = json.loads(path.read_bytes())
    assert repaired.pop("manager_decision")["decision"] == decision
    assert repaired.pop("review_state") == "REVIEWED"
    del original_record["manager_decision"], original_record["review_state"]
    assert repaired == original_record


def test_api_precommit_failure_leaves_no_decision_or_actions(http):
    client, db = http
    vid = save(db, flagged=False)
    path = db.parent / "audit" / f"{vid}.json"
    original = path.read_bytes()
    with closing(store.connect(db)) as con, con:
        con.execute("""CREATE TRIGGER synthetic_abort BEFORE INSERT ON actions
                       BEGIN SELECT RAISE(ABORT, 'synthetic write failure'); END""")
    url = f"/api/verifications/{vid}"
    response = client.post(url + "/decision", json=MANAGER | {"decision": "APPROVED", "payment": PAYMENT})
    assert response.status_code == 503
    state = client.get(url + "/actions").json()
    assert state["decision"] is None and state["decision_eligible"]
    assert state["audit_sync_warning"] is None and state["actions"] == []
    assert path.read_bytes() == original
    with closing(store.connect(db)) as con:
        for table in ("decisions", "actions", "workflow_signoffs", "payment_confirmations", "payment_ledger",
                      "decision_audit_sync_pending"):
            assert con.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0


def test_legacy_streamlit_has_no_direct_decision_writer():
    path = Path(api.__file__).parent / "ui/app.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.alias) and n.name == "approve" for n in ast.walk(tree))
    assert "Use the web workstation for manager decisions" in path.read_text(encoding="utf-8")


def test_workflow_read_routes_filter_and_isolate(http):
    client, db = http
    assert client.get("/api/workflows").json() == []
    pending = save(db)
    failed = save(db, status=RunStatus.ERROR)
    unset = "unknown-status"
    with closing(store.connect(db)) as con, con:
        con.execute("""INSERT INTO verifications (id, package_id, path, created_at, run_status, audit_path)
                       VALUES (?, 'SYN', 'B', 'then', 'unknown', 'unused')""", (unset,))
    rejected = save(db, flagged=True)
    base = f"/api/verifications/{rejected}"
    assert client.post(base + "/decision", json=MANAGER | {"decision": "REJECTED"}).status_code == 200
    look = "/api/workflows"
    for status, vid in (("unset", unset), ("PENDING_MANAGER_REVIEW", pending), ("REPORT_AWAITING_APPROVAL", rejected)):
        listed = client.get(look, params={"status": status}).json()
        assert {row["id"] for row in listed} == ({vid, failed} if status == "PENDING_MANAGER_REVIEW" else {vid})
    detail = client.get(f"{look}/{rejected}").json()
    assert detail["status"] == "REPORT_AWAITING_APPROVAL"
    assert detail["report"]["version"] == 1 and detail["report"]["dispatch"] is None
    assert len(detail["actions"]) == 2
    assert client.get(f"{look}/{unset}").json()["status"] is None
    history = client.get(f"{look}/{rejected}/history").json()
    assert [event["new_status"] for event in history] == ["REPORT_DRAFT_PENDING", None, "REPORT_AWAITING_APPROVAL"]
    assert client.get(f"{look}/{pending}/history").json() == []
    for path in (look, f"{look}/{rejected}", f"{look}/{rejected}/history"):
        assert client.get(path, params={"source": "bench"}).status_code == 403
        assert client.patch(path, json={"status": "RESOLVED"}).status_code == 405
    assert client.get(look, params={"status": "whatever"}).status_code == 422
    assert client.get(f"{look}/missing/history").status_code == 404


def test_workflow_reads_redact_private_action_errors(http):
    client, db = http
    vid = save(db)
    with store.connect(db) as con:
        con.execute("""CREATE TRIGGER fail_ledger BEFORE INSERT ON payment_ledger
                       BEGIN SELECT RAISE(FAIL, 'private database diagnostic'); END""")
    assert client.post(f"/api/verifications/{vid}/decision", json=MANAGER | {
        "decision": "APPROVED", "payment": PAYMENT,
    }).status_code == 200
    detail = client.get(f"/api/workflows/{vid}").json()
    history = client.get(f"/api/workflows/{vid}/history").json()
    assert detail["status"] == "PAYMENT_AUTHORIZATION_PENDING"
    assert detail["actions"][0]["error"] == history[-1]["error"]
    assert "private database diagnostic" not in history[-1]["error"]
    assert client.get("/api/workflows").json()[0]["has_failure"]


@pytest.mark.parametrize("run_status", [RunStatus.ERROR, RunStatus.STEP_LIMIT])
@pytest.mark.parametrize(("decision", "kind", "outcome"), [
    ("REJECTED", "BLOCK_PAYMENT", "PAYMENT_BLOCKED"),
    ("OVERRIDDEN", "HOLD_PAYMENT", "PAYMENT_ON_HOLD"),
])
def test_incomplete_run_requires_reason_and_never_authorizes_or_drafts(http, run_status, decision, kind, outcome):
    client, db = http
    vid = save(db, flagged=True, status=run_status)  # Partial findings must not drive a supplier report.
    url = f"/api/verifications/{vid}"
    workflow_url = f"/api/workflows/{vid}"
    before = client.get(workflow_url).json()
    assert before["status"] == "PENDING_MANAGER_REVIEW"
    assert before["decision_eligible"] and before["incomplete_run"]
    assert not before["approval_eligible"] and not before["rejection_creates_report"]
    for body, code in [
        (MANAGER | {"decision": "APPROVED", "override_reason": "Tried", "payment": PAYMENT}, 409),
        (MANAGER | {"decision": decision, "override_reason": "  "}, 409),
        (MANAGER | {"decision": decision, "role": "procurement", "override_reason": "Reason"}, 403),
    ]:
        assert client.post(url + "/decision", json=body).status_code == code
    assert client.get(workflow_url).json() == before

    audit = db.parent / "audit" / f"{vid}.json"
    audit.write_bytes(b"synthetic damaged audit")
    body = MANAGER | {"decision": decision, "override_reason": "Verification did not finish"}
    with closing(store.connect(db)) as con, con:
        con.execute("""CREATE TRIGGER synthetic_block BEFORE INSERT ON payment_ledger
                       BEGIN SELECT RAISE(FAIL, 'synthetic write failure'); END""")
    response = client.post(url + "/decision", json=body)
    assert response.status_code == 200
    failed, = response.json()["actions"]
    assert failed["type"] == kind and failed["status"] == "FAILED" and failed["retryable"]
    assert response.json()["audit_sync_warning"] == store.AUDIT_SYNC_WARNING
    with closing(store.connect(db)) as con, con:
        con.execute("DROP TRIGGER synthetic_block")
    retry_url = url + f"/actions/{failed['id']}/retry"
    assert client.post(retry_url, json=MANAGER | {"role": "procurement"}).status_code == 403
    result = client.post(retry_url, json=MANAGER)
    assert result.status_code == 200
    actual, = result.json()["actions"]
    assert actual["status"] == "DONE" and actual["attempt_count"] == 2
    assert actual["ledger"]["outcome"] == outcome
    assert client.post(retry_url, json=MANAGER).json() == result.json()
    assert client.post(url + "/decision", json=body).status_code == 409
    detail = client.get(workflow_url).json()
    assert (detail["status"], detail["decision"], detail["reason"]) == ("INTERNAL_REVIEW", decision, body["override_reason"])
    assert detail["report"] is None and detail["audit_sync_warning"] == store.AUDIT_SYNC_WARNING
    assert [event["new_status"] for event in client.get(workflow_url + "/history").json()] == ["INTERNAL_REVIEW", None, None]
    assert audit.read_bytes() == b"synthetic damaged audit"


@pytest.mark.parametrize("evidence", ["empty", "missing", "malformed", "mismatched", "no-recommendation"])
def test_finished_rejection_without_reliable_findings_stops_at_internal_review(http, evidence):
    client, db = http
    vid = save(db, flagged=evidence != "empty")
    if evidence != "empty":
        payload = {"missing": None, "malformed": "{", "mismatched": '{"package_id":"other","findings":[]}',
                   "no-recommendation": None}[evidence]
        with closing(store.connect(db)) as con, con:
            con.execute("UPDATE verifications SET recommendation_json = ? WHERE id = ?", (payload, vid))
            if evidence == "no-recommendation":
                con.execute("UPDATE verifications SET recommendation = NULL WHERE id = ?", (vid,))
    url = f"/api/verifications/{vid}"
    before = client.get(url + "/actions").json()
    assert before["decision_eligible"] and not before["rejection_creates_report"]
    assert before["approval_eligible"] == (evidence != "no-recommendation")
    body = MANAGER | {"decision": "REJECTED"}
    result = client.post(url + "/decision", json=body)
    assert result.status_code == 200
    action, = result.json()["actions"]
    assert result.json()["decision"] == "REJECTED"
    assert (action["type"], action["status"], action["ledger"]["outcome"]) == ("BLOCK_PAYMENT", "DONE", "PAYMENT_BLOCKED")
    assert client.post(url + "/decision", json=body).status_code == 409
    detail = client.get(f"/api/workflows/{vid}").json()
    assert detail["status"] == "INTERNAL_REVIEW" and detail["report"] is None
    assert [event["new_status"] for event in client.get(f"/api/workflows/{vid}/history").json()] == ["INTERNAL_REVIEW", None]
    assert not (db.parent / "reports").exists()
    with closing(store.connect(db)) as con:
        for table, count in (("decisions", 1), ("payment_ledger", 1), ("report_versions", 0)):
            assert con.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == count
