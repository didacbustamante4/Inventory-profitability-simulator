import numpy as np

from inventory_sim.config import load_config
from inventory_sim.scenarios import run_scenarios


def runs_for(repo, catalogue_and_means, name):
    products, means = catalogue_and_means
    return run_scenarios(load_config(repo / "config" / f"{name}.toml"), products, means)


def demand_of(run):
    return np.array([row.demand for row in run.daily]).reshape(60, 8)


def test_core_config_gives_two_baseline_runs(repo, catalogue_and_means):
    runs = runs_for(repo, catalogue_and_means, "core")
    assert [run.scenario for run in runs] == ["baseline", "baseline"]
    assert [run.policy.name for run in runs] == ["fixed_quantity", "order_up_to"]


def test_both_policies_receive_the_same_demand(repo, catalogue_and_means):
    first, second = runs_for(repo, catalogue_and_means, "core")
    assert np.array_equal(demand_of(first), demand_of(second))


def test_runs_are_reproducible(repo, catalogue_and_means):
    first = runs_for(repo, catalogue_and_means, "core")
    second = runs_for(repo, catalogue_and_means, "core")
    assert [run.daily for run in first] == [run.daily for run in second]
