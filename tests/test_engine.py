import numpy as np
import pytest

from inventory_sim.engine import simulate
from inventory_sim.policies import FixedQuantityPolicy, OrderUpToPolicy

DEMAND = np.array([[4], [3], [0], [10]])


def test_fixed_quantity_hand_checked_run():
    r = simulate(np.array([5]), DEMAND, [FixedQuantityPolicy(threshold=3, quantity=4)])
    assert r.policy_name == "fixed_quantity"
    assert r.opening_stock[:, 0].tolist() == [5, 1, 2, 6]
    assert r.arrivals[:, 0].tolist() == [0, 4, 4, 0]
    assert r.units_sold[:, 0].tolist() == [4, 3, 0, 6]
    assert r.lost_sales[:, 0].tolist() == [0, 0, 0, 4]
    assert r.closing_stock[:, 0].tolist() == [1, 2, 6, 0]
    assert r.order_quantity[:, 0].tolist() == [4, 4, 0, 4]
    assert r.outstanding_order_units.tolist() == [4]


def test_order_up_to_hand_checked_run():
    r = simulate(np.array([5]), DEMAND, [OrderUpToPolicy(threshold=3, target=6)])
    assert r.opening_stock[:, 0].tolist() == [5, 1, 3, 3]
    assert r.arrivals[:, 0].tolist() == [0, 5, 0, 0]
    assert r.units_sold[:, 0].tolist() == [4, 3, 0, 3]
    assert r.lost_sales[:, 0].tolist() == [0, 0, 0, 7]
    assert r.closing_stock[:, 0].tolist() == [1, 3, 3, 0]
    assert r.order_quantity[:, 0].tolist() == [5, 0, 0, 6]


def test_one_day_run_orders_but_receives_nothing():
    r = simulate(np.array([2]), np.array([[5]]), [FixedQuantityPolicy(3, 4)])
    assert r.arrivals[:, 0].tolist() == [0]
    assert r.units_sold[:, 0].tolist() == [2]
    assert r.lost_sales[:, 0].tolist() == [3]
    assert r.order_quantity[:, 0].tolist() == [4]


def test_zero_threshold_never_orders_and_loses_demand():
    r = simulate(np.array([3]), np.array([[2], [2], [2]]), [FixedQuantityPolicy(0, 4)])
    assert r.order_quantity[:, 0].tolist() == [0, 0, 0]
    assert r.units_sold[:, 0].tolist() == [2, 1, 0]
    assert r.lost_sales[:, 0].tolist() == [0, 1, 2]


def test_each_product_uses_its_own_policy():
    demand = np.array([[4, 4], [3, 3], [0, 0], [10, 10]])
    r = simulate(np.array([5, 5]), demand,
                 [FixedQuantityPolicy(3, 4), OrderUpToPolicy(3, 6)])
    assert r.closing_stock[:, 0].tolist() == [1, 2, 6, 0]
    assert r.closing_stock[:, 1].tolist() == [1, 3, 3, 0]
    assert r.order_quantity[:, 0].tolist() == [4, 4, 0, 4]
    assert r.order_quantity[:, 1].tolist() == [5, 0, 0, 6]


def test_demand_is_not_modified():
    demand = DEMAND.copy()
    simulate(np.array([5]), demand, [FixedQuantityPolicy(3, 4)])
    assert np.array_equal(demand, DEMAND)


def test_result_arrays_are_integers():
    r = simulate(np.array([5]), DEMAND, [FixedQuantityPolicy(3, 4)])
    for array in (r.opening_stock, r.arrivals, r.demand, r.units_sold, r.lost_sales,
                  r.closing_stock, r.order_quantity):
        assert array.dtype == np.int64
        assert array.shape == (4, 1)


@pytest.mark.parametrize("initial, demand, policies", [
    (np.array([5]), np.array([4, 3]), [FixedQuantityPolicy(3, 4)]),
    (np.array([5]), np.zeros((0, 1), dtype=int), [FixedQuantityPolicy(3, 4)]),
    (np.array([5]), np.array([[1], [2]]), [FixedQuantityPolicy(3, 4)] * 2),
    (np.array([5, 5]), np.array([[1], [2]]), [FixedQuantityPolicy(3, 4)]),
])
def test_mismatched_shapes_are_rejected(initial, demand, policies):
    with pytest.raises(ValueError):
        simulate(initial, demand, policies)


@pytest.mark.parametrize("policy", [FixedQuantityPolicy(20, 40), OrderUpToPolicy(20, 60)])
def test_stock_is_conserved_and_never_negative(policy):
    demand = np.random.default_rng(7).poisson(12, size=(30, 4))
    r = simulate(np.array([30, 0, 10, 50]), demand, [policy] * 4)
    assert np.array_equal(r.closing_stock, r.opening_stock + r.arrivals - r.units_sold)
    assert np.array_equal(r.units_sold + r.lost_sales, r.demand)
    for array in (r.opening_stock, r.arrivals, r.units_sold, r.lost_sales, r.closing_stock,
                  r.order_quantity):
        assert (array >= 0).all()


@pytest.mark.parametrize("policy", [FixedQuantityPolicy(20, 40), OrderUpToPolicy(20, 60)])
def test_orders_arrive_the_next_morning(policy):
    demand = np.random.default_rng(8).poisson(12, size=(30, 4))
    r = simulate(np.array([30, 0, 10, 50]), demand, [policy] * 4)
    assert (r.arrivals[0] == 0).all()
    assert np.array_equal(r.arrivals[1:], r.order_quantity[:-1])
