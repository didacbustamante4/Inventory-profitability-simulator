from __future__ import annotations

from dataclasses import dataclass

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


def compute_measures(result: SimulationResult, purchase_cost_cents, selling_price_cents,
                     holding_per_unit_per_day_cents: float,
                     fixed_per_order_cents: int) -> dict[str, Measures]:
    """Measures keyed by product_id, plus "SHOP" for the whole shop."""
    raise NotImplementedError("compute_measures")
