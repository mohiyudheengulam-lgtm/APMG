"""Workstation evidence assessment from the saved verification inputs."""

from collections import Counter
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ValidationError

from agent_on_duty.extraction.check import reconcile_ocr_page
from agent_on_duty.extraction.extract import DocType, OCRStatus
from agent_on_duty.schemas import Flag


class EvidenceReason(BaseModel):
    code: str
    document: str | None = None
    page: int | None = None


class EvidenceVerdict(BaseModel):
    status: Literal["RELIABLE", "UNCERTAIN", "UNRELIABLE"]
    reasons: list[EvidenceReason]


def unknown_evidence():
    return EvidenceVerdict(status="UNCERTAIN", reasons=[EvidenceReason(code="EVIDENCE_VERDICT_MISSING")])


def read_verdict(payload):
    if payload is not None:
        try:
            return EvidenceVerdict.model_validate_json(payload)
        except ValidationError:
            pass
    return unknown_evidence()


def _matches_submission(submitted, record, retrieved):
    def line_key(item, quantity, price, total, page):
        return item, Decimal(str(quantity)), None if price is None else Decimal(str(price)), (
            None if total is None else Decimal(str(total))
        ), page

    try:
        submitted_lines = Counter(line_key(line["item_no"], line["quantity"], line.get("unit_price"),
                                           line.get("line_total"), line["page"])
                                  for line in submitted.get("lines", ()))
        original_lines = Counter(line_key(line.item_no, line.quantity, line.unit_price, line.line_total,
                                          line.source.page) for line in record.lines)
        submitted_charges = Counter((charge["label"], Decimal(str(charge["amount"])), charge["page"])
                                    for charge in submitted.get("surcharges", ()))
        original_charges = Counter((charge.label, charge.amount, charge.source.page)
                                   for charge in getattr(record, "surcharges", ()))
    except (TypeError, KeyError, InvalidOperation):
        return False
    return (submitted_lines == original_lines and submitted_charges == original_charges
            and all((submitted["document"], key[-1]) in retrieved
                    for key in (*submitted_lines, *submitted_charges)))


def assess_evidence(run, package, check, completeness, *, linked_contract_ids=()):
    """Assess the deterministic matching inputs and the evidence supporting findings."""
    reasons = []
    uncertain = False
    unreliable = False

    def add(code, document=None, page=None):
        reasons.append(EvidenceReason(code=code, document=document, page=page))

    if not run.recommendation:
        uncertain = True
        add("RECOMMENDATION_MISSING")
    for item in completeness:
        if not item.ok:
            uncertain = True
            add("REQUIRED_RECORD_MISSING", None if item.document == "-" else item.document)
    for item in check.problems:
        # A readable receipt really can contain different items than the PO.
        if item.name != "same items as the purchase order":
            uncertain = True
            add("EXTRACTION_CHECK_FAILED", None if item.document == "-" else item.document)

    retrieved = {(item["document"], item["page"]) for item in run.retrieved_evidence}
    for item in completeness:
        submitted = run.submitted.get(item.name, {})
        if item.ok and (submitted.get("document") != item.document or (
            run.mode == "research" and not _matches_submission(submitted, package.get(DocType(item.name)).record, retrieved)
        )):
            uncertain = True
            add("REQUIRED_SUBMISSION_UNVERIFIED", item.document)

    sources = (run.ocr_metrics or {}).get("documents")
    if not sources:
        uncertain = True
        add("OCR_METADATA_MISSING")
        sources = []
    used = {c["document"] for c in run.cited_clauses}
    used.update(r["document"] for r in run.retrieved_evidence)
    findings = run.recommendation.findings if run.recommendation else []
    used.update(ref.document for finding in findings for ref in finding.evidence)
    invoice = package.get(DocType.INVOICE)
    has_surcharges = bool(getattr(getattr(invoice, "record", None), "surcharges", ()))
    has_surcharges |= bool(run.submitted.get("invoice", {}).get("surcharges"))
    readable = set()
    msas = [source["document"] for source in sources if source["doc_type"] == DocType.MSA]
    if has_surcharges:
        represented = {source.get("source_id") for source in sources if source.get("source_type") == "contract"}
        if len(msas) > 1:
            uncertain = True
            for document in sorted(set(msas)):
                add("REQUIRED_CONTRACT_AMBIGUOUS", document)
        if (set(linked_contract_ids) - represented or not msas or not run.cited_clauses
                or any(c["document"] not in msas for c in run.cited_clauses)):
            uncertain = True
            add("REQUIRED_CONTRACT_UNVERIFIED")
    documents = {doc.filename: doc for doc in package.documents}
    for source in sources:
        name, kind = source["document"], source["doc_type"]
        for page in source["pages"]:
            number, status = page["page"], page["ocr_status"]
            if status in (OCRStatus.FAILED, OCRStatus.SKIPPED):
                # The MSA is consulted for surcharge matching. Invoice/PO prices
                # and receipt quantities are compared directly by the calculator.
                if (kind == DocType.MSA and not has_surcharges and name not in used
                        and all(item.ok for item in completeness)):
                    add("NONCRITICAL_OCR_LOSS", name, number)
                elif kind in (DocType.INVOICE, DocType.PURCHASE_ORDER, DocType.GOODS_RECEIPT) or (
                    kind == DocType.MSA and has_surcharges
                ):
                    unreliable = True
                    add("REQUIRED_OCR_LOSS", name, number)
                    if kind in (DocType.INVOICE, DocType.PURCHASE_ORDER, DocType.GOODS_RECEIPT):
                        add("OCR_RECONCILIATION_UNREADABLE", name, number)
                else:
                    uncertain = True
                    add("OCR_RELEVANCE_UNCERTAIN", name, number)
            elif not page.get("blank") and status in (OCRStatus.NOT_REQUIRED, OCRStatus.SUCCEEDED):
                readable.add((name, number))
                if status == OCRStatus.SUCCEEDED and kind in (DocType.INVOICE, DocType.PURCHASE_ORDER, DocType.GOODS_RECEIPT):
                    # OCR text is available for retrieval, but the structured
                    # rows and control totals still use the native PDF word layer.
                    uncertain = True
                    add("OCR_STRUCTURED_VALUES_UNVERIFIED", name, number)
                    document = documents.get(name)
                    page_text = next((p for p in document.pages if p.page == number), None) if document else None
                    if page_text is not None:
                        add(f"OCR_RECONCILIATION_{reconcile_ocr_page(document, page_text)}", name, number)
            elif status not in (OCRStatus.NOT_REQUIRED, OCRStatus.SUCCEEDED):
                uncertain = True
                add("OCR_STATUS_UNKNOWN", name, number)
    for name in {item.document for item in completeness if item.ok}:
        if not any(document == name for document, _ in readable):
            uncertain = True
            add("REQUIRED_PAGE_EVIDENCE_MISSING", name)
    for finding in findings:
        for ref in finding.evidence:
            doc = documents.get(ref.document)
            unsupported = False
            if run.mode == "research":
                unsupported = (ref.document, ref.page) not in retrieved
                if doc is not None and doc.record is not None:
                    if finding.flag == Flag.SURCHARGE:
                        supported = any(charge.source == ref and charge.amount == finding.amount
                                        for charge in getattr(doc.record, "surcharges", ()))
                        unsupported |= not supported
                    elif len(doc.pages) > 1:
                        unsupported |= not any(line.item_no == finding.item_no and line.source == ref
                                               for line in doc.record.lines)
            if (ref.document, ref.page) not in readable or unsupported:
                uncertain = True
                add("FINDING_SUPPORT_UNVERIFIED", ref.document, ref.page)
    for clause in run.cited_clauses:
        key = (clause["document"], clause["page"])
        if key not in readable or not any(
            (item["document"], item["page"]) == key for item in run.retrieved_evidence
        ):
            uncertain = True
            add("CLAUSE_SUPPORT_UNVERIFIED", *key)
    return EvidenceVerdict(
        status="UNRELIABLE" if unreliable else "UNCERTAIN" if uncertain else "RELIABLE",
        reasons=reasons,
    )
