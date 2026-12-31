from __future__ import annotations

import os

import inventory
from inventory.pricing import discounted_total, rank_skus
from inventory.store import Warehouse


def test_warehouse_operations() -> None:
    wh = Warehouse(location="NJ-1")
    wh.add_stock("BOLT", 10)
    wh.add_stock("NUT", 25)
    assert wh.reserve("BOLT", 4) is True
    assert wh.reserve("BOLT", 99) is False
    assert wh.available("BOLT") == 6
    assert rank_skus(wh) == ["NUT", "BOLT"]


def test_pricing_and_exports(monkeypatch) -> None:
    monkeypatch.setenv("INV_MODE", "test")
    assert os.environ["INV_MODE"] == "test"
    wh = Warehouse("NJ-2")
    wh.add_stock("A", 3)
    wh.add_stock("B", 2)
    total = discounted_total(wh, {"A": 100, "B": 50}, discount_pct=10)
    assert total == 360
    assert set(inventory.__all__) == {"Warehouse", "discounted_total", "rank_skus"}
