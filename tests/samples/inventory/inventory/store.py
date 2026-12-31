"""In-memory warehouse stock tracking."""

from __future__ import annotations


class Warehouse:
    def __init__(self, location: str) -> None:
        self.location = location
        self._stock: dict[str, int] = {}

    def add_stock(self, sku: str, qty: int) -> None:
        if qty < 0:
            raise ValueError("quantity must be non-negative")
        current = self._stock.get(sku, 0)
        self._stock[sku] = current + qty

    def available(self, sku: str) -> int:
        return self._stock.get(sku, 0)

    def reserve(self, sku: str, qty: int) -> bool:
        if (have := self._stock.get(sku, 0)) < qty:
            return False
        self._stock[sku] = have - qty
        return True

    def non_empty_skus(self) -> list[str]:
        return [sku for sku, count in self._stock.items() if count > 0]
