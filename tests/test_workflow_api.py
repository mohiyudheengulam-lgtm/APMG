"""Synthetic HTTP integration checks for workstation financial controls."""
import ast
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
    vid = save(db)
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
    vid, other = save(db), save(db)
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
    assert not client.get(url+"/actions").json()["decision_eligible"]
    assert client.post(url+"/decision", json=MANAGER | {"decision":"APPROVED","payment":PAYMENT}).status_code == 409
    benchmark = db.parent.parent / "benchmark" / db.name
    bid = save(benchmark)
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


def test_api_projection_failure_recovers_committed_decision(http):
    client, db = http
    vid = save(db)
    (db.parent/"audit"/f"{vid}.json").write_text("broken trace")
    url = f"/api/verifications/{vid}"
    response = client.post(url+"/decision",json=MANAGER | {"decision":"APPROVED","payment":PAYMENT})
    assert response.status_code == 503 and str(db.parent) not in response.text
    stored = client.get(url+"/actions").json()
    assert stored["decision"] == "APPROVED" and not stored["decision_eligible"]
    assert stored["actions"][0]["status"] == "PENDING"
    workflow_url = f"/api/workflows/{vid}"
    assert client.get(workflow_url).json()["status"] == "PAYMENT_AUTHORIZATION_PENDING"
    pending_history = client.get(workflow_url + "/history").json()
    assert [event["new_status"] for event in pending_history] == ["PAYMENT_AUTHORIZATION_PENDING"]
    action = stored["actions"][0]
    assert client.post(url + f"/actions/{action['id']}/retry", json=MANAGER).status_code == 200
    assert client.get(workflow_url).json()["status"] == "RESOLVED"
    assert [event["new_status"] for event in client.get(workflow_url + "/history").json()] == [
        "PAYMENT_AUTHORIZATION_PENDING", "RESOLVED",
    ]
    detail = client.get(url).json()
    assert detail["row"]["decision"] == "APPROVED" and "audit_path" not in detail["row"]


def test_legacy_streamlit_has_no_direct_decision_writer():
    path = Path(api.__file__).parent / "ui/app.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.alias) and n.name == "approve" for n in ast.walk(tree))
    assert "Use the web workstation for manager decisions" in path.read_text(encoding="utf-8")


def test_workflow_read_routes_filter_and_isolate(http):
    client, db = http
    assert client.get("/api/workflows").json() == []
    pending = save(db)
    unset = save(db, status=RunStatus.ERROR)
    rejected = save(db)
    base = f"/api/verifications/{rejected}"
    assert client.post(base + "/decision", json=MANAGER | {"decision": "REJECTED"}).status_code == 200
    look = "/api/workflows"
    for status, vid in (("unset", unset), ("PENDING_MANAGER_REVIEW", pending), ("REPORT_AWAITING_APPROVAL", rejected)):
        listed = client.get(look, params={"status": status}).json()
        assert [row["id"] for row in listed] == [vid]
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
