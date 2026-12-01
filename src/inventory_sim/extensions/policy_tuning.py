from collections import namedtuple

import numpy as np

from inventory_sim.config import Config
from inventory_sim.demand import generate_demand
from inventory_sim.engine import simulate
from inventory_sim.metrics import compute_measures
from inventory_sim.models import SHOP_KEY, Product
from inventory_sim.policies import FixedQuantityPolicy, OrderUpToPolicy
from inventory_sim.scenarios import ScenarioRun, run_one_policy, run_scenarios


SelectionScore = namedtuple("SelectionScore", ["threshold", "quantity", "total_cents"])
EvaluationScore = namedtuple("EvaluationScore", ["number", "fixed_cents", "order_up_to_cents"])
TuningResult = namedtuple("TuningResult", ["selected", "selection_scores",
                                           "evaluation_scores", "runs"])


def _shop_operating_result(config: Config, products: list[Product], demand: np.ndarray,
                           policy: FixedQuantityPolicy) -> int:
    """Operating result for one candidate and one demand path, in cents."""
    initial_stock = np.array([product.initial_stock for product in products], dtype=np.int64)
    result = simulate(initial_stock, demand, [policy] * len(products))
    costs = config.costs
    measures = compute_measures(result, products, costs.holding_per_unit_per_day_cents,
                                costs.fixed_per_product_order_cents)
    return measures[SHOP_KEY].operating_result_cents


def run_policy_tuning(config: Config, products: list[Product],
                      means: np.ndarray) -> TuningResult:
    """Choose fixed-quantity settings, then check them on fresh demand paths."""
    settings = config.policy_tuning
    if settings is None:
        raise ValueError("policy tuning is not selected")

    selection_rng = np.random.default_rng(settings.selection_seed)
    selection_demands = []
    for _ in range(settings.selection_runs):
        selection_demands.append(generate_demand(means, config.simulation.days, selection_rng))

    selection_scores = []
    selected = None
    for threshold in settings.thresholds:
        for quantity in settings.quantities:
            policy = FixedQuantityPolicy(threshold, quantity)
            total_cents = 0
            for demand in selection_demands:
                total_cents += _shop_operating_result(config, products, demand, policy)
            score = SelectionScore(threshold, quantity, total_cents)
            selection_scores.append(score)
            # Sorted settings make the smallest threshold, then quantity, win a tie.
            if selected is None or score.total_cents > selected.total_cents:
                selected = score

    runs = run_scenarios(config, products, means)
    fixed_policy = FixedQuantityPolicy(selected.threshold, selected.quantity)
    up_to_policy = OrderUpToPolicy(config.policies.order_up_to_threshold,
                                  config.policies.order_up_to_target)
    evaluation_rng = np.random.default_rng(settings.evaluation_seed)
    evaluation_scores = []
    for number in range(1, settings.evaluation_runs + 1):
        demand = generate_demand(means, config.simulation.days, evaluation_rng)
        scenario = f"evaluation_{number:02d}"
        fixed_run = run_one_policy(config, products, scenario, demand, fixed_policy)
        up_to_run = run_one_policy(config, products, scenario, demand, up_to_policy)
        runs.append(fixed_run)
        runs.append(up_to_run)
        evaluation_scores.append(EvaluationScore(
            number, fixed_run.measures[SHOP_KEY].operating_result_cents,
            up_to_run.measures[SHOP_KEY].operating_result_cents))
    return TuningResult(selected, selection_scores, evaluation_scores, runs)
