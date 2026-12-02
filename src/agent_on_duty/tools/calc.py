"""Deterministic calculation tools. The model calls these; it never does arithmetic itself (Exposé §3.3, §5.3)."""
 
from decimal import ROUND_HALF_UP, Decimal
 
from agent_on_duty.schemas import (
    Finding,
    Flag,
    GoodsReceipt,
    Invoice,
    LineItem,
    PurchaseOrder,
    SourceRef,
)
 
CENT = Decimal("0.01")
 
 
def _item_key(item_no: str) -> str:
    """Matching key for an item number, so "10", "010" and " 10 " count as the same item.
 
    Spaces around the number are ignored and leading zeros of a purely numeric item number are dropped.
    Item numbers with letters (e.g. "A-10") are only trimmed. Findings still show the number as written.
    """
    key = item_no.strip()
    if key.isdigit():
        key = key.lstrip("0") or "0"
    return key
 
 
def _by_item(lines: list[LineItem]) -> dict[str, LineItem]:
    return {_item_key(line.item_no): line for line in lines}
 
 
def _group(lines: list[LineItem]) -> dict[str, list[LineItem]]:
    """Lines per item, in the order the items first appear. One item can be split over several lines."""
    groups: dict[str, list[LineItem]] = {}
    for line in lines:
        groups.setdefault(_item_key(line.item_no), []).append(line)
    return groups
 
 
def _sources(lines: list[LineItem]) -> list[SourceRef]:
    """The distinct source references of some lines, in order (one per document/page)."""
    out: list[SourceRef] = []
    for line in lines:
        if line.source not in out:
            out.append(line.source)
    return out
 
 
def quantity_variance(po: PurchaseOrder, receipt: GoodsReceipt, invoice: Invoice) -> list[Finding]:
    """Invoiced quantity differing from the received quantity, valued at the agreed PO price.
 
    - An item split over several invoice (or receipt) lines is added up first and compared once.
    - An ordered item that is invoiced but missing from the goods receipt counts as received 0.
    - Items not on the PO are left to `unmatched_lines`.
    """
    po_lines, received = _by_item(po.lines), _group(receipt.lines)
    findings = []
    for key, inv_lines in _group(invoice.lines).items():
        po_line = po_lines.get(key)
        if po_line is None:
            continue
        billed = sum((ln.quantity for ln in inv_lines), Decimal(0))
        got_lines = received.get(key, [])
        got = sum((ln.quantity for ln in got_lines), Decimal(0))
        if billed == got:
            continue
        # Written the way the documents show it: one number, or "(4 + 6)" for an item split over lines.
        billed_text = " + ".join(str(ln.quantity) for ln in inv_lines)
        if len(inv_lines) > 1:
            billed_text = f"({billed_text})"
        got_text = str(got) if got_lines else "0 [not on goods receipt]"
        if po_line.unit_price is None:
            # The quantity difference is still real, but without a PO price it cannot be valued.
            amount = None
            formula = f"({billed_text} - {got_text}) × ? (PO unit price missing, impact not calculated)"
        else:
            amount = (billed - got) * po_line.unit_price
            formula = f"({billed_text} - {got_text}) × {po_line.unit_price}"
        findings.append(Finding(
            flag=Flag.QUANTITY_MISMATCH,
            item_no=inv_lines[0].item_no,
            expected=got,
            actual=billed,
            amount=amount,
            formula=formula,
            evidence=_sources(inv_lines) + (_sources(got_lines) or [receipt.source]),
        ))
    return findings
 
 
def price_variance(po: PurchaseOrder, invoice: Invoice) -> list[Finding]:
    """Invoiced unit price differing from the PO price, over the invoiced quantity.
 
    Lines where the invoice or the PO has no unit price are skipped: there is nothing to compare.
    """
    po_lines = _by_item(po.lines)
    findings = []
    for inv in invoice.lines:
        po_line = po_lines.get(_item_key(inv.item_no))
        if po_line is None or inv.unit_price is None or po_line.unit_price is None:
            continue
        if inv.unit_price == po_line.unit_price:
            continue
        diff = inv.unit_price - po_line.unit_price
        findings.append(Finding(
            flag=Flag.PRICE_MISMATCH,
            item_no=inv.item_no,
            expected=po_line.unit_price,
            actual=inv.unit_price,
            amount=diff * inv.quantity,
            formula=f"({inv.unit_price} - {po_line.unit_price}) × {inv.quantity}",
            evidence=[inv.source, po_line.source],
        ))
    return findings
 
 
def line_total_variance(invoice: Invoice) -> list[Finding]:
    """Invoice line total not equal to quantity × unit price. Lines missing a total or a unit price are skipped.
 
    A total equal to quantity × unit price rounded to the cent is correct (3 × 1.235 = 3.705, printed 3.71).
    """
    findings = []
    for inv in invoice.lines:
        if inv.line_total is None or inv.unit_price is None:
            continue
        expected = inv.quantity * inv.unit_price
        if inv.line_total in (expected, expected.quantize(CENT, rounding=ROUND_HALF_UP)):
            continue
        findings.append(Finding(
            flag=Flag.LINE_TOTAL_MISMATCH,
            item_no=inv.item_no,
            expected=expected,
            actual=inv.line_total,
            amount=inv.line_total - expected,
            formula=f"{inv.line_total} - ({inv.quantity} × {inv.unit_price})",
            evidence=[inv.source],
        ))
    return findings
 
 
def unmatched_lines(po: PurchaseOrder, invoice: Invoice) -> list[LineItem]:
    """Invoice lines whose item_no is not on the PO — an extra charge or a wrongly read item number.
    Item numbers are matched the same way as in the checks above ("10" = "010")."""
    po_items = _by_item(po.lines)
    return [inv for inv in invoice.lines if _item_key(inv.item_no) not in po_items]
 
 
def total_impact(findings: list[Finding]) -> Decimal:
    return sum((f.amount or Decimal(0) for f in findings), Decimal(0))
 
