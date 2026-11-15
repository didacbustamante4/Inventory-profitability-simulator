import numpy as np
import pytest

from inventory_sim.config import PromotionSettings
from inventory_sim.extensions.promotion import promotion_demand, promotion_prices

MASK = np.array([True, True, False])
MEANS = np.array([8.0, 15.0, 9.0])


def settings(start=15, end=30, discount=0.10, multiplier=1.5):
    return PromotionSettings(("P001", "P002"), start, end, discount, multiplier)


def baseline(days=60, seed=2026):
    return np.random.default_rng(seed).poisson(MEANS, size=(days, 3))


def test_prices_are_discounted_only_on_promoted_days_and_products():
    prices = promotion_prices(np.array([250, 80, 60]), 60, MASK, settings())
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
    prices = promotion_prices(np.array([price]), 3, np.array([True]),
                              settings(2, 2, discount))
    assert prices[:, 0].tolist() == [price, expected, price]


def test_promotion_can_cover_a_single_day_or_the_whole_run():
    one_day = promotion_prices(np.array([200]), 5, np.array([True]), settings(5, 5, 0.25))
    assert one_day[:, 0].tolist() == [200, 200, 200, 200, 150]
    every_day = promotion_prices(np.array([200]), 5, np.array([True]), settings(1, 5, 0.25))
    assert every_day[:, 0].tolist() == [150] * 5


def test_demand_outside_the_promotion_is_identical_to_the_baseline():
    base = baseline()
    demand = promotion_demand(base, MEANS, MASK, settings(), np.random.default_rng(7))
    assert np.array_equal(demand[:14], base[:14])
    assert np.array_equal(demand[30:], base[30:])
    assert np.array_equal(demand[:, 2], base[:, 2])
    assert (demand[14:30, :2] >= base[14:30, :2]).all()
    assert demand[14:30, :2].sum() > base[14:30, :2].sum()


def test_baseline_array_is_not_modified():
    base = baseline()
    copy = base.copy()
    promotion_demand(base, MEANS, MASK, settings(), np.random.default_rng(7))
    assert np.array_equal(base, copy)


def test_multiplier_of_one_leaves_demand_unchanged():
    base = baseline()
    demand = promotion_demand(base, MEANS, MASK, settings(multiplier=1.0), np.random.default_rng(7))
    assert np.array_equal(demand, base)


@pytest.mark.parametrize("multiplier", [1.5, 3.0, 0.5])
def test_promoted_demand_averages_the_multiplied_mean(multiplier):
    base = baseline(days=20000, seed=1)
    demand = promotion_demand(base, MEANS, MASK, settings(1, 20000, multiplier=multiplier),
                             np.random.default_rng(2))
    expected = [8.0 * multiplier, 15.0 * multiplier, 9.0]
    assert demand.mean(axis=0) == pytest.approx(expected, rel=0.02)
    assert np.issubdtype(demand.dtype, np.integer)
    assert (demand >= 0).all()


def test_multiplier_below_one_never_exceeds_the_baseline():
    base = baseline()
    demand = promotion_demand(base, MEANS, MASK, settings(multiplier=0.5), np.random.default_rng(7))
    assert (demand <= base).all()
    assert np.array_equal(demand[:14], base[:14])


def test_same_seeds_reproduce_the_same_promotion_demand():
    first = promotion_demand(baseline(), MEANS, MASK, settings(), np.random.default_rng(7))
    second = promotion_demand(baseline(), MEANS, MASK, settings(), np.random.default_rng(7))
    other = promotion_demand(baseline(), MEANS, MASK, settings(), np.random.default_rng(8))
    assert np.array_equal(first, second)
    assert not np.array_equal(first, other)


def test_zero_baseline_with_zero_means_stays_zero():
    base = np.zeros((10, 3), dtype=np.int64)
    demand = promotion_demand(base, np.zeros(3), MASK, settings(1, 10, multiplier=2.0),
                             np.random.default_rng(0))
    assert not demand.any()


@pytest.mark.parametrize("end_day", [61, 100])
def test_a_promotion_window_longer_than_the_run_is_rejected(end_day):
    with pytest.raises(ValueError, match="run has 60 days"):
        promotion_prices(np.array([250, 80, 60]), 60, MASK, settings(15, end_day))
    with pytest.raises(ValueError, match="run has 60 days"):
        promotion_demand(baseline(), MEANS, MASK, settings(15, end_day),
                         np.random.default_rng(0))
