from dataclasses import dataclass

import numpy as np

from inventory_sim.config import Config
from inventory_sim.demand import generate_demand
from inventory_sim.engine import SimulationResult, simulate
from inventory_sim.extensions.promotion import promotion_demand, promotion_prices
from inventory_sim.metrics import Measures, compute_measures, daily_rows
from inventory_sim.models import DailyResultRow, Product
from inventory_sim.policies import FixedQuantityPolicy, OrderUpToPolicy, ReplenishmentPolicy

BASELINE = "baseline"
PROMOTION = "promotion"


@dataclass(frozen=True)
class ScenarioRun:
    """One scenario simulated under one policy."""

    scenario: str
    policy: ReplenishmentPolicy
    result: SimulationResult
    daily: list[DailyResultRow]
    measures: dict[str, Measures]
    run_id: int | None = None


def _policies(config: Config) -> list[ReplenishmentPolicy]:
    settings = config.policies
    return [
        FixedQuantityPolicy(settings.fixed_quantity_threshold, settings.fixed_quantity_quantity),
        OrderUpToPolicy(settings.order_up_to_threshold, settings.order_up_to_target),
    ]


def _run_policies(config: Config, products: list[Product], scenario: str, demand: np.ndarray,
                  prices: np.ndarray | None) -> list[ScenarioRun]:
    initial_stock = np.array([product.initial_stock for product in products], dtype=np.int64)
    costs = config.costs
    runs = []
    for policy in _policies(config):
        result = simulate(initial_stock, demand, [policy] * len(products))
        args = (result, products, costs.holding_per_unit_per_day_cents,
                costs.fixed_per_product_order_cents, prices)
        runs.append(ScenarioRun(scenario, policy, result, daily_rows(*args),
                                compute_measures(*args)))
    return runs


def run_scenarios(config: Config, products: list[Product],
                  means: np.ndarray) -> list[ScenarioRun]:
    """Run the baseline, and the promotion if configured, under both policies."""
    ids = [product.product_id for product in products]
    if ids != sorted(ids):
        raise ValueError("products must be sorted by product_id")
    if len(means) != len(products):
        raise ValueError(f"expected one mean per product ({len(products)}), got {len(means)}")
    days, seed = config.simulation.days, config.simulation.seed
    baseline = generate_demand(means, days, np.random.default_rng(seed))
    runs = _run_policies(config, products, BASELINE, baseline, None)
    if config.promotion is not None:
        settings = config.promotion
        mask = np.array([product_id in settings.product_ids for product_id in ids])
        demand = promotion_demand(baseline, means, mask, settings,
                                  np.random.default_rng([seed, 1]))
        prices = promotion_prices(
            np.array([product.selling_price_cents for product in products]), days, mask,
            settings)
        runs += _run_policies(config, products, PROMOTION, demand, prices)
    return runs
