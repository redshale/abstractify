"""Invoice totals, closures, and JSON formatting."""

from __future__ import annotations

import json
from collections.abc import Callable

from ledger.models import Invoice, LineItem


def make_tax_calculator(rate_bps: int) -> Callable[[int], int]:
    """Return a closure that computes tax in cents from basis points."""

    def apply_tax(amount_cents: int) -> int:
        return (amount_cents * rate_bps) // 10000

    return apply_tax


def parse_csv_items(raw_lines: str) -> list[LineItem]:
    parsed: list[LineItem] = []
    for raw_line in raw_lines.strip().splitlines():
        parts = [part.strip() for part in raw_line.split(",")]
        if len(parts) != 3:
            continue
        parsed.append(LineItem(sku=parts[0], quantity=int(parts[1]), unit_cents=int(parts[2])))
    return parsed


def invoice_json(invoice: Invoice, tax_rate_bps: int = 0) -> str:
    tax_fn = make_tax_calculator(tax_rate_bps)
    sub = invoice.subtotal_cents()
    tax = tax_fn(sub)
    payload = {
        "customer": invoice.customer,
        "subtotal": sub,
        "tax": tax,
        "total": sub + tax,
        "skus": [item.sku for item in invoice.items],
    }
    return json.dumps(payload, indent=2, sort_keys=True)
