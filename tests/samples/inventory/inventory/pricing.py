"""Pricing helpers using cross-module project imports."""

from __future__ import annotations

import math

import inventory.store as store_mod


def discounted_total(warehouse: store_mod.Warehouse, prices: dict[str, int], discount_pct: int = 0) -> int:
    gross = sum(warehouse.available(sku) * prices.get(sku, 0) for sku in warehouse.non_empty_skus())
    return math.floor(gross * (100 - discount_pct) / 100)


def rank_skus(warehouse: store_mod.Warehouse) -> list[str]:
    skus = warehouse.non_empty_skus()
    return sorted(skus, key=lambda sku: (-warehouse.available(sku), sku), reverse=False)
