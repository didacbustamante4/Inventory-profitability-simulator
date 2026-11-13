from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from inventory_sim.engine import SimulationResult


@dataclass(frozen=True)
class Measures:
    revenue_cents: int
    cogs_cents: int
    gross_profit_cents: int
    holding_cost_cents: float
    ordering_cost_cents: int
    operating_result_cents: float
    units_sold: int
    units_lost: int
    fulfilment_rate: float | None
    final_stock: int
    final_inventory_value_cents: int
    outstanding_order_units: int


def compute_measures(result: SimulationResult, product_ids: Sequence[str],
                     purchase_cost_cents: np.ndarray, selling_price_cents: np.ndarray,
                     holding_per_unit_per_day_cents: float,
                     fixed_per_order_cents: int) -> dict[str, Measures]:
    """Measures keyed by product_id, plus "SHOP" for the whole shop.

    selling_price_cents is shaped (products,) or (days, products) when prices change by day.
    Orders placed on the final day are charged in ordering_cost_cents and counted in
    outstanding_order_units, not in final_stock.
    """
    raise NotImplementedError("compute_measures")
