from collections import namedtuple

import numpy as np

from inventory_sim.config import Config
from inventory_sim.demand import generate_demand
from inventory_sim.engine import simulate
from inventory_sim.metrics import compute_measures
from inventory_sim.models import SHOP_KEY, Product
from inventory_sim.policies import FixedQuantityPolicy, OrderUpToPolicy, ReplenishmentPolicy
from inventory_sim.scenarios import run_one_policy, run_scenarios


SelectionScore = namedtuple("SelectionScore", ["policy", "total_cents"])
EvaluationScore = namedtuple("EvaluationScore", ["number", "selected_cents", "benchmark_cents"])
TuningResult = namedtuple("TuningResult", ["selected", "selection_scores",
                                           "evaluation_scores", "runs"])


def _shop_operating_result(config: Config, products: list[Product], demand: np.ndarray,
                           policy: ReplenishmentPolicy) -> int:
    """Operating result for one candidate and one demand path, in cents."""
    initial_stock = np.array([product.initial_stock for product in products], dtype=np.int64)
    result = simulate(initial_stock, demand, [policy] * len(products))
    costs = config.costs
    measures = compute_measures(result, products, costs.holding_per_unit_per_day_cents,
                                costs.fixed_per_product_order_cents)
    return measures[SHOP_KEY].operating_result_cents


def run_policy_tuning(config: Config, products: list[Product],
                      means: np.ndarray) -> TuningResult:
    """Choose one of both policy types, then check it on fresh demand paths."""
    settings = config.policy_tuning
    if settings is None:
        raise ValueError("policy tuning is not selected")

    selection_rng = np.random.default_rng(settings.selection_seed)
    selection_demands = []
    for _ in range(settings.selection_runs):
        selection_demands.append(generate_demand(means, config.simulation.days, selection_rng))

    candidates = []
    for threshold in settings.fixed_thresholds:
        for quantity in settings.fixed_quantities:
            candidates.append(FixedQuantityPolicy(threshold, quantity))
    for threshold in settings.up_to_thresholds:
        for target in settings.up_to_targets:
            candidates.append(OrderUpToPolicy(threshold, target))

    benchmark = OrderUpToPolicy(config.policies.order_up_to_threshold,
                                config.policies.order_up_to_target)
    selection_scores = []
    selected = None
    for policy in candidates:
        total_cents = 0
        for demand in selection_demands:
            total_cents += _shop_operating_result(config, products, demand, policy)
        score = SelectionScore(policy, total_cents)
        selection_scores.append(score)
        is_benchmark = policy.name == benchmark.name and policy.params() == benchmark.params()
        if selected is None or score.total_cents > selected.total_cents:
            selected = score
        elif score.total_cents == selected.total_cents and is_benchmark:
            # On a tie, the existing benchmark wins over the other candidates.
            selected = score

    runs = run_scenarios(config, products, means)
    evaluation_rng = np.random.default_rng(settings.evaluation_seed)
    evaluation_scores = []
    for number in range(1, settings.evaluation_runs + 1):
        demand = generate_demand(means, config.simulation.days, evaluation_rng)
        selected_run = run_one_policy(config, products, f"evaluation_{number:02d}_selected",
                                      demand, selected.policy)
        benchmark_run = run_one_policy(config, products, f"evaluation_{number:02d}_benchmark",
                                       demand, benchmark)
        runs.append(selected_run)
        runs.append(benchmark_run)
        evaluation_scores.append(EvaluationScore(
            number, selected_run.measures[SHOP_KEY].operating_result_cents,
            benchmark_run.measures[SHOP_KEY].operating_result_cents))
    return TuningResult(selected, selection_scores, evaluation_scores, runs)
