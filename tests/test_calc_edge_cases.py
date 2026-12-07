"""Fix #4: calc.py must not crash on a missing unit price, and must treat item "10" and "010" as the same item."""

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
    _item_key,
    line_total_variance,
    price_variance,
    quantity_variance,
    total_impact,
)

PO_REF = SourceRef(document="PO-2001.pdf", page=1)
GR_REF = SourceRef(document="GR-2001.pdf", page=1)
INV_REF = SourceRef(document="INV-2001.pdf", page=1)


def _po(item_no="10", unit_price=D("12.00")):
    return PurchaseOrder(po_number="PO-2001", vendor="ACME", source=PO_REF, lines=[
        LineItem(item_no=item_no, description="Widget", quantity=D(500), unit_price=unit_price, source=PO_REF)])


def _gr(item_no="10", quantity=D(480)):
    return GoodsReceipt(receipt_number="GR-2001", po_number="PO-2001", source=GR_REF, lines=[
        LineItem(item_no=item_no, description="Widget", quantity=quantity, source=GR_REF)])


def _inv(item_no="10", unit_price=D("12.40"), line_total=D("6200.00")):
    return Invoice(invoice_number="INV-2001", po_number="PO-2001", vendor="ACME", source=INV_REF, lines=[
        LineItem(item_no=item_no, description="Widget", quantity=D(500), unit_price=unit_price,
                 line_total=line_total, source=INV_REF)])


# ---------- item numbers: "10" vs "010"

def test_item_key_rules():
    assert _item_key("10") == _item_key("010") == _item_key(" 10 ") == _item_key("0010") == "10"
    assert _item_key("0") == _item_key("000") == "0"
    assert _item_key("A-010") == "A-010"  # letters: only spaces are trimmed
    assert _item_key("10") != _item_key("100")


def test_price_variance_matches_padded_item_numbers():
    [f] = price_variance(_po(item_no="010"), _inv(item_no="10"))
    assert f.flag == Flag.PRICE_MISMATCH and f.amount == D("200.00")
    assert f.item_no == "10"  # shown as written on the invoice


def test_quantity_variance_matches_padded_item_numbers():
    [f] = quantity_variance(_po(item_no="10"), _gr(item_no="010"), _inv(item_no="0010"))
    assert f.flag == Flag.QUANTITY_MISMATCH and f.amount == D("240.00")


def test_different_items_still_do_not_match():
    assert price_variance(_po(item_no="100"), _inv(item_no="10")) == []


# ---------- missing unit price

def test_line_total_skips_missing_invoice_price():
    assert line_total_variance(_inv(unit_price=None)) == []


def test_price_variance_skips_missing_invoice_price():
    assert price_variance(_po(), _inv(unit_price=None)) == []


def test_price_variance_skips_missing_po_price():
    assert price_variance(_po(unit_price=None), _inv()) == []


def test_quantity_variance_flags_without_amount_when_po_price_missing():
    [f] = quantity_variance(_po(unit_price=None), _gr(), _inv())
    assert f.flag == Flag.QUANTITY_MISMATCH
    assert f.expected == D(480) and f.actual == D(500)
    assert f.amount is None
    assert "PO unit price missing" in f.formula
    assert total_impact([f]) == D(0)  # no money counted when it can't be calculated
