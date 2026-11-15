import dataclasses
import sqlite3
from datetime import date

import pytest

from inventory_sim.database import (connect, import_products, import_sales, init_schema,
                                    save_daily_results, save_run)
from inventory_sim.models import DailyResultRow, Product, SaleRecord

PEN = Product("P1", "Pen", "Stationery", 120, 250, 5)
RUN = dict(scenario="baseline", policy_name="fixed_quantity", policy_params='{"threshold": 3}',
           seed=2026, days=4, config_json="{}")


def columns(conn, table):
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def test_schema_creates_the_four_related_tables(tmp_path):
    with connect(tmp_path / "nested" / "inventory.sqlite") as conn:
        init_schema(conn)
        init_schema(conn)
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"products", "historical_sales", "simulation_runs", "daily_results"} <= tables


def test_runs_record_scenario_policy_parameters_seed_and_configuration(tmp_path):
    with connect(tmp_path / "inventory.sqlite") as conn:
        init_schema(conn)
        assert {"scenario", "policy_name", "policy_params", "seed", "days",
                "config_json"} <= columns(conn, "simulation_runs")


@pytest.fixture
def conn(tmp_path):
    with connect(tmp_path / "inventory.sqlite") as connection:
        init_schema(connection)
        yield connection


def count(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_importing_twice_does_not_duplicate_rows(conn):
    for _ in range(2):
        assert import_products(conn, [PEN]) == 1
        assert import_sales(conn, [SaleRecord(date(2026, 1, 1), "P1", 3)]) == 1
    assert count(conn, "products") == 1
    assert count(conn, "historical_sales") == 1


def test_a_conflicting_record_is_updated_from_the_file(conn):
    import_products(conn, [PEN])
    import_sales(conn, [SaleRecord(date(2026, 1, 1), "P1", 3)])
    import_products(conn, [dataclasses.replace(PEN, selling_price_cents=300)])
    import_sales(conn, [SaleRecord(date(2026, 1, 1), "P1", 7)])
    assert conn.execute("SELECT selling_price_cents FROM products").fetchone()[0] == 300
    assert conn.execute("SELECT units_sold FROM historical_sales").fetchone()[0] == 7


def test_importing_a_different_window_leaves_only_the_new_window(conn):
    import_products(conn, [PEN])
    import_sales(conn, [SaleRecord(date(2026, 1, 1), "P1", 3), SaleRecord(date(2026, 1, 2), "P1", 4)])
    import_sales(conn, [SaleRecord(date(2026, 1, 2), "P1", 5), SaleRecord(date(2026, 1, 3), "P1", 6)])
    assert conn.execute("SELECT sale_date, units_sold FROM historical_sales "
                        "ORDER BY sale_date").fetchall() == [("2026-01-02", 5), ("2026-01-03", 6)]


def test_a_sale_for_an_unknown_product_is_rejected_by_the_database(conn):
    with pytest.raises(sqlite3.IntegrityError):
        import_sales(conn, [SaleRecord(date(2026, 1, 1), "NOPE", 3)])


def test_each_saved_run_gets_its_own_id_and_a_creation_time(conn):
    first = save_run(conn, **RUN)
    second = save_run(conn, **RUN)
    assert second == first + 1
    row = conn.execute("SELECT created_at, scenario, policy_params, seed, config_json "
                       "FROM simulation_runs WHERE run_id = ?", (first,)).fetchone()
    assert row[0]
    assert row[1:] == ("baseline", '{"threshold": 3}', 2026, "{}")


def test_daily_results_are_stored_under_their_run(conn):
    import_products(conn, [PEN])
    run_id = save_run(conn, **RUN)
    row = DailyResultRow(1, "P1", 5, 0, 4, 4, 0, 1, 4, 1000, 480, 2, 100)
    save_daily_results(conn, run_id, [row])
    stored = conn.execute("SELECT * FROM daily_results").fetchone()
    assert stored == (run_id, *row)


def test_a_failed_transaction_leaves_no_rows(tmp_path):
    path = tmp_path / "inventory.sqlite"
    with connect(path) as connection:
        init_schema(connection)
    with pytest.raises(sqlite3.IntegrityError):
        with connect(path) as connection:
            import_products(connection, [PEN])
            import_sales(connection, [SaleRecord(date(2026, 1, 1), "NOPE", 3)])
    with connect(path) as connection:
        assert count(connection, "products") == 0
