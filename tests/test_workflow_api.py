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
    assert client.get("/api/verifications?source=benchmark").status_code == 200
    for route, extra in [("decision", {"decision":"REJECTED"}), ("payment-confirmation", {"payment": PAYMENT}),
                         ("actions/example/retry", {})]:
        assert client.post(url+"/"+route+"?source=benchmark", json=MANAGER | extra).status_code == 403
    assert client.get(url+"/actions?source=benchmark").status_code == 403


def test_api_missing_confirmation_and_retry(http):
    client, db = http
    vid, other = save(db), save(db)
    url = f"/api/verifications/{vid}"
    result = client.post(url+"/decision", json=MANAGER | {"decision":"APPROVED"}).json()
    assert result["decision"] == "APPROVED" and result["needs_confirmation"]
    action, = result["actions"]
    assert action["status"] == "FAILED" and action["error"] and action["retryable"]
    confirm = url+"/payment-confirmation"
    assert client.post(confirm, json=MANAGER | {"payment":PAYMENT}).status_code == 200
    assert client.post(confirm, json=MANAGER | {"payment":PAYMENT | {"amount":"110"}}).status_code == 409
    suffix = f"/actions/{action['id']}/retry"
    client.post(f"/api/verifications/{other}/decision", json=MANAGER | {"decision":"REJECTED"})
    assert client.post(f"/api/verifications/{other}"+suffix,json=MANAGER).status_code == 404
    done = client.post(url+suffix,json=MANAGER).json()
    assert done["actions"][0]["id"] == action["id"]
    assert (done["actions"][0]["status"],done["actions"][0]["attempt_count"]) == ("DONE",2)
    assert client.post(url+suffix,json=MANAGER).json() == done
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
    detail = client.get(url).json()
    assert detail["row"]["decision"] == "APPROVED" and "audit_path" not in detail["row"]


def test_legacy_streamlit_has_no_direct_decision_writer():
    path = Path(api.__file__).parent / "ui/app.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.alias) and n.name == "approve" for n in ast.walk(tree))
    assert "Use the web workstation for manager decisions" in path.read_text(encoding="utf-8")
