from __future__ import annotations

import numpy as np
import pytest

from inventory_sim.extensions.promotion import promotion_demand, promotion_prices

MASK = np.array([True, True, False])
MEANS = np.array([8.0, 15.0, 9.0])


def baseline(days=60, seed=2026):
    return np.random.default_rng(seed).poisson(MEANS, size=(days, 3))


def test_prices_are_discounted_only_on_promoted_days_and_products():
    prices = promotion_prices(np.array([250, 80, 60]), 60, MASK, 15, 30, 0.10)
    assert prices.shape == (60, 3)
    assert np.issubdtype(prices.dtype, np.integer)
    assert prices[13].tolist() == [250, 80, 60]
    assert prices[14].tolist() == [225, 72, 60]
    assert prices[29].tolist() == [225, 72, 60]
    assert prices[30].tolist() == [250, 80, 60]
    assert (prices[14:30] == [225, 72, 60]).all()
    assert (prices[:14] == [250, 80, 60]).all() and (prices[30:] == [250, 80, 60]).all()


@pytest.mark.parametrize("price, discount, expected", [
    (125, 0.10, 113), (5, 0.5, 3), (99, 0.15, 84), (250, 0.0, 250), (1, 0.6, 0),
])
def test_discounted_prices_round_half_up_to_whole_cents(price, discount, expected):
    prices = promotion_prices(np.array([price]), 3, np.array([True]), 2, 2, discount)
    assert prices[:, 0].tolist() == [price, expected, price]


def test_promotion_can_cover_a_single_day_or_the_whole_run():
    one_day = promotion_prices(np.array([200]), 5, np.array([True]), 5, 5, 0.25)
    assert one_day[:, 0].tolist() == [200, 200, 200, 200, 150]
    every_day = promotion_prices(np.array([200]), 5, np.array([True]), 1, 5, 0.25)
    assert every_day[:, 0].tolist() == [150] * 5


def test_demand_outside_the_promotion_is_identical_to_the_baseline():
    base = baseline()
    demand = promotion_demand(base, MEANS, MASK, 15, 30, 1.5, np.random.default_rng(7))
    assert np.array_equal(demand[:14], base[:14])
    assert np.array_equal(demand[30:], base[30:])
    assert np.array_equal(demand[:, 2], base[:, 2])
    assert (demand[14:30, :2] >= base[14:30, :2]).all()
    assert demand[14:30, :2].sum() > base[14:30, :2].sum()


def test_baseline_array_is_not_modified():
    base = baseline()
    copy = base.copy()
    promotion_demand(base, MEANS, MASK, 15, 30, 1.5, np.random.default_rng(7))
    assert np.array_equal(base, copy)


def test_multiplier_of_one_leaves_demand_unchanged():
    base = baseline()
    demand = promotion_demand(base, MEANS, MASK, 15, 30, 1.0, np.random.default_rng(7))
    assert np.array_equal(demand, base)


@pytest.mark.parametrize("multiplier", [1.5, 3.0, 0.5])
def test_promoted_demand_averages_the_multiplied_mean(multiplier):
    base = baseline(days=20000, seed=1)
    demand = promotion_demand(base, MEANS, MASK, 1, 20000, multiplier, np.random.default_rng(2))
    expected = [8.0 * multiplier, 15.0 * multiplier, 9.0]
    assert demand.mean(axis=0) == pytest.approx(expected, rel=0.02)
    assert np.issubdtype(demand.dtype, np.integer)
    assert (demand >= 0).all()


def test_multiplier_below_one_never_exceeds_the_baseline():
    base = baseline()
    demand = promotion_demand(base, MEANS, MASK, 15, 30, 0.5, np.random.default_rng(7))
    assert (demand <= base).all()
    assert np.array_equal(demand[:14], base[:14])


def test_same_seeds_reproduce_the_same_promotion_demand():
    first = promotion_demand(baseline(), MEANS, MASK, 15, 30, 1.5, np.random.default_rng(7))
    second = promotion_demand(baseline(), MEANS, MASK, 15, 30, 1.5, np.random.default_rng(7))
    other = promotion_demand(baseline(), MEANS, MASK, 15, 30, 1.5, np.random.default_rng(8))
    assert np.array_equal(first, second)
    assert not np.array_equal(first, other)


def test_zero_baseline_with_zero_means_stays_zero():
    base = np.zeros((10, 3), dtype=np.int64)
    demand = promotion_demand(base, np.zeros(3), MASK, 1, 10, 2.0, np.random.default_rng(0))
    assert not demand.any()


@pytest.mark.parametrize("start_day, end_day", [(0, 5), (6, 5), (1, 61), (61, 61)])
def test_promotion_days_outside_the_run_are_rejected(start_day, end_day):
    with pytest.raises(ValueError, match="must lie within 1 to 60"):
        promotion_prices(np.array([250, 80, 60]), 60, MASK, start_day, end_day, 0.10)
    with pytest.raises(ValueError, match="must lie within 1 to 60"):
        promotion_demand(baseline(), MEANS, MASK, start_day, end_day, 1.5,
                         np.random.default_rng(0))


@pytest.mark.parametrize("discount", [-0.1, 1.0, 1.5])
def test_invalid_discount_is_rejected(discount):
    with pytest.raises(ValueError, match="discount_fraction"):
        promotion_prices(np.array([250]), 5, np.array([True]), 1, 5, discount)


@pytest.mark.parametrize("multiplier", [0, -1.5])
def test_non_positive_multiplier_is_rejected(multiplier):
    with pytest.raises(ValueError, match="multiplier"):
        promotion_demand(baseline(), MEANS, MASK, 15, 30, multiplier, np.random.default_rng(0))
