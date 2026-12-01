from collections import namedtuple

import numpy as np

from inventory_sim.engine import SimulationResult
from inventory_sim.models import SHOP_KEY, DailyResultRow, Product

# Financial and operational totals of one product or of the whole shop.
# fulfilment_rate is None when there was no demand.
Measures = namedtuple("Measures", [
    "revenue_cents", "cogs_cents", "gross_profit_cents", "holding_cost_cents",
    "ordering_cost_cents", "operating_result_cents", "demand", "units_sold", "lost_sales",
    "fulfilment_rate", "final_stock", "final_inventory_value_cents",
    "outstanding_order_units"])

# Money arrays in cents, each shaped (days, products).
_DailyMoney = namedtuple("_DailyMoney", ["revenue", "cogs", "holding", "ordering"])


def _daily_money(result: SimulationResult, products: list[Product],
                 holding_per_unit_per_day_cents: int, fixed_per_order_cents: int,
                 daily_selling_price_cents: np.ndarray | None) -> _DailyMoney:
    cost = np.array([product.purchase_cost_cents for product in products], dtype=np.int64)
    if daily_selling_price_cents is None:
        price = np.array([product.selling_price_cents for product in products], dtype=np.int64)
    else:
        price = daily_selling_price_cents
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
    days, count = result.demand.shape
    rows = []
    for day in range(days):
        for column in range(count):
            rows.append(DailyResultRow(
                day=day + 1,
                product_id=products[column].product_id,
                opening_stock=int(result.opening_stock[day, column]),
                arrivals=int(result.arrivals[day, column]),
                demand=int(result.demand[day, column]),
                units_sold=int(result.units_sold[day, column]),
                lost_sales=int(result.lost_sales[day, column]),
                closing_stock=int(result.closing_stock[day, column]),
                order_quantity=int(result.order_quantity[day, column]),
                revenue_cents=int(money.revenue[day, column]),
                cogs_cents=int(money.cogs[day, column]),
                holding_cost_cents=int(money.holding[day, column]),
                ordering_cost_cents=int(money.ordering[day, column]),
            ))
    return rows


def _fulfilment_rate(units_sold: int, demand: int) -> float | None:
    if demand > 0:
        return units_sold / demand
    return None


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
    demand = sum(item.demand for item in measures)
    units_sold = sum(item.units_sold for item in measures)
    return Measures(
        revenue_cents=sum(item.revenue_cents for item in measures),
        cogs_cents=sum(item.cogs_cents for item in measures),
        gross_profit_cents=sum(item.gross_profit_cents for item in measures),
        holding_cost_cents=sum(item.holding_cost_cents for item in measures),
        ordering_cost_cents=sum(item.ordering_cost_cents for item in measures),
        operating_result_cents=sum(item.operating_result_cents for item in measures),
        demand=demand,
        units_sold=units_sold,
        lost_sales=sum(item.lost_sales for item in measures),
        fulfilment_rate=_fulfilment_rate(units_sold, demand),
        final_stock=sum(item.final_stock for item in measures),
        final_inventory_value_cents=sum(item.final_inventory_value_cents for item in measures),
        outstanding_order_units=sum(item.outstanding_order_units for item in measures),
    )


def compute_measures(result: SimulationResult, products: list[Product],
                     holding_per_unit_per_day_cents: int, fixed_per_order_cents: int,
                     daily_selling_price_cents: np.ndarray | None = None) -> dict[str, Measures]:
    """Measures keyed by product_id, plus SHOP_KEY for the whole shop."""
    money = _daily_money(result, products, holding_per_unit_per_day_cents,
                         fixed_per_order_cents, daily_selling_price_cents)
    measures = {product.product_id: _product_measures(result, money, product, column)
                for column, product in enumerate(products)}
    measures[SHOP_KEY] = _shop_measures(list(measures.values()))
    return measures
