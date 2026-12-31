"""Data structures for invoices."""

from __future__ import annotations

from dataclasses import dataclass, field


class Tag:
    __slots__ = ("label", "priority")

    def __init__(self, label: str, priority: int = 1) -> None:
        self.label = label
        self.priority = priority

    def read_field(self, field_name: str) -> object:
        if field_name == "label":
            return getattr(self, "label")  # noqa: B009
        return getattr(self, "priority")  # noqa: B009


@dataclass
class LineItem:
    sku: str
    quantity: int
    unit_cents: int

    def line_total(self) -> int:
        return self.quantity * self.unit_cents


@dataclass
class Invoice:
    customer: str
    items: list[LineItem] = field(default_factory=list)

    def add_item(self, item: LineItem) -> None:
        self.items.append(item)

    def subtotal_cents(self) -> int:
        return sum(entry.line_total() for entry in self.items)
