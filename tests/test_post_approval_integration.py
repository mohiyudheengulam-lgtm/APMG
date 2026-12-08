"""Cross-check merged verification evidence through the workstation report lifecycle."""

import hashlib
import json

from agent_on_duty.agent.react import AgentRun, RunStatus
from test_post_decision_actions import RELIABLE_EVIDENCE
from agent_on_duty.audit.store import WORKSTATION, RecommendationWriter, initialize_database
from agent_on_duty.schemas import Recommendation
from agent_on_duty.tools.calc import quantity_variance
from test_calc_round2 import GR_REF, INV_P2, PO, invoice, line, receipt
from test_report_approval import target
from test_report_lifecycle import _json_ok, _pdf_text
from test_workflow_api import MANAGER, http


def test_merged_calculator_and_ocr_audit_survive_workstation_rejection(http):
    client, db = http
    po_without_price = PO.model_copy(update={
        "lines": [PO.lines[0].model_copy(update={"unit_price": None})],
    })
    gr = receipt(line("10", 8, source=GR_REF))
    inv = invoice(line("10", 4), line("010", 6, source=INV_P2))
    finding, = quantity_variance(po_without_price, gr, inv)
    ocr_metrics = {"ocr_triggered_pages": 1, "ocr_successful_pages": 1, "evidence_lost_pages": 0}
    retrieved_evidence = [{"document": INV_P2.document, "page": INV_P2.page}]
    run = AgentRun(
        package_id="SYN",
        path="B",
        status=RunStatus.FINISHED,
        recommendation=Recommendation(package_id="SYN", findings=[finding]),
        ocr_metrics=ocr_metrics,
        retrieved_evidence=retrieved_evidence,
    )
    audit_dir = db.parent / "audit"
    initialize_database(db, WORKSTATION)
    vid = RecommendationWriter(db, audit_dir, kind=WORKSTATION).save(run, evidence=RELIABLE_EVIDENCE)
    base = f"/api/verifications/{vid}"
    rejected = _json_ok(client.post(base + "/decision", json=MANAGER | {"decision": "REJECTED"}))
    assert rejected["decision"] == "REJECTED"
    detail = _json_ok(client.get(f"/api/workflows/{vid}"))
    assert detail["status"] == "REPORT_AWAITING_APPROVAL"
    ledger, = [action["ledger"] for action in detail["actions"] if action["ledger"]]
    assert ledger["outcome"] == "PAYMENT_BLOCKED"
    audit = json.loads((audit_dir / f"{vid}.json").read_text())
    assert audit["ocr_metrics"] == ocr_metrics
    assert audit["retrieved_evidence"] == retrieved_evidence
    assert audit["manager_decision"]["decision"] == "REJECTED"

    report = _json_ok(client.get(base + "/report"))
    preview = client.get(base + "/report/preview", params=target(report))
    assert report["version"] == 1 and report["approval"] is None
    assert preview.status_code == 200
    assert hashlib.sha256(preview.content).hexdigest() == report["sha256"]
    text = _pdf_text(preview.content)
    for expected in (
        "Expected: 8",
        "Actual: 10",
        "Discrepancy impact: Not recorded",
        "Source: INV-3001.pdf (page 1)",
        "Source: INV-3001.pdf (page 2)",
        "Source: GR-3001.pdf (page 1)",
    ):
        assert expected in text
