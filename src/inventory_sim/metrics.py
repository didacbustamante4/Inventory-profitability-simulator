from dataclasses import dataclass

import numpy as np

from inventory_sim.engine import SimulationResult
from inventory_sim.models import SHOP_KEY, Product


@dataclass(frozen=True)
class Measures:
    revenue_cents: int
    cogs_cents: int
    gross_profit_cents: int
    holding_cost_cents: float
    ordering_cost_cents: int
    operating_result_cents: float
    units_sold: int
    lost_sales: int
    fulfilment_rate: float | None
    final_stock: int
    final_inventory_value_cents: int
    outstanding_order_units: int


def compute_measures(result: SimulationResult, products: list[Product],
                     holding_per_unit_per_day_cents: float, fixed_per_order_cents: int,
                     daily_selling_price_cents: np.ndarray | None = None) -> dict[str, Measures]:
    """Measures keyed by product_id, plus SHOP_KEY for the whole shop.

    products are in the column order of the result arrays. Prices come from each product's
    selling_price_cents, unless daily_selling_price_cents shaped (days, products) is given for
    runs where prices change by day, as in the promotion extension.
    Orders placed on the final day are charged in ordering_cost_cents and counted in
    outstanding_order_units, not in final_stock.
    """
    raise NotImplementedError("compute_measures")
