from __future__ import annotations

import json

import pytest
from ledger.calc import invoice_json, make_tax_calculator, parse_csv_items
from ledger.models import Invoice, LineItem, Tag


@pytest.fixture
def sample_invoice() -> Invoice:
    inv = Invoice(customer="Acme")
    inv.add_item(LineItem(sku="A1", quantity=2, unit_cents=500))
    inv.add_item(LineItem(sku="B2", quantity=1, unit_cents=1500))
    return inv


def test_subtotal_and_json(sample_invoice: Invoice, tmp_path) -> None:
    text = invoice_json(sample_invoice, tax_rate_bps=800)
    out = tmp_path / "invoice.json"
    out.write_text(text, encoding="utf-8")
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["subtotal"] == 2500
    assert data["tax"] == 200
    assert data["total"] == 2700
    assert data["skus"] == ["A1", "B2"]


@pytest.mark.parametrize("rate_bps,amount,expected", [(500, 1000, 50), (0, 1000, 0), (1000, 250, 25)])
def test_tax_closure(rate_bps: int, amount: int, expected: int) -> None:
    calc = make_tax_calculator(rate_bps)
    assert calc(amount) == expected


def test_csv_parse_and_tag_getattr() -> None:
    items = parse_csv_items("X1, 3, 200\nY2, 1, 450\n")
    assert [it.line_total() for it in items] == [600, 450]
    tag = Tag("urgent", priority=5)
    assert tag.read_field("label") == "urgent"
    assert tag.read_field("priority") == 5
