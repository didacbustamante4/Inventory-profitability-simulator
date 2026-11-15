import csv
import dataclasses
import re

import numpy as np

from inventory_sim.config import load_config
from inventory_sim.models import SHOP_KEY, BestSellerRow, CategoryRevenueRow, ProductSalesRow
from inventory_sim.money import format_cents
from inventory_sim.reporting import (ASSUMPTIONS, LIMITATIONS, recommendation,
                                     write_daily_simulation, write_historical_summary,
                                     write_policy_comparison, write_report)
from inventory_sim.scenarios import run_scenarios

DAILY_HEADER = ("run_id,scenario,policy,day,product_id,opening_stock,arrivals,demand,units_sold,"
                "lost_sales,closing_stock,order_quantity,revenue,cogs,holding_cost,"
                "ordering_cost")
COMPARISON_HEADER = ("run_id,scenario,policy,product_id,demand,units_sold,lost_sales,fulfilment_rate,"
                     "revenue,cogs,gross_profit,holding_cost,ordering_cost,operating_result,"
                     "final_stock,final_inventory_value,outstanding_order_units")


def build_runs(repo, catalogue_and_means, name="core", zero_demand=False):
    products, means = catalogue_and_means
    if zero_demand:
        means = np.zeros_like(means)
    config = load_config(repo / "config" / f"{name}.toml")
    return config, run_scenarios(config, products, means)


def write_test_report(path, config, runs, numpy_version="9.9.9"):
    write_report(path, config, runs, numpy_version=numpy_version,
                 category_revenue=[CategoryRevenueRow("Stationery", 123456)],
                 best_sellers=[BestSellerRow("P001", "Notebook", 733)])


def read_lines(path):
    return path.read_text(encoding="utf-8").splitlines()


def test_daily_simulation_has_one_row_per_run_day_and_product(repo, catalogue_and_means, tmp_path):
    _, runs = build_runs(repo, catalogue_and_means)
    write_daily_simulation(tmp_path / "daily.csv", runs)
    lines = read_lines(tmp_path / "daily.csv")
    assert lines[0] == DAILY_HEADER
    assert len(lines) - 1 == 2 * 60 * 8
    for row in list(csv.DictReader(lines))[:50]:
        for column in ("revenue", "cogs", "holding_cost", "ordering_cost"):
            assert re.fullmatch(r"-?\d+\.\d{2}", row[column])


def test_policy_comparison_has_product_rows_and_a_shop_row(repo, catalogue_and_means, tmp_path):
    _, runs = build_runs(repo, catalogue_and_means)
    write_policy_comparison(tmp_path / "comparison.csv", runs)
    lines = read_lines(tmp_path / "comparison.csv")
    assert lines[0] == COMPARISON_HEADER
    rows = list(csv.DictReader(lines))
    assert len(rows) == 2 * 9
    assert rows[8]["product_id"] == SHOP_KEY
    assert rows[17]["product_id"] == SHOP_KEY


def test_promotion_comparison_rows_hold_promotion_minus_baseline(repo, catalogue_and_means,
                                                                  tmp_path):
    _, runs = build_runs(repo, catalogue_and_means, "promotion")
    write_policy_comparison(tmp_path / "comparison.csv", runs)
    rows = list(csv.DictReader(read_lines(tmp_path / "comparison.csv")))
    assert len(rows) == 4 * 9 + 2
    for row, base, promoted in zip(rows[-2:], runs[:2], runs[2:]):
        before, after = base.measures[SHOP_KEY], promoted.measures[SHOP_KEY]
        assert row["scenario"] == "promotion_minus_baseline"
        assert (row["run_id"], row["product_id"], row["fulfilment_rate"]) == ("", SHOP_KEY, "")
        assert row["policy"] == promoted.policy.name
        assert row["lost_sales"] == str(after.lost_sales - before.lost_sales)
        assert row["revenue"] == format_cents(after.revenue_cents - before.revenue_cents)
        assert row["operating_result"] == format_cents(
            after.operating_result_cents - before.operating_result_cents)


def test_zero_demand_is_written_as_an_empty_fulfilment_cell(repo, catalogue_and_means, tmp_path):
    config, runs = build_runs(repo, catalogue_and_means, zero_demand=True)
    write_policy_comparison(tmp_path / "comparison.csv", runs)
    write_test_report(tmp_path / "report.txt", config, runs, "x")
    rows = list(csv.DictReader(read_lines(tmp_path / "comparison.csv")))
    assert {row["fulfilment_rate"] for row in rows} == {""}
    assert "n/a" in (tmp_path / "report.txt").read_text(encoding="utf-8")


def test_historical_summary_matches_the_supplied_checks(repo, tmp_path):
    rows = [ProductSalesRow("P001", 90, 733, 733 / 90, 183250, 87960),
            ProductSalesRow("P002", 90, 1383, 1383 / 90, 110640, 41490)]
    write_historical_summary(tmp_path / "summary.csv", rows)
    expected = read_lines(repo / "checks" / "expected_historical_by_product.csv")[:3]
    assert read_lines(tmp_path / "summary.csv") == expected


def with_shop_result(run, cents):
    shop = dataclasses.replace(run.measures[SHOP_KEY], operating_result_cents=cents)
    return dataclasses.replace(run, measures={**run.measures, SHOP_KEY: shop})


def evidence(run):
    shop = run.measures[SHOP_KEY]
    costs = format_cents(shop.holding_cost_cents + shop.ordering_cost_cents)
    return (f"{run.policy.name}: holding plus ordering cost {costs} EUR, "
            f"lost sales {shop.lost_sales} units.")


def test_recommendation_names_the_better_policy_with_its_evidence(repo, catalogue_and_means):
    _, runs = build_runs(repo, catalogue_and_means)
    first, second = with_shop_result(runs[0], 10000), with_shop_result(runs[1], 8750)
    assert recommendation([first, second]) == (
        "baseline: fixed_quantity has the higher operating result, by 12.50 EUR. "
        f"{evidence(first)} {evidence(second)} "
        "The result rests on one seeded demand path.")
    assert recommendation([second, first]).startswith(
        "baseline: fixed_quantity has the higher operating result, by 12.50 EUR. ")


def test_recommendation_reports_a_tie(repo, catalogue_and_means):
    _, runs = build_runs(repo, catalogue_and_means)
    tied = [with_shop_result(run, 10000) for run in runs]
    assert recommendation(tied) == (
        "baseline: both policies have the same operating result (100.00 EUR). "
        f"{evidence(tied[0])} {evidence(tied[1])} "
        "The result rests on one seeded demand path.")


def test_report_contains_every_section(repo, catalogue_and_means, tmp_path):
    config, runs = build_runs(repo, catalogue_and_means, "promotion")
    write_test_report(tmp_path / "report.txt", config, runs)
    text = (tmp_path / "report.txt").read_text(encoding="utf-8")
    for expected in ("INVENTORY AND PROFITABILITY REPORT", "baseline", "promotion",
                     "RECOMMENDATION", "PROMOTION EFFECT", "revenue", "NumPy 9.9.9",
                     "Revenue, Stationery: 1234.56 EUR", "Best seller 1: P001 Notebook, 733 units",
                     f"Seed: {config.simulation.seed}", *ASSUMPTIONS, *LIMITATIONS):
        assert expected in text


def test_report_header_shows_the_effective_configuration(repo, catalogue_and_means, tmp_path):
    config, runs = build_runs(repo, catalogue_and_means, "promotion")
    write_test_report(tmp_path / "report.txt", config, runs)
    text = (tmp_path / "report.txt").read_text(encoding="utf-8")
    for expected in ("Holding cost per unit per day: 0.02 EUR", "Fixed cost per order: 1.00 EUR",
                     "Fixed quantity policy: threshold=20, quantity=40",
                     "Order up to policy: threshold=20, target=60",
                     "Promotion: products P001, P002, days 15 to 30, discount 0.1, "
                     "demand multiplier 1.5"):
        assert expected in text


def test_report_without_promotion_has_no_promotion_section(repo, catalogue_and_means, tmp_path):
    config, runs = build_runs(repo, catalogue_and_means)
    write_test_report(tmp_path / "report.txt", config, runs)
    text = (tmp_path / "report.txt").read_text(encoding="utf-8")
    assert "PROMOTION EFFECT" not in text
    assert "Extension: none" in text
    assert "Promotion:" not in text


def test_writing_twice_replaces_the_file(repo, catalogue_and_means, tmp_path):
    _, runs = build_runs(repo, catalogue_and_means)
    path = tmp_path / "out" / "daily.csv"
    write_daily_simulation(path, runs)
    write_daily_simulation(path, runs)
    assert len(read_lines(path)) == 2 * 60 * 8 + 1


def test_run_ids_are_written_when_known(repo, catalogue_and_means, tmp_path):
    _, runs = build_runs(repo, catalogue_and_means)
    runs = [dataclasses.replace(run, run_id=index + 1) for index, run in enumerate(runs)]
    write_policy_comparison(tmp_path / "comparison.csv", runs)
    ids = {row["run_id"] for row in csv.DictReader(read_lines(tmp_path / "comparison.csv"))}
    assert ids == {"1", "2"}
