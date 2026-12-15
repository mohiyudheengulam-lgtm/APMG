"""Synthetic OCR policy and durable workflow gates."""
from contextlib import closing
from decimal import Decimal
from types import SimpleNamespace

import pytest

from agent_on_duty.audit import actions, store
from agent_on_duty.evidence import EvidenceReason, EvidenceVerdict, assess_evidence
from agent_on_duty.extraction.check import Check, ExtractionCheck, check_completeness, reconcile_ocr_page
from agent_on_duty.extraction.extract import DocType, ExtractedDocument, ExtractedPackage, OCRStatus, PageText, ocr_report
from agent_on_duty.schemas import Decision, Finding, Flag, GoodsReceipt, Invoice, LineItem, PurchaseOrder, Recommendation, SourceRef, Surcharge
from test_post_decision_actions import confirm, rows, save
from test_workflow_api import MANAGER, PAYMENT, http


def _evidence_inputs(lost_kind=None, *, omit_receipt=False, missing_metadata=False):
    docs = []
    submitted = {}
    for kind, cls, fields in [
        (DocType.INVOICE, Invoice, {"invoice_number": "I", "po_number": "P", "vendor": "Vendor"}),
        (DocType.PURCHASE_ORDER, PurchaseOrder, {"po_number": "P", "vendor": "Vendor"}),
        (DocType.GOODS_RECEIPT, GoodsReceipt, {"receipt_number": "R", "po_number": "P"}),
    ]:
        if omit_receipt and kind == DocType.GOODS_RECEIPT:
            continue
        name = f"{kind}.pdf"
        ref = SourceRef(document=name, page=1)
        line = LineItem(item_no="10/20", description="", quantity=Decimal(2), source=ref)
        docs.append(ExtractedDocument(filename=name, doc_type=kind, pages=[PageText(page=1, text="10/20 2")],
                                      record=cls(source=ref, lines=[line], **fields)))
        submitted[kind.value] = {"document": name}
    if lost_kind:
        if lost_kind not in {doc.doc_type for doc in docs}:
            docs.append(ExtractedDocument(filename="other.pdf", doc_type=lost_kind, pages=[]))
        target = next(d for d in docs if d.doc_type == lost_kind)
        target.pages.append(PageText(page=2, text="", ocr_status=OCRStatus.FAILED))
    pkg = ExtractedPackage(package_id="SYN", documents=docs)
    finding = Finding(flag=Flag.QUANTITY_MISMATCH, item_no="10/20", expected=1, actual=2,
                      evidence=[SourceRef(document="goods_receipt.pdf", page=1)])
    run = SimpleNamespace(ocr_metrics=None if missing_metadata else ocr_report(docs),
                          recommendation=Recommendation(package_id="SYN", findings=[finding]),
                          submitted=submitted, cited_clauses=[], retrieved_evidence=[], mode="assisted")
    # The receipt differs from the PO. A real discrepancy does not invalidate OCR evidence.
    check = ExtractionCheck(status="uncertain", checks=[
        Check(document="goods_receipt.pdf", name="same items as the purchase order", ok=False),
    ])
    return run, pkg, check


@pytest.mark.parametrize(("options", "status", "code"), [
    ({}, "RELIABLE", None),
    ({"lost_kind": DocType.PURCHASE_ORDER}, "UNRELIABLE", "REQUIRED_OCR_LOSS"),
    ({"lost_kind": DocType.MSA}, "RELIABLE", "NONCRITICAL_OCR_LOSS"),
    ({"lost_kind": DocType.GUIDELINE}, "UNCERTAIN", "OCR_RELEVANCE_UNCERTAIN"),
    ({"omit_receipt": True}, "UNCERTAIN", "REQUIRED_RECORD_MISSING"),
    ({"missing_metadata": True}, "UNCERTAIN", "OCR_METADATA_MISSING"),
])
def test_assess_evidence(options, status, code):
    run, pkg, check = _evidence_inputs(**options)
    verdict = assess_evidence(run, pkg, check, check_completeness(pkg))
    assert verdict.status == status
    if code:
        reason = next(reason for reason in verdict.reasons if reason.code == code)
        if options.get("lost_kind"):
            assert reason.document and reason.page == 2


def test_surcharge_requires_readable_applicable_msa():
    run, pkg, check = _evidence_inputs(DocType.MSA)
    run.submitted["invoice"]["surcharges"] = [{"label": "Fee", "amount": "5"}]
    verdict = assess_evidence(run, pkg, check, check_completeness(pkg))
    assert verdict.status == "UNRELIABLE"
    assert {r.code for r in verdict.reasons} >= {"REQUIRED_OCR_LOSS", "REQUIRED_CONTRACT_UNVERIFIED"}


@pytest.mark.parametrize("decision", ["REJECTED", "OVERRIDDEN"])
@pytest.mark.parametrize("status", ["UNCERTAIN", "UNRELIABLE"])
def test_direct_decision_and_audit_loss(http, status, decision):
    client, db = http
    verdict = EvidenceVerdict(status=status, reasons=[EvidenceReason(code="REQUIRED_OCR_LOSS", document="PO.pdf", page=2)])
    vid = save(db, flagged=True, evidence=verdict)
    audit = db.parent / "audit" / f"{vid}.json"
    audit.write_bytes(b"synthetic damaged audit")
    url = f"/api/verifications/{vid}"
    assert client.post(url+"/decision", json=MANAGER | {"decision": "APPROVED", "override_reason": "Reason",
                                                       "payment": PAYMENT}).status_code == 409
    assert client.post(url+"/decision", json=MANAGER | {"decision": decision}).status_code == 409
    response = client.post(url+"/decision", json=MANAGER | {"decision": decision, "override_reason": "Unreadable PO"})
    assert response.status_code == 200 and response.json()["audit_sync_warning"]
    detail = client.get(f"/api/workflows/{vid}").json()
    assert detail["evidence_verdict"] == verdict.model_dump()
    assert detail["decision"] == decision and detail["status"] == "INTERNAL_REVIEW" and detail["report"] is None
    outcome = detail["actions"][0]["ledger"]["outcome"]
    assert outcome == ("PAYMENT_BLOCKED" if decision == "REJECTED" else "PAYMENT_ON_HOLD")
    assert len(detail["actions"]) == 1


def test_legacy_pending_approval_blocks_confirmation_retry_and_execution(http):
    client, db = http
    vid = save(db)
    store.approve(db, vid, Decision.APPROVED, "Original manager", workflow_role="manager")
    action, = rows(db, "actions")
    with closing(store.connect(db)) as con, con:
        con.execute("ALTER TABLE verifications DROP COLUMN evidence_verdict")
    url = f"/api/verifications/{vid}"
    assert client.post(url+"/payment-confirmation", json=MANAGER | {"payment": PAYMENT}).status_code == 409
    retry_url = url + f"/actions/{action['id']}/retry"
    assert client.post(retry_url, json=MANAGER).status_code == 409
    result, = actions.run_pending_actions(db, vid, confirmation=confirm(vid))
    assert result["status"] == "FAILED" and result["error"] == store.EVIDENCE_BLOCKED
    assert client.post(retry_url, json=MANAGER).status_code == 409
    assert rows(db, "payment_ledger") == rows(db, "payment_confirmations") == []
    detail = client.get(f"/api/workflows/{vid}").json()
    assert detail["decision"] == "APPROVED" and detail["evidence_verdict"]["status"] == "UNCERTAIN"
    assert not detail["actions"][0]["retryable"]


def test_missing_verdict_blocks_approval_and_reliable_discrepancy_can_draft(http):
    client, db = http
    vid = save(db, evidence=None)
    response = client.post(f"/api/verifications/{vid}/decision", json=MANAGER | {"decision": "APPROVED", "payment": PAYMENT})
    assert response.status_code == 409 and rows(db, "decisions") == []
    run, pkg, check = _evidence_inputs()
    vid = save(db, flagged=True, evidence=assess_evidence(run, pkg, check, check_completeness(pkg)))
    response = client.post(f"/api/verifications/{vid}/decision", json=MANAGER | {"decision": "REJECTED"})
    assert response.status_code == 200 and response.json()["rejection_creates_report"] is False
    assert {a["status"] for a in response.json()["actions"]} == {"DONE"}
    assert len(rows(db, "report_versions")) == 1


def test_workstation_physical_page_citations_keep_ocr_metadata(tmp_path, monkeypatch):
    from agent_on_duty.extraction import extract
    from agent_on_duty.retrieval.path_b import _record_concept
    from layouts import english_multipage_invoice

    path = tmp_path / "Invoice.pdf"
    english_multipage_invoice(path)
    parse_table = extract.parse_table

    def add_second_page_charge(page, *args):
        items, charges, header = parse_table(page, *args)
        if page.number == 1:
            charges.append(("Synthetic handling", Decimal("5")))
        return items, charges, header

    monkeypatch.setattr(extract, "parse_table", add_second_page_charge)
    original = extract.extract_document(path)
    workstation = extract.extract_document(path, source_pages=True)
    assert all(line.source.page == 1 for line in original.record.lines)
    assert any(line.source.page > 1 for line in workstation.record.lines)
    assert any(charge.source.page > 1 for charge in workstation.record.surcharges)
    concept = _record_concept(workstation, [], source_pages=True)
    assert "Structured source pages" in concept and "ocr_pages:" in concept
    assert "Structured source pages" not in _record_concept(original, [])
    workstation.record = None
    assert "[page 1]" in _record_concept(workstation, [], source_pages=True)


def test_required_ocr_success_without_structured_reconciliation_is_uncertain(http):
    run, pkg, check = _evidence_inputs()
    pkg.get(DocType.INVOICE).pages.append(PageText(page=2, text="OCR text", ocr_status=OCRStatus.SUCCEEDED))
    run.ocr_metrics = ocr_report(pkg.documents)
    verdict = assess_evidence(run, pkg, check, check_completeness(pkg))
    assert verdict.status == "UNCERTAIN"
    assert any(reason.code == "OCR_STRUCTURED_VALUES_UNVERIFIED" for reason in verdict.reasons)
    assert EvidenceReason(code="OCR_RECONCILIATION_PARTIAL", document="invoice.pdf", page=2) in verdict.reasons
    client, db = http
    vid = save(db, flagged=True, evidence=verdict)
    url = f"/api/verifications/{vid}"
    response = client.post(url + "/decision", json=MANAGER | {"decision": "APPROVED", "payment": PAYMENT})
    assert response.status_code == 409 and store.EVIDENCE_BLOCKED in response.text
    response = client.post(url + "/decision", json=MANAGER | {
        "decision": "REJECTED", "override_reason": "Uncorroborated OCR",
    })
    assert response.status_code == 200 and not response.json()["rejection_creates_report"]
    detail = client.get(f"/api/workflows/{vid}").json()
    assert detail["evidence_verdict"] == verdict.model_dump()
    assert detail["status"] == "INTERNAL_REVIEW" and detail["report"] is None


def test_workstation_assisted_falls_back_when_receipt_missing(http, packages, library, tmp_path):
    import shutil
    from agent_on_duty import pipeline
    from agent_on_duty.extraction.extract import extract_package
    from test_agent import ScriptedModel

    _, db = http
    source = packages[0]
    extracted = extract_package(source)
    receipt = extracted.get(DocType.GOODS_RECEIPT).filename
    package = tmp_path / source.name
    package.mkdir()
    for path in source.glob("*.pdf"):
        if path.name != receipt:
            shutil.copyfile(path, package / path.name)
    store.initialize_database(db, store.WORKSTATION)
    writer = store.RecommendationWriter(db, db.parent / "audit", kind=store.WORKSTATION)
    index_root = tmp_path / "index"
    run, vid = pipeline.verify(package, "B", index_root, writer, assisted=True, lib=library,
                               client=ScriptedModel([[("finish", {})]] * 10))
    assert run.mode == "research"
    assert any("incomplete record" in note for note in run.notes)
    row = next(row for row in rows(db, "verifications") if row["id"] == vid)
    verdict = store.read_verdict(row["evidence_verdict"])
    assert verdict.status == "UNCERTAIN" and any(r.code == "REQUIRED_RECORD_MISSING" for r in verdict.reasons)
    assert (pipeline.workstation_index(index_root) / "B" / package.name / "build.json").is_file()
    assert not (index_root / "B").exists()


@pytest.mark.parametrize(("names", "status", "code"), [
    ([], "UNCERTAIN", "REQUIRED_CONTRACT_UNVERIFIED"),
    (["linked.pdf"], "RELIABLE", None),
    (["linked.pdf", "other-linked.pdf"], "UNCERTAIN", "REQUIRED_CONTRACT_AMBIGUOUS"),
    (["linked.pdf", "linked.pdf"], "UNCERTAIN", "REQUIRED_CONTRACT_AMBIGUOUS"),
])
def test_required_contract_applicability(names, status, code, http):
    client, db = http
    run, pkg, check = _evidence_inputs()
    run.submitted["invoice"]["surcharges"] = [{"label": "Fee", "amount": "5"}]
    for i, name in enumerate(names):
        doc = ExtractedDocument(filename=name, doc_type=DocType.MSA, pages=[PageText(page=1, text="Fee")])
        run.ocr_metrics["documents"].extend(ocr_report([doc], source_id=str(i), source_type="contract")["documents"])
    if names:
        # Citation proves which agreement was read, not which governs the invoice.
        run.cited_clauses = [{"document": names[0], "page": 1}]
        run.retrieved_evidence = [{"document": names[0], "page": 1}]
    verdict = assess_evidence(run, pkg, check, check_completeness(pkg))
    assert verdict.status == status
    if status == "RELIABLE":
        assert assess_evidence(run, pkg, check, check_completeness(pkg),
                               linked_contract_ids=["0", "missing-linked"]).status == "UNCERTAIN"
    if code:
        assert code in {r.code for r in verdict.reasons}
    vid = save(db, flagged=True, evidence=verdict)
    approval = client.post(f"/api/verifications/{vid}/decision", json=MANAGER | {
        "decision": "APPROVED", "override_reason": "Reviewed", "payment": PAYMENT,
    })
    assert approval.status_code == (200 if status == "RELIABLE" else 409)

    vid = save(db, flagged=True, evidence=verdict)
    response = client.post(f"/api/verifications/{vid}/decision", json=MANAGER | {
        "decision": "REJECTED", "override_reason": "Reviewed",
    })
    assert response.status_code == 200
    assert len(rows(db, "report_versions")) == (1 if status == "RELIABLE" else 0)


def test_nonrequired_linked_agreements_do_not_block_reliable_evidence():
    run, pkg, check = _evidence_inputs()
    for name in ("linked.pdf", "other-linked.pdf"):
        doc = ExtractedDocument(filename=name, doc_type=DocType.MSA, pages=[PageText(page=1, text="Terms")])
        run.ocr_metrics["documents"].extend(ocr_report([doc])["documents"])
    assert assess_evidence(run, pkg, check, check_completeness(pkg)).status == "RELIABLE"


@pytest.mark.parametrize("status", ["UNCERTAIN", "UNRELIABLE"])
def test_verification_list_exposes_unflagged_pending_evidence_status(http, status):
    client, db = http
    vid = save(db, evidence=EvidenceVerdict(status=status, reasons=[]))
    listed, = client.get("/api/verifications").json()
    assert listed["id"] == vid and listed["review_state"] == "PENDING_REVIEW"
    assert listed["run_status"] == "finished" and listed["recommendation"] == "NO_DISCREPANCY"
    assert listed["flags"] == [] and listed["evidence_status"] == status


@pytest.mark.parametrize(("suffix", "result"), [
    ("SKU-2 2 12.00 24.00\nFreight 3.00\nNet 27.00\nVAT 3.00\nGross 30.00", "RECONCILED"),
    ("SKU-2 2 12.00\nFreight 3.00\nNet 27.00", "PARTIAL"),
    ("SKU-2 2 13.00 24.00\nFreight 3.00\nNet 27.00", "CONFLICTING"),
    ("SKU-2 2 12.00 24.00\nSKU-2 2 12.00 24.00\nFreight 3.00\nNet 27.00", "PARTIAL"),
    ("SKU-2 2 12.00 24.00\nFreight 3.00", "PARTIAL"),
    ("SKU-2 2 12.00 24.00\nFreight 3.00\nNet 28.00", "CONFLICTING"),
    ("SKU-2 2 12.00 24.00\nFreight 3.00\nNet 27.00\nVAT 3.00\nGross 31.00", "CONFLICTING"),
    ("SKU-2 2 12.00 24.00\nSKU-UNMATCHED 1 4.00 4.00\nFreight 3.00\nNet 27.00", "PARTIAL"),
])
def test_ocr_reconciliation_keeps_physical_page_and_uncertain_verdict(suffix, result):
    run, pkg, check = _evidence_inputs()
    invoice = pkg.get(DocType.INVOICE)
    ref = SourceRef(document=invoice.filename, page=2)
    invoice.record.lines[0] = LineItem(item_no="SKU-2", description="", quantity=2, unit_price=12,
                                      line_total=24, source=ref)
    invoice.record.surcharges = [Surcharge(label="Freight", amount=3, source=ref)]
    page = PageText(page=2, text=suffix, ocr_status=OCRStatus.SUCCEEDED)
    invoice.pages.append(page)
    assert reconcile_ocr_page(invoice, page) == result
    run.ocr_metrics = ocr_report(pkg.documents)
    verdict = assess_evidence(run, pkg, check, check_completeness(pkg))
    assert verdict.status == "UNCERTAIN"
    assert EvidenceReason(code=f"OCR_RECONCILIATION_{result}", document=invoice.filename, page=2) in verdict.reasons
    assert EvidenceReason(code="OCR_STRUCTURED_VALUES_UNVERIFIED", document=invoice.filename, page=2) in verdict.reasons


@pytest.mark.parametrize("kind", [DocType.PURCHASE_ORDER, DocType.GOODS_RECEIPT])
def test_ocr_reconciliation_checks_required_record_types(kind):
    _, pkg, _ = _evidence_inputs()
    document = pkg.get(kind)
    line = document.record.lines[0]
    line.item_no = "SKU-30"
    text = "SKU-30 2"
    if kind == DocType.PURCHASE_ORDER:
        line.unit_price, line.line_total = Decimal(4), Decimal(8)
        text += " 4.00 8.00\nNet 8.00"
    page = PageText(page=1, text=text, ocr_status=OCRStatus.SUCCEEDED)
    assert reconcile_ocr_page(document, page) == "RECONCILED"
    assert reconcile_ocr_page(document, PageText(page=1, text="", ocr_status=OCRStatus.FAILED)) == "UNREADABLE"
