import argparse
import dataclasses
import json
import sqlite3
import sys
from collections.abc import Sequence

import numpy as np

from inventory_sim.config import Config, ConfigError, load_config
from inventory_sim.database import (connect, import_products, import_sales, init_schema,
                                    save_daily_results, save_run)
from inventory_sim.demand import estimate_daily_means
from inventory_sim.extensions.promotion import check_promotion
from inventory_sim.money import format_cents
from inventory_sim.queries import (best_sellers, history_matrix, revenue_by_category,
                                   sales_matrix, simulation_run_summary, stored_products,
                                   units_and_revenue_by_product)
from inventory_sim.reporting import (VALIDATION_REPORT, write_daily_simulation,
                                     write_historical_summary, write_policy_comparison,
                                     write_report, write_validation_report)
from inventory_sim.scenarios import ScenarioRun, run_scenarios
from inventory_sim.validation import ValidationResult, parse_iso_date, validate_inputs

VALIDATED_COMMANDS = ("validate", "import", "simulate", "run-all")
DEFAULT_START_DATE = "0001-01-01"
DEFAULT_END_DATE = "9999-12-31"
EXIT_VALIDATION_FAILED = 1
EXIT_CONFIG_ERROR = 2
EXIT_DATABASE_ERROR = 3
EXIT_FILE_ERROR = 4


class DatabaseMismatchError(Exception):
    """The database does not hold exactly the validated inputs."""


def build_parser() -> argparse.ArgumentParser:
    """The command-line parser."""
    parser = argparse.ArgumentParser(prog="inventory_sim",
                                     description="Inventory and profitability simulator")
    parser.add_argument("--config", required=True, help="path to a TOML configuration file")
    parser.add_argument("--start-date", default=DEFAULT_START_DATE,
                        help="first date for best sellers, YYYY-MM-DD")
    parser.add_argument("--end-date", default=DEFAULT_END_DATE,
                        help="last date for best sellers, YYYY-MM-DD")
    parser.add_argument("command", choices=list(COMMANDS))
    return parser


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse the arguments and reject bad or reversed best-seller dates."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        start = parse_iso_date(args.start_date)
        end = parse_iso_date(args.end_date)
    except ValueError as exc:
        parser.error(f"dates must be valid YYYY-MM-DD dates, got {exc}")
    if start > end:
        parser.error("--start-date must not be after --end-date")
    return args


def check_inputs(config: Config) -> ValidationResult:
    """Validate the input CSVs and write validation_report.txt."""
    result = validate_inputs(config.files.products, config.files.historical_sales)
    if result.sales_checked and config.promotion is not None:
        check_promotion(result, config.source_path, config.promotion)
    report = config.files.output_directory / VALIDATION_REPORT
    write_validation_report(result, report, relative_to=config.source_path.parent)
    if result.ok:
        print(f"validation passed, see {report}")
    else:
        print(f"validation failed with {len(result.issues)} issue(s), see {report}",
              file=sys.stderr)
    return result


def run_validate(config: Config, args: argparse.Namespace, inputs: ValidationResult | None) -> None:
    """The validate command; the checks have already run."""


def run_init_db(config: Config, args: argparse.Namespace, inputs: ValidationResult | None) -> None:
    """Create the database tables."""
    with connect(config.files.database) as conn:
        init_schema(conn)


def run_import(config: Config, args: argparse.Namespace, inputs: ValidationResult | None) -> None:
    """Load the validated products and sales into the database."""
    with connect(config.files.database) as conn:
        init_schema(conn)
        products = import_products(conn, inputs.products.values())
        sales = import_sales(conn, inputs.sales)
    print(f"imported {products} products and {sales} sales rows")


def run_summary(config: Config, args: argparse.Namespace, inputs: ValidationResult | None) -> None:
    """Write historical_summary.csv and print the SQL summaries."""
    path = config.files.output_directory / "historical_summary.csv"
    with connect(config.files.database) as conn:
        write_historical_summary(path, units_and_revenue_by_product(conn))
        categories = revenue_by_category(conn)
        sellers = best_sellers(conn, args.start_date, args.end_date)
        runs = simulation_run_summary(conn)
    print(f"wrote {path}")
    for row in categories:
        print(f"revenue {row.category}: {format_cents(row.revenue_cents)}")
    for row in sellers:
        print(f"best seller {row.product_id} {row.name}: {row.units_sold} units")
    for row in runs:
        print(f"run {row.run_id}: {row.scenario} {row.policy_name} seed {row.seed} "
              f"days {row.days} sold {row.units_sold} lost {row.lost_sales} "
              f"revenue {format_cents(row.revenue_cents)} "
              f"operating result {format_cents(row.operating_result_cents)}")


def save_runs(conn: sqlite3.Connection, config: Config, runs: list[ScenarioRun]) -> list[ScenarioRun]:
    """Store each run in the database and return the runs with their run ids."""
    saved = []
    for run in runs:
        run_id = save_run(conn, scenario=run.scenario, policy_name=run.policy.name,
                          policy_params=json.dumps(run.policy.params),
                          seed=config.simulation.seed, days=config.simulation.days,
                          config_json=config.to_json())
        save_daily_results(conn, run_id, run.daily)
        saved.append(dataclasses.replace(run, run_id=run_id))
    return saved


def run_simulate(config: Config, args: argparse.Namespace, inputs: ValidationResult | None) -> None:
    """Simulate every scenario, store the runs and write the output files."""
    products = sorted(inputs.products.values(), key=lambda product: product.product_id)
    with connect(config.files.database) as conn:
        _, history = history_matrix(conn)
        expected = sales_matrix([product.product_id for product in products], inputs.sales)
        if stored_products(conn) != products or not np.array_equal(history, expected):
            raise DatabaseMismatchError(
                "the database does not match the input files; run import, or delete the "
                "database file if the catalogue changed")
        runs = run_scenarios(config, products, estimate_daily_means(history))
        runs = save_runs(conn, config, runs)
        categories = revenue_by_category(conn)
        sellers = best_sellers(conn, args.start_date, args.end_date)
    output = config.files.output_directory
    write_daily_simulation(output / "daily_simulation.csv", runs)
    write_policy_comparison(output / "policy_comparison.csv", runs)
    write_report(output / "report.txt", config, runs, numpy_version=np.__version__,
                 category_revenue=categories, best_sellers=sellers)
    print(f"wrote simulation results to {output}")


def run_all(config: Config, args: argparse.Namespace, inputs: ValidationResult | None) -> None:
    """Initialise the database, import, summarise and simulate."""
    run_init_db(config, args, inputs)
    run_import(config, args, inputs)
    run_summary(config, args, inputs)
    run_simulate(config, args, inputs)


COMMANDS = {
    "validate": run_validate,
    "init-db": run_init_db,
    "import": run_import,
    "summary": run_summary,
    "simulate": run_simulate,
    "run-all": run_all,
}


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command and return the exit code."""
    args = parse_arguments(argv)
    try:
        config = load_config(args.config)
        inputs = None
        if args.command in VALIDATED_COMMANDS:
            inputs = check_inputs(config)
            if not inputs.ok:
                return EXIT_VALIDATION_FAILED
        COMMANDS[args.command](config, args, inputs)
        return 0
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return EXIT_CONFIG_ERROR
    except DatabaseMismatchError as exc:
        print(f"database error: {exc}", file=sys.stderr)
        return EXIT_DATABASE_ERROR
    except sqlite3.Error as exc:
        print(f"database error: {exc}; run init-db and import first", file=sys.stderr)
        return EXIT_DATABASE_ERROR
    except OSError as exc:
        print(f"file error: {exc}", file=sys.stderr)
        return EXIT_FILE_ERROR
