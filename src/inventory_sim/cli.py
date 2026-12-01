import argparse
import json
import sqlite3
import sys

import numpy as np

from inventory_sim.config import Config, ConfigError, load_config
from inventory_sim.database import (connect, import_products, import_sales, init_schema,
                                    save_daily_results, save_run)
from inventory_sim.demand import estimate_daily_means
from inventory_sim.extensions.promotion import check_promotion
from inventory_sim.extensions.policy_tuning import run_policy_tuning
from inventory_sim.money import format_cents
from inventory_sim.queries import (best_sellers, history_matrix, revenue_by_category,
                                   simulation_run_summary, stored_products, stored_sales,
                                   units_and_revenue_by_product)
from inventory_sim.reporting import (VALIDATION_REPORT, write_daily_simulation,
                                     write_historical_summary, write_policy_comparison,
                                     write_report, write_tuning_tables, write_validation_report)
from inventory_sim.scenarios import ScenarioRun, run_scenarios
from inventory_sim.validation import ValidationResult, parse_iso_date, validate_inputs

VALIDATED_COMMANDS = ("validate", "import", "simulate", "run-all")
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
    parser.add_argument("--start-date", default="0001-01-01",
                        help="first date for best sellers, YYYY-MM-DD")
    parser.add_argument("--end-date", default="9999-12-31",
                        help="last date for best sellers, YYYY-MM-DD")
    parser.add_argument("command", choices=["validate", *COMMANDS])
    return parser


def parse_arguments(argv: list[str] | None) -> argparse.Namespace:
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
    if result.ok():
        print(f"validation passed, see {report}")
    else:
        print(f"validation failed with {len(result.issues)} issue(s), see {report}",
              file=sys.stderr)
    return result


def run_init_db(config: Config, args: argparse.Namespace, inputs: ValidationResult | None) -> None:
    """Create the database tables."""
    conn = connect(config.files.database)
    try:
        with conn:
            init_schema(conn)
    finally:
        conn.close()


def run_import(config: Config, args: argparse.Namespace, inputs: ValidationResult | None) -> None:
    """Load the validated products and sales into the database."""
    conn = connect(config.files.database)
    try:
        # One transaction: the products and sales are stored together or not at all.
        with conn:
            init_schema(conn)
            products = import_products(conn, list(inputs.products.values()))
            sales = import_sales(conn, inputs.sales)
    finally:
        conn.close()
    print(f"imported {products} products and {sales} sales rows")


def run_summary(config: Config, args: argparse.Namespace, inputs: ValidationResult | None) -> None:
    """Write historical_summary.csv and print the SQL summaries."""
    path = config.files.output_directory / "historical_summary.csv"
    conn = connect(config.files.database)
    try:
        write_historical_summary(path, units_and_revenue_by_product(conn))
        categories = revenue_by_category(conn)
        sellers = best_sellers(conn, args.start_date, args.end_date)
        runs = simulation_run_summary(conn)
    finally:
        conn.close()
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


def save_runs(conn: sqlite3.Connection, config: Config, runs: list[ScenarioRun]) -> None:
    """Store each run in the database and record its run id on the run."""
    for run in runs:
        seed = config.simulation.seed
        if config.policy_tuning is not None and run.scenario.startswith("evaluation_"):
            seed = config.policy_tuning.evaluation_seed
        run.run_id = save_run(conn, scenario=run.scenario, policy_name=run.policy.name,
                              policy_params=json.dumps(run.policy.params()),
                              seed=seed, days=config.simulation.days,
                              config_json=config.to_json())
        save_daily_results(conn, run.run_id, run.daily)


def run_simulate(config: Config, args: argparse.Namespace, inputs: ValidationResult | None) -> None:
    """Simulate every scenario, store the runs and write the output files."""
    # Products and sales are named tuples that start with product_id and with
    # (sale_date, product_id), so sorting them gives the order the database queries use.
    products = sorted(inputs.products.values())
    sales = sorted(inputs.sales)
    conn = connect(config.files.database)
    try:
        # One transaction: all runs of this command are stored together or not at all.
        with conn:
            if stored_products(conn) != products or stored_sales(conn) != sales:
                raise DatabaseMismatchError(
                    "the database does not match the input files; run import, or delete the "
                    "database file if the catalogue changed")
            _, history = history_matrix(conn)
            means = estimate_daily_means(history)
            tuning = None
            if config.policy_tuning is not None:
                tuning = run_policy_tuning(config, products, means)
                runs = tuning.runs
            else:
                runs = run_scenarios(config, products, means)
            save_runs(conn, config, runs)
            categories = revenue_by_category(conn)
            sellers = best_sellers(conn, args.start_date, args.end_date)
    finally:
        conn.close()
    output = config.files.output_directory
    write_daily_simulation(output / "daily_simulation.csv", runs)
    write_policy_comparison(output / "policy_comparison.csv", runs)
    write_report(output / "report.txt", config, runs, numpy_version=np.__version__,
                 category_revenue=categories, best_sellers=sellers, tuning=tuning)
    if tuning is not None:
        write_tuning_tables(output, config, tuning)
    print(f"wrote simulation results to {output}")


def run_all(config: Config, args: argparse.Namespace, inputs: ValidationResult | None) -> None:
    """Import, simulate and summarise."""
    run_import(config, args, inputs)
    run_simulate(config, args, inputs)
    run_summary(config, args, inputs)


COMMANDS = {
    "init-db": run_init_db,
    "import": run_import,
    "summary": run_summary,
    "simulate": run_simulate,
    "run-all": run_all,
}


def main(argv: list[str] | None = None) -> int:
    """Run one command and return the exit code."""
    args = parse_arguments(argv)
    try:
        config = load_config(args.config)
        inputs = None
        if args.command in VALIDATED_COMMANDS:
            inputs = check_inputs(config)
            if not inputs.ok():
                return EXIT_VALIDATION_FAILED
        if args.command != "validate":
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
