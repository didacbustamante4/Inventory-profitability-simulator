import numpy as np

from inventory_sim.config import Config
from inventory_sim.demand import generate_demand
from inventory_sim.engine import simulate
from inventory_sim.extensions.promotion import promotion_demand, promotion_prices
from inventory_sim.metrics import Measures, compute_measures, daily_rows
from inventory_sim.models import DailyResultRow, Product
from inventory_sim.policies import FixedQuantityPolicy, OrderUpToPolicy, ReplenishmentPolicy

BASELINE = "baseline"
PROMOTION = "promotion"


class ScenarioRun:
    """One scenario simulated under one policy. run_id is None until the run is saved."""

    def __init__(self, scenario: str, policy: ReplenishmentPolicy,
                 daily: list[DailyResultRow], measures: dict[str, Measures],
                 run_id: int | None = None) -> None:
        self.scenario = scenario
        self.policy = policy
        self.daily = daily
        self.measures = measures
        self.run_id = run_id

    def __repr__(self) -> str:
        return f"ScenarioRun({self.scenario!r}, {self.policy!r}, run_id={self.run_id})"


def _run_policies(config: Config, products: list[Product], scenario: str, demand: np.ndarray,
                  prices: np.ndarray | None) -> list[ScenarioRun]:
    settings = config.policies
    policies = [
        FixedQuantityPolicy(settings.fixed_quantity_threshold, settings.fixed_quantity_quantity),
        OrderUpToPolicy(settings.order_up_to_threshold, settings.order_up_to_target),
    ]
    runs = []
    for policy in policies:
        runs.append(run_one_policy(config, products, scenario, demand, policy, prices))
    return runs


def run_one_policy(config: Config, products: list[Product], scenario: str,
                   demand: np.ndarray, policy: ReplenishmentPolicy,
                   prices: np.ndarray | None = None) -> ScenarioRun:
    """Simulate and measure one policy on a given demand array."""
    initial_stock = np.array([product.initial_stock for product in products], dtype=np.int64)
    costs = config.costs
    result = simulate(initial_stock, demand, [policy] * len(products))
    daily = daily_rows(result, products, costs.holding_per_unit_per_day_cents,
                       costs.fixed_per_product_order_cents, prices)
    measures = compute_measures(result, products, costs.holding_per_unit_per_day_cents,
                                costs.fixed_per_product_order_cents, prices)
    return ScenarioRun(scenario, policy, daily, measures)


def run_scenarios(config: Config, products: list[Product],
                  means: np.ndarray) -> list[ScenarioRun]:
    """Run the baseline, and the promotion if configured, under both policies."""
    ids = [product.product_id for product in products]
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
