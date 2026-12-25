"""Chat mode: deterministic command routing, grounded answers from the saved record, no new decision paths."""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from agent_on_duty import api, chat
from agent_on_duty.audit import store
from test_post_decision_actions import save

MANAGER = {"role": "manager", "reviewer": "Synthetic manager"}


@pytest.mark.parametrize(("message", "kind", "package", "path", "assisted"), [
    ("verify PKG-003 with OKF", "verify", "PKG-003", "B", False),
    ("Check pkg-014 using path A", "verify", "PKG-014", "A", False),
    ("run PKG-022 with RAG in assisted mode", "verify", "PKG-022", "A", True),
    ("what is pending?", "pending", None, "B", False),
    ("Which invoices need my attention", "pending", None, "B", False),
    ("reject it", "decide", None, "B", False),
    ("draft the supplier email", "email", None, "B", False),
    ("show PKG-003", "show", "PKG-003", "B", False),
    ("PKG-003", "show", "PKG-003", "B", False),
    ("why was it flagged?", "question", None, "B", False),
    ("which clause did PKG-004 cite for the surcharge?", "question", "PKG-004", "B", False),
    ("help", "help", None, "B", False),
    ("why was PKG-003 flagged and what did the manager decide?", "question", "PKG-003", "B", False),
    ("should I reject it?", "question", None, "B", False),
    ("approve PKG-003", "decide", "PKG-003", "B", False),
])
def test_parse(message, kind, package, path, assisted):
    intent = chat.parse(message)
    assert (intent.kind, intent.package, intent.path, intent.assisted) == (kind, package, path, assisted)


def test_parse_preselects_the_named_decision():
    assert chat.parse("reject it").decision == "REJECTED"
    assert chat.parse("approve PKG-003").decision == "APPROVED"
    assert chat.parse("open the decision controls").decision is None


def test_parse_verification_id():
    assert chat.parse("open 35737849e806").verification_id == "35737849e806"


def test_case_file_lists_findings_with_citations():
    row = {"id": "abc123abc123", "package_id": "PKG-003", "path": "B", "run_status": "finished",
           "recommendation": "FLAGGED_PRICE_MISMATCH", "decision": None}
    audit = {"findings": [{"flag": "FLAGGED_PRICE_MISMATCH", "item_no": "BF-1", "expected": "9.8", "actual": "10.58",
                           "amount": "7.80", "formula": "(10.58 - 9.8) x 10",
                           "evidence": [{"document": "inv.pdf", "page": 1}, {"document": "po.pdf", "page": 1}]}],
             "steps": [{}] * 5, "seconds_total": 53, "prompt_tokens_total": 21708, "invalid_tool_calls": 1}
    text = chat.case_file(row, audit, "PENDING_MANAGER_REVIEW", None)
    assert "item BF-1 · expected 9.8, invoiced 10.58 · impact 7.80 EUR" in text
    assert "evidence: inv.pdf page 1, po.pdf page 1" in text
    assert "not yet recorded" in text and "PENDING_MANAGER_REVIEW" in text


def test_answer_uses_case_file_and_recent_history():
    seen = {}

    class Client:
        def chat(self, **kwargs):
            seen.update(kwargs)
            return SimpleNamespace(message=SimpleNamespace(content="<think>x</think>Because of item BF-1."),
                                   prompt_eval_count=300, total_duration=2_000_000_000)

    history = [{"role": "user", "content": f"q{i}"} for i in range(10)]
    result = chat.answer("why?", "CASEFILE-TEXT", history, client=Client())
    assert result.text == "Because of item BF-1." and result.seconds == 2.0
    assert "CASEFILE-TEXT" in seen["messages"][0]["content"]
    assert len(seen["messages"]) == 1 + chat.MAX_HISTORY + 1
    assert seen["options"]["temperature"] == 0 and seen["think"] is False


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


@pytest.fixture
def model(monkeypatch):
    contexts = []

    def fake_answer(question, context, history=None, client=None):
        contexts.append(context)
        return chat.Answer(text="From the saved record.", prompt_tokens=10, seconds=0.1)

    monkeypatch.setattr(chat, "answer", fake_answer)
    return contexts


def test_question_is_answered_from_the_saved_record(http, model):
    client, db = http
    vid = save(db, flagged=True)
    body = client.post("/api/chat", json={"message": "why was it flagged?", "verification_id": vid}).json()
    assert body["reply"] == "From the saved record." and body["verification_id"] == vid
    assert "FLAGGED_SURCHARGE" in model[0] and "synthetic.pdf page 1" in model[0]
    assert body["grounding"]["report"] is False


def test_question_reads_the_saved_report_after_rejection(http, model):
    client, db = http
    vid = save(db, flagged=True)
    decided = client.post(f"/api/verifications/{vid}/decision",
                          json=MANAGER | {"decision": "REJECTED", "override_reason": "Surcharge not agreed"})
    assert decided.status_code == 200
    body = client.post("/api/chat", json={"message": "what does the report say?", "verification_id": vid}).json()
    assert body["grounding"]["report"] is True
    assert "Report text:" in model[0] and "REJECTED by Synthetic manager" in model[0]


def test_question_without_a_verification_asks_which(http, model):
    client, _ = http
    body = client.post("/api/chat", json={"message": "why was it flagged?"}).json()
    assert "Which verification" in body["reply"] and model == []


def test_decide_and_email_only_open_the_manager_controls(http, model):
    client, db = http
    vid = save(db, flagged=True)
    expected = {"reject it": {"decision": "REJECTED"}, "draft the email": {}}
    for message, preselect in expected.items():
        body = client.post("/api/chat", json={"message": message, "verification_id": vid}).json()
        assert body["actions"] == [{"type": "decision", "verification_id": vid} | preselect]
    with store.connect(db) as con:
        assert con.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == 0
    assert model == []


def test_pending_and_show(http, model):
    client, db = http
    vid = save(db, flagged=True)
    pending = client.post("/api/chat", json={"message": "what is pending?"}).json()
    assert [i["id"] for i in pending["actions"][0]["items"]] == [vid]
    shown = client.post("/api/chat", json={"message": f"open {vid}"}).json()
    assert shown["verification_id"] == vid and shown["actions"][0]["type"] == "verification"


def test_verify_queues_the_same_job_as_the_verify_page(http, monkeypatch):
    client, _ = http
    queued = []
    monkeypatch.setattr(api, "_enqueue", lambda package, path, assisted: queued.append((package, path, assisted)) or {"id": "job1"})
    body = client.post("/api/chat", json={"message": "verify PKG-003 with OKF"}).json()
    assert queued == [("PKG-003", "B", False)]
    assert body["actions"] == [{"type": "job", "job_id": "job1"}]


def test_verify_unknown_package_explains(http):
    client, _ = http
    body = client.post("/api/chat", json={"message": "verify PKG-999"}).json()
    assert body["actions"] == [] and "could not start" in body["reply"]


def test_model_offline_is_reported_in_the_chat(http, monkeypatch):
    client, db = http
    vid = save(db, flagged=True)

    def offline(*args, **kwargs):
        raise ConnectionError("refused")

    monkeypatch.setattr(chat, "answer", offline)
    body = client.post("/api/chat", json={"message": "why?", "verification_id": vid}).json()
    assert "not reachable" in body["reply"]
