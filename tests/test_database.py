from __future__ import annotations

from inventory_sim.database import connect, init_schema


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
        assert {"scenario", "policy_name", "policy_params", "run_index", "seed", "days",
                "config_json"} <= columns(conn, "simulation_runs")
