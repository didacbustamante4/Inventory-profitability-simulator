import numpy as np
import pytest

from inventory_sim.policies import FixedQuantityPolicy, OrderUpToPolicy, ReplenishmentPolicy


@pytest.mark.parametrize("stock, expected", [(0, 40), (19, 40), (20, 0), (21, 0), (500, 0)])
def test_fixed_quantity_orders_only_strictly_below_threshold(stock, expected):
    assert FixedQuantityPolicy(threshold=20, quantity=40).order_quantity(stock) == expected


@pytest.mark.parametrize("stock, expected", [(0, 60), (19, 41), (20, 0), (21, 0), (500, 0)])
def test_order_up_to_fills_to_target_only_strictly_below_threshold(stock, expected):
    assert OrderUpToPolicy(threshold=20, target=60).order_quantity(stock) == expected


@pytest.mark.parametrize("policy", [
    FixedQuantityPolicy(threshold=0, quantity=40),
    OrderUpToPolicy(threshold=0, target=0),
])
def test_zero_threshold_never_orders(policy):
    assert policy.order_quantity(0) == 0


def test_order_up_to_target_may_equal_threshold():
    assert OrderUpToPolicy(threshold=20, target=20).order_quantity(5) == 15


@pytest.mark.parametrize("build", [
    lambda: FixedQuantityPolicy(threshold=-1, quantity=40),
    lambda: FixedQuantityPolicy(threshold=20, quantity=0),
    lambda: FixedQuantityPolicy(threshold=20, quantity=-5),
    lambda: OrderUpToPolicy(threshold=-1, target=60),
    lambda: OrderUpToPolicy(threshold=20, target=19),
])
def test_invalid_parameters_are_rejected(build):
    with pytest.raises(ValueError):
        build()


def test_base_class_cannot_be_used_directly():
    with pytest.raises(TypeError):
        ReplenishmentPolicy(threshold=20)


def test_both_policies_share_one_interface():
    policies = [FixedQuantityPolicy(20, 40), OrderUpToPolicy(20, 60)]
    assert [policy.name for policy in policies] == ["fixed_quantity", "order_up_to"]
    assert [policy.order_quantity(10) for policy in policies] == [40, 50]


@pytest.mark.parametrize("build", [
    lambda: FixedQuantityPolicy(threshold=1.5, quantity=40),
    lambda: FixedQuantityPolicy(threshold=20, quantity=40.0),
    lambda: FixedQuantityPolicy(threshold=True, quantity=40),
    lambda: FixedQuantityPolicy(threshold="20", quantity=40),
    lambda: OrderUpToPolicy(threshold=20, target=60.5),
    lambda: OrderUpToPolicy(threshold=None, target=60),
])
def test_non_integer_parameters_are_rejected(build):
    with pytest.raises(ValueError, match="must be an integer"):
        build()


def test_numpy_integers_are_accepted():
    policy = OrderUpToPolicy(threshold=np.int64(20), target=np.int64(60))
    assert policy.order_quantity(np.int64(5)) == 55


def test_numpy_integers_are_stored_as_plain_ints():
    policy = OrderUpToPolicy(threshold=np.int64(20), target=np.int64(60))
    assert type(policy.threshold) is int and type(policy.target) is int
    assert type(FixedQuantityPolicy(np.int64(1), np.int64(2)).quantity) is int


def test_params_describe_each_policy():
    assert FixedQuantityPolicy(threshold=20, quantity=40).params == {"threshold": 20, "quantity": 40}
    assert OrderUpToPolicy(threshold=20, target=60).params == {"threshold": 20, "target": 60}
