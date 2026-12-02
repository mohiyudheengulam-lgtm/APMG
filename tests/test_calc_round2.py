"""Round-2 calculator fixes (Dec 2026):
#5 an ordered item billed but missing from the goods receipt is flagged (received 0),
#6 an item split over several invoice lines is added up before comparing,
#7 a line total rounded to the cent is not a mistake,
plus item numbers like "010" in unmatched_lines."""

from decimal import Decimal as D

from agent_on_duty.schemas import (
    Flag,
    GoodsReceipt,
    Invoice,
    LineItem,
    PurchaseOrder,
    SourceRef,
)
from agent_on_duty.tools.calc import (
    line_total_variance,
    quantity_variance,
    total_impact,
    unmatched_lines,
)

PO_REF = SourceRef(document="PO-3001.pdf", page=1)
GR_REF = SourceRef(document="GR-3001.pdf", page=1)
INV_REF = SourceRef(document="INV-3001.pdf", page=1)
INV_P2 = SourceRef(document="INV-3001.pdf", page=2)


def line(item_no, quantity, unit_price=None, line_total=None, source=INV_REF):
    return LineItem(item_no=item_no, description="", quantity=D(quantity),
                    unit_price=None if unit_price is None else D(unit_price),
                    line_total=None if line_total is None else D(line_total), source=source)


PO = PurchaseOrder(po_number="PO-3001", vendor="ACME", source=PO_REF,
                   lines=[line("10", 10, "5.00", source=PO_REF), line("20", 5, "2.00", source=PO_REF)])


def receipt(*lines):
    return GoodsReceipt(receipt_number="GR-3001", po_number="PO-3001", source=GR_REF, lines=list(lines))


def invoice(*lines):
    return Invoice(invoice_number="INV-3001", po_number="PO-3001", vendor="ACME", source=INV_REF, lines=list(lines))


# ---------- #5 billed but never received

def test_item_missing_from_receipt_counts_as_received_zero():
    gr = receipt(line("10", 10, source=GR_REF))  # item 20 never arrived
    inv = invoice(line("10", 10, "5.00", "50.00"), line("20", 5, "2.00", "10.00"))
    [f] = quantity_variance(PO, gr, inv)
    assert f.flag == Flag.QUANTITY_MISMATCH and f.item_no == "20"
    assert f.expected == D(0) and f.actual == D(5) and f.amount == D("10.00")
    assert "not on goods receipt" in f.formula
    assert f.evidence == [INV_REF, GR_REF]  # points at the receipt that is missing the item


def test_item_not_on_po_is_left_to_unmatched_lines():
    gr = receipt(line("10", 10, source=GR_REF))
    inv = invoice(line("10", 10, "5.00", "50.00"), line("99", 1, "85.00", "85.00"))
    assert quantity_variance(PO, gr, inv) == []
    assert [ln.item_no for ln in unmatched_lines(PO, inv)] == ["99"]


def test_unmatched_lines_matches_padded_item_numbers():
    assert unmatched_lines(PO, invoice(line("010", 10, "5.00", "50.00"))) == []


# ---------- #6 one item split over several lines

def test_split_invoice_lines_are_added_up():
    gr = receipt(line("10", 10, source=GR_REF))
    inv = invoice(line("10", 4, "5.00", "20.00"), line("10", 6, "5.00", "30.00", source=INV_P2))
    assert quantity_variance(PO, gr, inv) == []  # 4 + 6 = 10 received: no false alarm


def test_split_invoice_lines_overbilled_flag_once():
    gr = receipt(line("10", 8, source=GR_REF))
    inv = invoice(line("10", 4, "5.00", "20.00"), line("010", 6, "5.00", "30.00", source=INV_P2))
    [f] = quantity_variance(PO, gr, inv)
    assert f.expected == D(8) and f.actual == D(10) and f.amount == D("10.00")
    assert f.formula == "((4 + 6) - 8) × 5.00"
    assert f.evidence == [INV_REF, INV_P2, GR_REF]


def test_split_receipt_lines_are_added_up():
    gr = receipt(line("10", 7, source=GR_REF), line("10", 3, source=GR_REF))
    assert quantity_variance(PO, gr, invoice(line("10", 10, "5.00", "50.00"))) == []


# ---------- #7 rounding to the cent

def test_line_total_rounded_to_cent_is_correct():
    assert line_total_variance(invoice(line("10", 3, "1.235", "3.71"))) == []


def test_line_total_one_cent_off_is_still_flagged():
    [f] = line_total_variance(invoice(line("10", 3, "1.235", "3.72")))
    assert f.flag == Flag.LINE_TOTAL_MISMATCH and f.amount == D("0.015")


def test_line_total_rounded_down_wrongly_is_flagged():
    [f] = line_total_variance(invoice(line("10", 3, "1.235", "3.70")))  # 3.705 rounds to 3.71, not 3.70
    assert f.amount == D("-0.005")


# ---------- unchanged behaviour (open question for the team, not changed here)

def test_under_billing_still_negative():
    gr = receipt(line("10", 10, source=GR_REF))
    [f] = quantity_variance(PO, gr, invoice(line("10", 8, "5.00", "40.00")))
    assert f.amount == D("-10.00") and total_impact([f]) == D("-10.00")
