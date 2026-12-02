import csv
import os
from pathlib import Path

from inventory_sim.config import Config
from inventory_sim.extensions.policy_tuning import TuningResult
from inventory_sim.metrics import Measures
from inventory_sim.models import (SHOP_KEY, BestSellerRow, CategoryRevenueRow,
                                  ProductSalesRow)
from inventory_sim.money import format_cents, mean_cents
from inventory_sim.scenarios import ScenarioRun
from inventory_sim.validation import ValidationResult

VALIDATION_REPORT = "validation_report.txt"

ASSUMPTIONS = (
    "Historical sales equal historical demand; the shop had no shortages in that period.",
    "Daily demand per product is an independent Poisson count with the historical daily mean.",
    "Prices and purchase costs are constant throughout a simulation.",
    "An order placed at the end of a day arrives the next morning.",
    "Unmet demand is lost; it is not carried over to later days.",
    "Holding cost is charged on end-of-day stock; the fixed order cost is charged once per "
    "product order with a positive quantity.",
    "An order placed on the final day is charged but has not arrived when the run ends.",
    "Unsold stock is not an expense; it is reported separately at purchase cost.",
)
LIMITATIONS = (
    "Without trend, seasonality or correlation, the model may miss demand peaks and products "
    "that move together.",
    "Unlimited supply and one-day delivery cannot show supplier shortages or late orders.",
)
SINGLE_PATH_LIMITATION = (
    "One seeded demand path cannot show how often either policy would win across other demand draws.")
TUNING_LIMITATIONS = (
    "The finite grid may omit better policy settings outside the tested values.",
    "The fresh evaluation paths estimate performance under the model, not future real demand.",
)


def _display_path(path: str | Path, base: Path) -> str:
    try:
        return Path(os.path.relpath(path, base)).as_posix()
    except ValueError:
        return str(path)


def write_validation_report(result: ValidationResult, path: Path, relative_to: Path) -> None:
    """Write validation_report.txt, showing input paths relative to relative_to."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write("INPUT VALIDATION REPORT\n")
        stream.write(f"Status: {'PASS' if result.ok() else 'FAIL'}\n")
        if result.products_path is not None:
            stream.write(f"Products file: {_display_path(result.products_path, relative_to)}\n")
        if result.sales_path is not None:
            stream.write(f"Sales file: {_display_path(result.sales_path, relative_to)}\n")
        stream.write(f"Valid product rows parsed: {len(result.products)}\n")
        if result.sales_checked:
            stream.write(f"Valid sales rows parsed: {len(result.sales)}\n")
        else:
            stream.write("Sales file not checked because the catalogue is invalid\n")
        stream.write(f"Issues: {len(result.issues)}\n\n")
        if result.ok():
            stream.write("All input checks passed.\n")
        else:
            stream.write("Validation failed. Do not import or simulate these inputs.\n")
            for item in result.issues:
                location = _display_path(item.file, relative_to)
                if item.row is not None:
                    location += f", row {item.row}"
                stream.write(f"- {location}: {item.message}\n")


def _write_csv(path: Path, header: list[str], rows: list[list[object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def write_historical_summary(path: Path, rows: list[ProductSalesRow]) -> None:
    """Write historical_summary.csv in the layout of the checks file."""
    _write_csv(
        path,
        ["product_id", "days", "units_sold", "mean_daily_units", "revenue",
         "cost_of_goods_sold", "gross_profit"],
        [[row.product_id, row.days, row.units_sold, f"{row.mean_daily_units:.8f}",
          format_cents(row.revenue_cents), format_cents(row.cogs_cents),
          format_cents(row.revenue_cents - row.cogs_cents)] for row in rows])


def write_daily_simulation(path: Path, runs: list[ScenarioRun]) -> None:
    """Write daily_simulation.csv with one row per run, day and product."""
    rows = []
    for run in runs:
        for row in run.daily:
            rows.append([
                _run_id_cell(run), run.scenario, run.policy.name, row.day, row.product_id,
                row.opening_stock, row.arrivals, row.demand, row.units_sold, row.lost_sales,
                row.closing_stock, row.order_quantity, format_cents(row.revenue_cents),
                format_cents(row.cogs_cents), format_cents(row.holding_cost_cents),
                format_cents(row.ordering_cost_cents),
            ])
    _write_csv(
        path,
        ["run_id", "scenario", "policy", "day", "product_id", "opening_stock", "arrivals", "demand",
         "units_sold", "lost_sales", "closing_stock", "order_quantity", "revenue", "cogs",
         "holding_cost", "ordering_cost"],
        rows)


def _run_id_cell(run: ScenarioRun) -> int | str:
    return "" if run.run_id is None else run.run_id


def _rate_cell(rate: float | None) -> str:
    return "" if rate is None else f"{rate:.4f}"


def _rate_text(rate: float | None) -> str:
    return "n/a" if rate is None else f"{rate * 100:.1f}%"


def _comparison_row(run_id: int | str, scenario: str, policy: str, key: str,
                    m: Measures) -> list[object]:
    return [run_id, scenario, policy, key, m.demand, m.units_sold, m.lost_sales,
            _rate_cell(m.fulfilment_rate), format_cents(m.revenue_cents),
            format_cents(m.cogs_cents), format_cents(m.gross_profit_cents),
            format_cents(m.holding_cost_cents), format_cents(m.ordering_cost_cents),
            format_cents(m.operating_result_cents), m.final_stock,
            format_cents(m.final_inventory_value_cents), m.outstanding_order_units]


def write_policy_comparison(path: Path, runs: list[ScenarioRun]) -> None:
    """Write policy_comparison.csv with product and shop totals for each run."""
    rows = []
    for run in runs:
        for key, measures in run.measures.items():
            rows.append(_comparison_row(_run_id_cell(run), run.scenario,
                                        run.policy.name, key, measures))
    _write_csv(
        path,
        ["run_id", "scenario", "policy", "product_id", "demand", "units_sold", "lost_sales",
         "fulfilment_rate", "revenue", "cogs", "gross_profit", "holding_cost", "ordering_cost",
         "operating_result", "final_stock", "final_inventory_value",
         "outstanding_order_units"],
        rows)


def _operating_result(run: ScenarioRun) -> int:
    return run.measures[SHOP_KEY].operating_result_cents


def recommendation(runs: list[ScenarioRun]) -> str:
    """The policy with the higher shop operating result, or a tie, with its supporting costs."""
    scenario = runs[0].scenario
    best, other = runs
    if _operating_result(other) > _operating_result(best):
        best, other = other, best
    best_result = _operating_result(best)
    gap = best_result - _operating_result(other)
    if gap == 0:
        verdict = f"both policies have the same operating result ({format_cents(best_result)} EUR)."
    else:
        verdict = f"{best.policy.name} has the higher operating result, by {format_cents(gap)} EUR."
    evidence = []
    for run in runs:
        shop = run.measures[SHOP_KEY]
        costs = shop.holding_cost_cents + shop.ordering_cost_cents
        evidence.append(f"{run.policy.name}: holding plus ordering cost {format_cents(costs)} EUR, "
                        f"lost sales {shop.lost_sales} units.")
    return f"{scenario}: {verdict} {' '.join(evidence)} The result rests on one seeded demand path."


def _scenarios(runs: list[ScenarioRun]) -> dict[str, list[ScenarioRun]]:
    grouped: dict[str, list[ScenarioRun]] = {}
    for run in runs:
        grouped.setdefault(run.scenario, []).append(run)
    return grouped


def _policy_block(run: ScenarioRun) -> list[str]:
    m = run.measures[SHOP_KEY]
    params = ", ".join(f"{name}={value}" for name, value in run.policy.params().items())
    return [
        f"Policy: {run.policy.name} ({params})",
        f"  Run id: {'n/a' if run.run_id is None else run.run_id}",
        f"  Demand: {m.demand} units",
        f"  Units sold: {m.units_sold}",
        f"  Lost sales: {m.lost_sales}",
        f"  Fulfilment rate: {_rate_text(m.fulfilment_rate)}",
        f"  Revenue: {format_cents(m.revenue_cents)} EUR",
        f"  Cost of goods sold: {format_cents(m.cogs_cents)} EUR",
        f"  Gross profit: {format_cents(m.gross_profit_cents)} EUR",
        f"  Holding cost: {format_cents(m.holding_cost_cents)} EUR",
        f"  Ordering cost: {format_cents(m.ordering_cost_cents)} EUR",
        f"  Operating result: {format_cents(m.operating_result_cents)} EUR",
        f"  Final stock: {m.final_stock} units "
        f"(value {format_cents(m.final_inventory_value_cents)} EUR)",
        f"  Outstanding order units: {m.outstanding_order_units}",
    ]


def _tuning_report(config: Config, tuning: TuningResult) -> list[str]:
    """A short summary of selection and fresh evaluation results."""
    settings = config.policy_tuning
    selected = tuning.selected
    selected_total = sum(score.selected_cents for score in tuning.evaluation_scores)
    benchmark_total = sum(score.benchmark_cents for score in tuning.evaluation_scores)
    benchmark = {"threshold": config.policies.order_up_to_threshold,
                 "target": config.policies.order_up_to_target}
    lines = [
        "POLICY TUNING",
        f"Candidates: {len(tuning.selection_scores)} fixed-quantity and order-up-to settings",
        f"Selection: {settings.selection_runs} demand paths, seed {settings.selection_seed}",
        f"Selected: {selected.policy.name} {selected.policy.params()}; "
        f"selection mean operating result "
        f"{format_cents(mean_cents(selected.total_cents, settings.selection_runs))} EUR",
        f"Benchmark: existing order_up_to {benchmark}",
        f"Fresh evaluation: {settings.evaluation_runs} demand paths, seed {settings.evaluation_seed}",
        f"Selected mean operating result: "
        f"{format_cents(mean_cents(selected_total, settings.evaluation_runs))} EUR",
        f"Benchmark mean operating result: "
        f"{format_cents(mean_cents(benchmark_total, settings.evaluation_runs))} EUR",
    ]
    if selected.policy.name == "order_up_to" and selected.policy.params() == benchmark:
        lines.append("Recommendation: the selected policy is the benchmark; no improvement was found.")
    elif selected_total > benchmark_total:
        lines.append("Recommendation: the selected policy has the higher evaluation mean.")
    elif selected_total < benchmark_total:
        lines.append("Recommendation: the benchmark has the higher evaluation mean.")
    else:
        lines.append("Recommendation: the policies have the same evaluation mean.")
    lines.append("Fresh evaluation paths were not used to select the winner.")
    return lines


def write_tuning_tables(output: Path, config: Config, tuning: TuningResult) -> None:
    """Write candidate scores and the fresh evaluation results as CSV files."""
    settings = config.policy_tuning
    selection_rows = []
    for score in tuning.selection_scores:
        params = score.policy.params()
        selection_rows.append([
            score.policy.name, params["threshold"], params.get("quantity", ""),
            params.get("target", ""),
            format_cents(mean_cents(score.total_cents, settings.selection_runs)),
            "yes" if score == tuning.selected else "no",
        ])
    _write_csv(output / "tuning_selection.csv",
               ["policy", "threshold", "quantity", "target", "mean_operating_result_eur",
                "selected"],
               selection_rows)

    evaluation_rows = []
    for score in tuning.evaluation_scores:
        evaluation_rows.append([
            score.number, format_cents(score.selected_cents),
            format_cents(score.benchmark_cents),
            format_cents(score.selected_cents - score.benchmark_cents),
        ])
    _write_csv(output / "tuning_evaluation.csv",
               ["run", "selected_eur", "benchmark_eur", "difference_eur"],
               evaluation_rows)


def write_report(path: Path, config: Config, runs: list[ScenarioRun], *,
                 numpy_version: str, category_revenue: list[CategoryRevenueRow],
                 best_sellers: list[BestSellerRow],
                 tuning: TuningResult | None = None) -> None:
    """Write report.txt with the setup, results per scenario, recommendation and caveats."""
    grouped = _scenarios(runs)
    costs, policies = config.costs, config.policies
    fixed_label = "Baseline fixed quantity policy" if tuning is not None else "Fixed quantity policy"
    lines = [
        "INVENTORY AND PROFITABILITY REPORT",
        "",
        f"Configuration file: {config.source_path.name}",
        f"Days: {config.simulation.days}",
        f"Seed: {config.simulation.seed}",
        f"Currency: {config.simulation.currency}",
        f"Random numbers: NumPy {numpy_version}, numpy.random.default_rng (PCG64)",
        f"Extension: {config.extension or 'none'}",
        f"Holding cost per unit per day: {format_cents(costs.holding_per_unit_per_day_cents)} EUR",
        f"Fixed cost per order: {format_cents(costs.fixed_per_product_order_cents)} EUR",
        f"{fixed_label}: threshold={policies.fixed_quantity_threshold}, "
        f"quantity={policies.fixed_quantity_quantity}",
        f"Order up to policy: threshold={policies.order_up_to_threshold}, "
        f"target={policies.order_up_to_target}",
    ]
    if tuning is not None:
        lines.append(f"Policy tuning: {len(tuning.selection_scores)} candidates, "
                     f"{config.policy_tuning.selection_runs} selection runs and "
                     f"{config.policy_tuning.evaluation_runs} fresh evaluation runs")
    lines.append("")
    lines.append("HISTORICAL SALES")
    lines += [f"Revenue, {row.category}: {format_cents(row.revenue_cents)} EUR"
              for row in category_revenue]
    lines += [f"Best seller {rank}: {row.product_id} {row.name}, {row.units_sold} units"
              for rank, row in enumerate(best_sellers, start=1)]
    lines.append("")
    for scenario, scenario_runs in grouped.items():
        if tuning is not None and scenario.startswith("evaluation_"):
            continue
        lines += [f"SCENARIO: {scenario}", ""]
        for run in scenario_runs:
            lines += _policy_block(run) + [""]
    if tuning is not None:
        lines += _tuning_report(config, tuning)
    else:
        lines += ["RECOMMENDATION"]
        lines += [recommendation(scenario_runs) for scenario_runs in grouped.values()]
    lines.append("")
    lines += ["ASSUMPTIONS"] + [f"- {item}" for item in ASSUMPTIONS] + [""]
    lines += ["LIMITATIONS"] + [f"- {item}" for item in LIMITATIONS]
    if tuning is not None:
        lines += [f"- {item}" for item in TUNING_LIMITATIONS]
    else:
        lines.append(f"- {SINGLE_PATH_LIMITATION}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines) + "\n")
