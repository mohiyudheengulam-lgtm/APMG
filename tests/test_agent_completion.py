"""Completion must reject unresolved required documents; no real model or PDFs needed."""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from agent_on_duty.agent.react import (
    CheckSurchargeArgs, PathATools, PathBTools, ReportMissingArgs, RunStatus, SubmitDocumentArgs, Verifier,
)
from agent_on_duty.audit import store
from agent_on_duty.evidence import assess_evidence
from agent_on_duty.extraction.check import ExtractionCheck, check_completeness
from agent_on_duty.extraction.extract import DocType, ExtractedDocument, ExtractedPackage, PageText, ocr_report
from agent_on_duty.retrieval.path_a import Chunk, chunk_segment
from agent_on_duty.retrieval.path_b import PathBBundle, _frontmatter, _record_concept
from agent_on_duty.schemas import Flag, GoodsReceipt, Invoice, LineItem, PurchaseOrder, SourceRef, Surcharge
from test_workflow_api import MANAGER, PAYMENT, http


class FakeRetrieval:
    """Expose a fixed invoice through the same retrieval interface the verifier uses."""

    name = "B"
    tools = [{"function": {"name": "read"}}]
    hint = "Open it with read."

    def resolve_document(self, name: str) -> str:
        return name

    def call(self, name, args):
        assert name == "read"
        assert args == {"paths": ["invoice.md"]}
        return (
            "[source: invoice.pdf page 1]\nItem 10: quantity 5, unit price 12.00, line total 60.00",
            {("invoice.pdf", 1)},
        )


def test_finish_rejects_invoice_only_verification():
    verifier = Verifier("PKG-INCOMPLETE", FakeRetrieval())

    # Retrieve first so this test respects the existing evidence guard.
    retrieved = verifier.dispatch("read", {"paths": ["invoice.md"]})
    assert not retrieved.startswith("Error")
    verifier.submit_document(SubmitDocumentArgs(
        doc_type="invoice",
        document="invoice.pdf",
        lines=[{"item_no": "10", "quantity": "5", "unit_price": "12.00", "line_total": "60.00"}],
    ))

    # Invoice arithmetic is correct, but the PO and goods receipt are unresolved.
    result = verifier.run_checks()
    assert verifier.checks_ran
    assert verifier.findings == []
    assert "purchase_order" in result and "goods_receipt" in result
    assert set(verifier.docs) == {"invoice"}
    assert verifier.missing == set()

    # Safe completion must reject this state and explain both outstanding documents.
    with pytest.raises(ValueError) as error:
        verifier.finish()

    assert "purchase_order" in str(error.value)
    assert "goods_receipt" in str(error.value)
    assert verifier.run.recommendation is None
    assert verifier.done is False


DOCS = [{"file": "invoice.pdf"}, {"file": "PO-1.pdf"}, {"file": "MSA-X-01.pdf"}]


def test_submit_rejects_package_document_not_retrieved():
    verifier = Verifier("PKG-UNSEEN", FakeRetrieval(), documents=DOCS)
    verifier.dispatch("read", {"paths": ["invoice.md"]})

    # PO-1.pdf belongs to the package but was never retrieved (only quoted on the invoice).
    with pytest.raises(ValueError) as error:
        verifier.submit_document(SubmitDocumentArgs(
            doc_type="purchase_order", document="PO-1.pdf",
            lines=[{"item_no": "10", "quantity": "5", "unit_price": "12.00"}]))
    assert "not been retrieved" in str(error.value)
    assert "Open it with read." in str(error.value)


def _with_invoice(verifier, surcharges=()):
    verifier.dispatch("read", {"paths": ["invoice.md"]})
    verifier.submit_document(SubmitDocumentArgs(
        doc_type="invoice", document="invoice.pdf", surcharges=list(surcharges),
        lines=[{"item_no": "10", "quantity": "5", "unit_price": "12.00", "line_total": "60.00"}]))
    return verifier


def test_clause_document_without_extension_maps_to_package_file():
    verifier = _with_invoice(Verifier("PKG-MSA", FakeRetrieval(), documents=DOCS),
                             [{"label": "Energy surcharge", "amount": "85.00"}])
    verifier.seen.add(("MSA-X-01.pdf", 9))

    verifier.check_surcharge(CheckSurchargeArgs(label="Energy surcharge", amount="85,00",
                                                clause_document="MSA-X-01", clause_page=9))
    assert verifier.run.cited_clauses[0]["document"] == "MSA-X-01.pdf"
    assert verifier.surcharge_findings[0].amount == 85


def test_submit_rejects_values_not_printed_in_document():
    verifier = Verifier("PKG-NUM", FakeRetrieval(), documents=DOCS)
    verifier.dispatch("read", {"paths": ["invoice.md"]})
    verifier.texts["invoice.pdf"] = "Pos. 1 PV-KS-4030 Tape 2.400 roll 1,38 3.312,00"

    with pytest.raises(ValueError) as error:  # unit price copied from elsewhere
        verifier.submit_document(SubmitDocumentArgs(
            doc_type="invoice", document="invoice.pdf",
            lines=[{"item_no": "PV-KS-4030", "quantity": "2400", "unit_price": "1.45", "line_total": "3312.00"}]))
    assert "unit_price 1.45" in str(error.value)
    assert "shows: Pos. 1 PV-KS-4030 Tape 2.400 roll 1,38 3.312,00" in str(error.value)

    # German and English formats of the printed values are both accepted
    verifier.submit_document(SubmitDocumentArgs(
        doc_type="invoice", document="invoice.pdf",
        lines=[{"item_no": "PV-KS-4030", "quantity": "2400", "unit_price": "1,38", "line_total": "3312.00"}]))


def test_submit_rejects_document_retrieved_in_same_response():
    verifier = Verifier("PKG-TURN", FakeRetrieval(), documents=DOCS)
    verifier._turn_seen = set()  # a model response begins with nothing retrieved
    verifier.dispatch("read", {"paths": ["invoice.md"]})
    with pytest.raises(ValueError) as error:
        verifier.submit_document(SubmitDocumentArgs(
            doc_type="invoice", document="invoice.pdf",
            lines=[{"item_no": "10", "quantity": "5", "unit_price": "12.00", "line_total": "60.00"}]))
    assert "same response" in str(error.value)


def test_check_surcharge_rejects_surcharge_not_on_invoice():
    verifier = _with_invoice(Verifier("PKG-NOSC", FakeRetrieval(), documents=DOCS))
    verifier.seen.add(("MSA-X-01.pdf", 9))
    with pytest.raises(ValueError) as error:
        verifier.check_surcharge(CheckSurchargeArgs(label="10.58", amount="10.58",
                                                    clause_document="MSA-X-01.pdf", clause_page=9))
    assert "no surcharges" in str(error.value)
    assert verifier.surcharge_findings == []


def test_finish_requires_invoice_surcharge_checked():
    verifier = _with_invoice(Verifier("PKG-SC", FakeRetrieval()), [{"label": "Freight", "amount": "63.92"}])
    verifier.report_missing(ReportMissingArgs(doc_type="purchase_order"))
    verifier.report_missing(ReportMissingArgs(doc_type="goods_receipt"))
    verifier.run_checks()
    with pytest.raises(ValueError) as error:
        verifier.finish()
    assert "Freight" in str(error.value)


def test_run_checks_rejects_partial_goods_receipt():
    verifier = _with_invoice(Verifier("PKG-PART", FakeRetrieval()))
    verifier.docs["invoice"].lines.append(verifier.docs["invoice"].lines[0].model_copy(update={"item_no": "20"}))
    verifier.texts["gr.pdf"] = "Goods receipt  10  5 received   20  3 received"
    verifier.seen.add(("gr.pdf", 1))
    verifier.submit_document(SubmitDocumentArgs(doc_type="goods_receipt", document="gr.pdf",
                                                lines=[{"item_no": "10", "quantity": "5"}]))
    with pytest.raises(ValueError) as error:
        verifier.run_checks()
    assert "goods_receipt: 20" in str(error.value)
    assert not verifier.checks_ran


@pytest.fixture
def research_package():
    docs = []
    definitions = [
        (DocType.INVOICE, Invoice, {"invoice_number": "I", "po_number": "P", "vendor": "V"}, 12),
        (DocType.PURCHASE_ORDER, PurchaseOrder, {"po_number": "P", "vendor": "V"}, 11),
        (DocType.GOODS_RECEIPT, GoodsReceipt, {"receipt_number": "R", "po_number": "P"}, None),
    ]
    for kind, record_type, headers, price in definitions:
        filename = f"{kind}.pdf"
        first, second = [SourceRef(document=filename, page=page) for page in (1, 2)]
        lines = [
            LineItem(item_no=item, description="", quantity=quantity, unit_price=price,
                     line_total=quantity * price if price is not None else None, source=source)
            for item, quantity, source in [("A-10", 2, first), ("B-20", 3 if price is None else 2, second)]
        ]
        if kind == DocType.INVOICE:
            headers["surcharges"] = [Surcharge(label="Freight", amount=8, source=second)]
        pages = [PageText(page=line.source.page, text=f"{line.item_no} {line.quantity} "
                          f"{line.unit_price} {line.line_total}" if line.unit_price is not None
                          else f"{line.item_no} {line.quantity}") for line in lines]
        if kind == DocType.INVOICE:
            pages[1].text += "\nFreight 8"
        docs.append(ExtractedDocument(filename=filename, doc_type=kind, pages=pages,
                                      record=record_type(source=first, lines=lines, **headers)))
    docs.append(ExtractedDocument(filename="terms.pdf", doc_type=DocType.MSA,
                                  pages=[PageText(page=4, text="Freight requires written approval.")]))
    return ExtractedPackage(package_id="B1", documents=docs)


def _research_verifier(path, package, tmp_path, *, omit_invoice_page=False, assisted=False):
    chunks = []
    concepts = []
    for doc in package.documents:
        if doc.record is None:
            filename = "terms.md"
            body = _frontmatter({"type": "msa_section", "source_document": doc.filename, "pages": [4]})
            body += "[page 4]\nFreight requires written approval."
        else:
            filename = f"{doc.doc_type}.md"
            body = _record_concept(doc, [], source_pages=True)
        (tmp_path / filename).write_text(body, encoding="utf-8")
        concepts.append(filename)
        for page in doc.pages:
            if omit_invoice_page and doc.doc_type == DocType.INVOICE and page.page == 2:
                continue
            for text in chunk_segment(page.text):
                chunks.append(Chunk(chunk_id=len(chunks), document=doc.filename, page=page.page, text=text))
    retrieval = (PathATools(SimpleNamespace(search=lambda *args, **kwargs: chunks))
                 if path == "A" else PathBTools(PathBBundle(tmp_path)))
    verifier = Verifier(package.package_id, retrieval, source_package=package,
                        assisted=package if assisted else None)
    if path == "A":
        verifier.dispatch("search", {"query": "line items and contract terms"})
    else:
        verifier.dispatch("read", {"paths": concepts})
    return verifier


def _submit_args(doc):
    return SubmitDocumentArgs(doc_type=doc.doc_type, document=doc.filename,
                              lines=[line.model_dump() for line in doc.record.lines],
                              surcharges=[charge.model_dump() for charge in getattr(doc.record, "surcharges", ())])


@pytest.mark.parametrize("path", ["A", "B"])
def test_workstation_research_citations_and_saved_gate(path, research_package, tmp_path, http):
    client, db = http
    verifier = _research_verifier(path, research_package, tmp_path)
    for doc in research_package.documents[:3]:
        verifier.submit_document(_submit_args(doc))
        assert [row["page"] for row in verifier.run.submitted[doc.doc_type]["lines"]] == [1, 2]

    clause = CheckSurchargeArgs(label="Freight", amount=8, clause_document="terms.pdf", clause_page=3)
    with pytest.raises(ValueError, match="page 3 has not been retrieved"):
        verifier.check_surcharge(clause)
    verifier.check_surcharge(clause.model_copy(update={"clause_page": 4}))
    verifier.run_checks()
    verifier.finish()
    expected = {
        Flag.PRICE_MISMATCH: [("invoice.pdf", 2), ("purchase_order.pdf", 2)],
        Flag.QUANTITY_MISMATCH: [("invoice.pdf", 2), ("goods_receipt.pdf", 2)],
        Flag.SURCHARGE: [("invoice.pdf", 2), ("terms.pdf", 4)],
    }
    for flag, refs in expected.items():
        assert any([(ref.document, ref.page) for ref in finding.evidence] == refs
                   for finding in verifier.run.recommendation.findings if finding.flag == flag)

    run = verifier.run
    run.status = RunStatus.FINISHED
    run.ocr_metrics = ocr_report(research_package.documents)
    run.retrieved_evidence = [{"document": name, "page": page} for name, page in verifier.retrieved_sources]
    check = ExtractionCheck(status="verified", checks=[])
    completeness = check_completeness(research_package)
    assert assess_evidence(run, research_package, check, completeness).status == "RELIABLE"

    # A saved submission with genuine values but an unsupported page still fails the workflow gates.
    run.submitted["goods_receipt"]["lines"][1]["page"] = 1
    verdict = assess_evidence(run, research_package, check, completeness)
    assert verdict.status == "UNCERTAIN"
    assert any(reason.code == "REQUIRED_SUBMISSION_UNVERIFIED" for reason in verdict.reasons)
    store.initialize_database(db, store.WORKSTATION)
    vid = store.RecommendationWriter(db, db.parent / "audit", kind=store.WORKSTATION).save(run, evidence=verdict)
    url = f"/api/verifications/{vid}"
    response = client.post(url + "/decision", json=MANAGER | {"decision": "APPROVED", "payment": PAYMENT})
    assert response.status_code == 409 and store.EVIDENCE_BLOCKED in response.text
    response = client.post(url + "/decision", json=MANAGER | {"decision": "REJECTED",
                                                            "override_reason": "Unsupported receipt evidence"})
    assert response.status_code == 200 and not response.json()["rejection_creates_report"]
    detail = client.get(f"/api/workflows/{vid}").json()
    assert detail["evidence_verdict"] == verdict.model_dump()
    assert detail["status"] == "INTERNAL_REVIEW" and detail["report"] is None


@pytest.mark.parametrize("path", ["A", "B"])
@pytest.mark.parametrize("invalid", ["other_item", "mixed_pages", "duplicate_across_pages"])
def test_workstation_research_rejects_unassociated_rows(path, invalid, research_package, tmp_path):
    invoice = research_package.get(DocType.INVOICE)
    if invalid == "duplicate_across_pages":
        invoice.record.lines[1].item_no = invoice.record.lines[0].item_no
    else:
        # Distinguish the printed values on page 2 to test invented cross-row combinations.
        invoice.record.lines[1].quantity = Decimal(3)
        invoice.record.lines[1].line_total = Decimal(36)
        invoice.pages[1].text = "B-20 3 12 36\nFreight 8"
    verifier = _research_verifier(path, research_package, tmp_path)
    args = _submit_args(invoice)
    args.lines = args.lines[:1]
    if invalid == "other_item":
        args.lines[0].item_no = "C-30"
    elif invalid == "mixed_pages":
        args.lines[0].line_total = Decimal(36)
    with pytest.raises(ValueError, match="Ambiguous" if invalid == "duplicate_across_pages" else "No matching"):
        verifier.submit_document(args)
    assert "invoice" not in verifier.docs


def test_workstation_path_a_does_not_accept_unseen_or_partial_page(research_package, tmp_path):
    invoice = research_package.get(DocType.INVOICE)
    verifier = _research_verifier("A", research_package, tmp_path, omit_invoice_page=True)
    with pytest.raises(ValueError, match="row evidence"):
        verifier.submit_document(_submit_args(invoice))
    verifier.retrieval.index.search = lambda *args, **kwargs: [
        Chunk(chunk_id=0, document=invoice.filename, page=2, text="B-20 2")
    ]
    verifier.dispatch("search", {"query": "partial invoice"})
    with pytest.raises(ValueError, match="row evidence"):
        verifier.submit_document(_submit_args(invoice))

    # Having seen a partial chunk in a previous turn cannot make new snippets
    # from the current response eligible for submission.
    verifier._turn_evidence = (
        verifier.retrieved_sources.copy(), verifier.structured_pages.copy(), verifier.retrieved_chunks.copy()
    )
    verifier.retrieval.index.search = lambda *args, **kwargs: [
        Chunk(chunk_id=0, document=invoice.filename, page=2, text=text)
        for text in chunk_segment(invoice.pages[1].text)
    ]
    verifier.dispatch("search", {"query": "complete invoice page"})
    with pytest.raises(ValueError, match="row evidence"):
        verifier.submit_document(_submit_args(invoice))
    verifier._turn_evidence = None
    verifier.submit_document(_submit_args(invoice))


def test_workstation_assisted_surcharge_keeps_extracted_source(research_package, tmp_path):
    verifier = _research_verifier("B", research_package, tmp_path, assisted=True)
    assert verifier.run.mode == "assisted"
    verifier.check_surcharge(CheckSurchargeArgs(label="Freight", amount=8, clause_document="terms.pdf", clause_page=4))
    finding, = verifier.surcharge_findings
    assert [(ref.document, ref.page) for ref in finding.evidence] == [("invoice.pdf", 2), ("terms.pdf", 4)]


def test_workstation_path_a_accepts_complete_row_without_other_chunks(research_package, tmp_path):
    invoice = research_package.get(DocType.INVOICE)
    invoice.pages[1].text += "\n" + " ".join(["unrelated"] * 1100)
    verifier = _research_verifier("A", research_package, tmp_path, omit_invoice_page=True)
    first, *_ = chunk_segment(invoice.pages[1].text)
    verifier.retrieval.index.search = lambda *args, **kwargs: [
        Chunk(chunk_id=0, document=invoice.filename, page=2, text=first)
    ]
    verifier.dispatch("search", {"query": "second invoice row and surcharge"})
    verifier.submit_document(_submit_args(invoice))
    assert verifier.run.submitted["invoice"]["lines"][1]["page"] == 2


def test_workstation_path_b_requires_the_rendered_row_not_page_metadata(research_package, tmp_path):
    verifier = _research_verifier("B", research_package, tmp_path)
    invoice = research_package.get(DocType.INVOICE)
    path = tmp_path / "invoice.md"
    content = path.read_text(encoding="utf-8")
    path.write_text("\n".join(line for line in content.splitlines()
                              if not line.startswith("- Item B-20")), encoding="utf-8")
    fresh = Verifier(research_package.package_id, PathBTools(PathBBundle(tmp_path)),
                     source_package=research_package)
    fresh.dispatch("read", {"paths": ["invoice.md"]})
    assert (invoice.filename, 2) in fresh.structured_pages
    with pytest.raises(ValueError, match="row evidence"):
        fresh.submit_document(_submit_args(invoice))
    verifier.submit_document(_submit_args(invoice))
