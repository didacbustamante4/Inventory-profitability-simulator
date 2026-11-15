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


def test_promotion_config_gives_four_runs_and_the_same_baseline(repo, catalogue_and_means):
    core = runs_for(repo, catalogue_and_means, "core")
    runs = runs_for(repo, catalogue_and_means, "promotion")
    assert [run.scenario for run in runs] == ["baseline"] * 2 + ["promotion"] * 2
    assert [run.policy.name for run in runs] == ["fixed_quantity", "order_up_to"] * 2
    assert runs[0].daily == core[0].daily
    assert runs[1].daily == core[1].daily


def test_promotion_changes_demand_only_in_the_window(repo, catalogue_and_means):
    runs = runs_for(repo, catalogue_and_means, "promotion")
    baseline, promoted = demand_of(runs[0]), demand_of(runs[2])
    outside = np.ones(baseline.shape, dtype=bool)
    outside[14:30, 0:2] = False
    assert np.array_equal(baseline[outside], promoted[outside])


def test_promoted_revenue_uses_the_discounted_price(repo, catalogue_and_means):
    rows = [row for row in runs_for(repo, catalogue_and_means, "promotion")[2].daily
            if row.product_id == "P001"]
    for row in rows:
        price = 225 if 15 <= row.day <= 30 else 250
        assert row.revenue_cents == row.units_sold * price
    assert rows[13].day == 14


def test_runs_are_reproducible(repo, catalogue_and_means):
    first = runs_for(repo, catalogue_and_means, "promotion")
    second = runs_for(repo, catalogue_and_means, "promotion")
    assert [run.daily for run in first] == [run.daily for run in second]
