import numpy as np

from inventory_sim.engine import simulate
from inventory_sim.metrics import compute_measures, daily_rows
from inventory_sim.models import SHOP_KEY, DailyResultRow, Product
from inventory_sim.policies import FixedQuantityPolicy

DEMAND = np.array([[4], [3], [0], [10]])
PRODUCT = Product("P1", "Pen", "Stationery", purchase_cost_cents=120,
                  selling_price_cents=250, initial_stock=5)


def run(demand=DEMAND):
    return simulate(np.array([5]), demand, [FixedQuantityPolicy(threshold=3, quantity=4)])


def test_hand_checked_measures():
    m = compute_measures(run(), [PRODUCT], 2, 100)["P1"]
    assert (m.demand, m.units_sold, m.lost_sales) == (17, 13, 4)
    assert (m.revenue_cents, m.cogs_cents, m.gross_profit_cents) == (3250, 1560, 1690)
    assert (m.holding_cost_cents, m.ordering_cost_cents) == (18, 300)
    assert m.operating_result_cents == 1372
    assert m.fulfilment_rate == 13 / 17
    assert (m.final_stock, m.final_inventory_value_cents, m.outstanding_order_units) == (0, 0, 4)


def test_daily_rows_match_the_run():
    rows = daily_rows(run(), [PRODUCT], 2, 100)
    assert rows[0] == DailyResultRow(1, "P1", 5, 0, 4, 4, 0, 1, 4, 1000, 480, 2, 100)
    assert rows[2] == DailyResultRow(3, "P1", 2, 4, 0, 0, 0, 6, 0, 0, 0, 12, 0)
    assert [row.day for row in rows] == [1, 2, 3, 4]


def two_product_run():
    products = [PRODUCT, Product("P2", "Pad", "Paper", 50, 90, 2)]
    demand = np.array([[4, 1], [3, 0], [0, 5], [10, 2]])
    result = simulate(np.array([5, 2]), demand, [FixedQuantityPolicy(3, 4)] * 2)
    return result, products


def test_shop_totals_are_sums_and_rate_uses_totals():
    result, products = two_product_run()
    measures = compute_measures(result, products, 2, 100)
    shop, first, second = measures[SHOP_KEY], measures["P1"], measures["P2"]
    for field in ("revenue_cents", "cogs_cents", "gross_profit_cents", "holding_cost_cents",
                  "ordering_cost_cents", "operating_result_cents", "demand", "units_sold",
                  "lost_sales", "final_stock", "final_inventory_value_cents",
                  "outstanding_order_units"):
        assert getattr(shop, field) == getattr(first, field) + getattr(second, field)
    assert shop.fulfilment_rate == shop.units_sold / shop.demand
    assert shop.fulfilment_rate != (first.fulfilment_rate + second.fulfilment_rate) / 2


def test_zero_demand_gives_no_fulfilment_rate():
    measures = compute_measures(run(np.zeros((4, 1), dtype=int)), [PRODUCT], 2, 100)
    assert measures["P1"].fulfilment_rate is None
    assert measures[SHOP_KEY].fulfilment_rate is None


def test_daily_prices_override_the_product_price():
    prices = np.array([[250], [200], [250], [250]])
    m = compute_measures(run(), [PRODUCT], 2, 100, prices)["P1"]
    assert m.revenue_cents == 4 * 250 + 3 * 200 + 6 * 250 == 3100


def test_measures_equal_the_sum_of_daily_rows():
    result, products = two_product_run()
    rows = daily_rows(result, products, 2, 100)
    m = compute_measures(result, products, 2, 100)[SHOP_KEY]
    assert m.revenue_cents == sum(row.revenue_cents for row in rows)
    assert m.cogs_cents == sum(row.cogs_cents for row in rows)
    assert m.holding_cost_cents == sum(row.holding_cost_cents for row in rows)
    assert m.ordering_cost_cents == sum(row.ordering_cost_cents for row in rows)


def test_fields_are_plain_python_integers():
    m = compute_measures(run(), [PRODUCT], 2, 100)["P1"]
    assert type(m.revenue_cents) is int
    assert type(m.demand) is int
    assert type(daily_rows(run(), [PRODUCT], 2, 100)[0].revenue_cents) is int
