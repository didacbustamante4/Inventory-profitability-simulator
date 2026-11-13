from __future__ import annotations

import csv

import numpy as np
import pytest

from inventory_sim.demand import estimate_daily_means, generate_demand
from inventory_sim.validation import validate_inputs


def historical_units(repo) -> tuple[list[str], np.ndarray]:
    result = validate_inputs(repo / "data" / "products.csv", repo / "data" / "historical_sales.csv")
    product_ids = sorted(result.products)
    dates = sorted({sale.sale_date for sale in result.sales})
    units = np.zeros((len(dates), len(product_ids)), dtype=np.int64)
    for sale in result.sales:
        units[dates.index(sale.sale_date), product_ids.index(sale.product_id)] = sale.units_sold
    return product_ids, units


def test_means_match_the_supplied_historical_checks(repo):
    product_ids, units = historical_units(repo)
    with (repo / "checks" / "expected_historical_by_product.csv").open(newline="") as stream:
        expected = {row["product_id"]: float(row["mean_daily_units"])
                    for row in csv.DictReader(stream)}
    means = estimate_daily_means(units)
    assert means.shape == (8,)
    assert means == pytest.approx([expected[pid] for pid in product_ids], abs=1e-8)


def test_means_of_a_small_hand_checked_example():
    units = np.array([[2, 0, 10], [4, 0, 11]])
    assert estimate_daily_means(units).tolist() == [3.0, 0.0, 10.5]


@pytest.mark.parametrize("units", [np.zeros((0, 3)), np.array([1, 2, 3])])
def test_means_reject_empty_or_one_dimensional_history(units):
    with pytest.raises(ValueError):
        estimate_daily_means(units)


def test_demand_is_a_days_by_products_array_of_non_negative_integers():
    demand = generate_demand(np.array([8.0, 15.0, 0.7]), 60, np.random.default_rng(2026))
    assert demand.shape == (60, 3)
    assert np.issubdtype(demand.dtype, np.integer)
    assert (demand >= 0).all()


def test_same_seed_reproduces_the_same_demand():
    means = np.array([8.0, 15.0, 0.7])
    first = generate_demand(means, 60, np.random.default_rng(2026))
    second = generate_demand(means, 60, np.random.default_rng(2026))
    other = generate_demand(means, 60, np.random.default_rng(2027))
    assert np.array_equal(first, second)
    assert not np.array_equal(first, other)


def test_columns_follow_the_order_of_the_means():
    demand = generate_demand(np.array([0.0, 50.0, 2.0]), 2000, np.random.default_rng(1))
    assert (demand[:, 0] == 0).all()
    assert demand.mean(axis=0) == pytest.approx([0.0, 50.0, 2.0], abs=0.5)


def test_zero_means_give_zero_demand():
    demand = generate_demand(np.zeros(4), 10, np.random.default_rng(0))
    assert not demand.any()


@pytest.mark.parametrize("means, days", [([1.0, 2.0], 0), ([1.0, 2.0], -3), ([1.0, -2.0], 5)])
def test_invalid_days_or_means_are_rejected(means, days):
    with pytest.raises(ValueError):
        generate_demand(np.array(means), days, np.random.default_rng(0))
