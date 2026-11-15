from dataclasses import dataclass

import numpy as np

from inventory_sim.engine import SimulationResult
from inventory_sim.models import SHOP_KEY, DailyResultRow, Product


@dataclass(frozen=True)
class Measures:
    """Financial and operational totals of one product or of the whole shop."""

    revenue_cents: int
    cogs_cents: int
    gross_profit_cents: int
    holding_cost_cents: int
    ordering_cost_cents: int
    operating_result_cents: int
    demand: int
    units_sold: int
    lost_sales: int
    fulfilment_rate: float | None
    final_stock: int
    final_inventory_value_cents: int
    outstanding_order_units: int


@dataclass(frozen=True)
class _DailyMoney:
    revenue: np.ndarray
    cogs: np.ndarray
    holding: np.ndarray
    ordering: np.ndarray


def _daily_money(result: SimulationResult, products: list[Product],
                 holding_per_unit_per_day_cents: int, fixed_per_order_cents: int,
                 daily_selling_price_cents: np.ndarray | None) -> _DailyMoney:
    if len(products) != result.demand.shape[1]:
        raise ValueError("products must match the columns of the result")
    cost = np.array([product.purchase_cost_cents for product in products], dtype=np.int64)
    if daily_selling_price_cents is None:
        price = np.array([product.selling_price_cents for product in products], dtype=np.int64)
    else:
        price = np.asarray(daily_selling_price_cents, dtype=np.int64)
        if price.shape != result.demand.shape:
            raise ValueError("daily_selling_price_cents must be shaped (days, products)")
    return _DailyMoney(
        revenue=result.units_sold * price,
        cogs=result.units_sold * cost,
        holding=result.closing_stock * holding_per_unit_per_day_cents,
        ordering=(result.order_quantity > 0) * np.int64(fixed_per_order_cents),
    )


def daily_rows(result: SimulationResult, products: list[Product],
               holding_per_unit_per_day_cents: int, fixed_per_order_cents: int,
               daily_selling_price_cents: np.ndarray | None = None) -> list[DailyResultRow]:
    """One row per day and product, ordered by day and then by product column."""
    money = _daily_money(result, products, holding_per_unit_per_day_cents,
                         fixed_per_order_cents, daily_selling_price_cents)
    columns = (result.opening_stock, result.arrivals, result.demand, result.units_sold,
               result.lost_sales, result.closing_stock, result.order_quantity,
               money.revenue, money.cogs, money.holding, money.ordering)
    days, count = result.demand.shape
    return [DailyResultRow(day + 1, products[column].product_id,
                           *(int(array[day, column]) for array in columns))
            for day in range(days) for column in range(count)]


def _fulfilment_rate(units_sold: int, demand: int) -> float | None:
    return units_sold / demand if demand > 0 else None


def _product_measures(result: SimulationResult, money: _DailyMoney, product: Product,
                      column: int) -> Measures:
    demand = int(result.demand[:, column].sum())
    units_sold = int(result.units_sold[:, column].sum())
    revenue = int(money.revenue[:, column].sum())
    cogs = int(money.cogs[:, column].sum())
    holding = int(money.holding[:, column].sum())
    ordering = int(money.ordering[:, column].sum())
    final_stock = int(result.closing_stock[-1, column])
    return Measures(
        revenue_cents=revenue,
        cogs_cents=cogs,
        gross_profit_cents=revenue - cogs,
        holding_cost_cents=holding,
        ordering_cost_cents=ordering,
        operating_result_cents=revenue - cogs - holding - ordering,
        demand=demand,
        units_sold=units_sold,
        lost_sales=int(result.lost_sales[:, column].sum()),
        fulfilment_rate=_fulfilment_rate(units_sold, demand),
        final_stock=final_stock,
        final_inventory_value_cents=final_stock * product.purchase_cost_cents,
        outstanding_order_units=int(result.order_quantity[-1, column]),
    )


def _shop_measures(measures: list[Measures]) -> Measures:
    def total(field: str) -> int:
        return sum(getattr(item, field) for item in measures)

    demand = total("demand")
    units_sold = total("units_sold")
    return Measures(
        revenue_cents=total("revenue_cents"),
        cogs_cents=total("cogs_cents"),
        gross_profit_cents=total("gross_profit_cents"),
        holding_cost_cents=total("holding_cost_cents"),
        ordering_cost_cents=total("ordering_cost_cents"),
        operating_result_cents=total("operating_result_cents"),
        demand=demand,
        units_sold=units_sold,
        lost_sales=total("lost_sales"),
        fulfilment_rate=_fulfilment_rate(units_sold, demand),
        final_stock=total("final_stock"),
        final_inventory_value_cents=total("final_inventory_value_cents"),
        outstanding_order_units=total("outstanding_order_units"),
    )


def compute_measures(result: SimulationResult, products: list[Product],
                     holding_per_unit_per_day_cents: int, fixed_per_order_cents: int,
                     daily_selling_price_cents: np.ndarray | None = None) -> dict[str, Measures]:
    """Measures keyed by product_id, plus SHOP_KEY for the whole shop.

    products are in the column order of the result arrays. Prices come from each product's
    selling_price_cents, unless daily_selling_price_cents shaped (days, products) is given for
    runs where prices change by day, as in the promotion extension.
    Orders placed on the final day are charged in ordering_cost_cents and counted in
    outstanding_order_units, not in final_stock.
    """
    money = _daily_money(result, products, holding_per_unit_per_day_cents,
                         fixed_per_order_cents, daily_selling_price_cents)
    measures = {product.product_id: _product_measures(result, money, product, column)
                for column, product in enumerate(products)}
    measures[SHOP_KEY] = _shop_measures(list(measures.values()))
    return measures
