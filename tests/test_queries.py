import csv
from datetime import date

import pytest

from inventory_sim.database import (connect, import_products, import_sales, init_schema,
                                    save_daily_results, save_run)
from inventory_sim.models import DailyResultRow, Product, SaleRecord
from inventory_sim.money import format_cents
from inventory_sim.queries import (best_sellers, history_matrix, revenue_by_category,
                                   simulation_run_summary, stored_products, stored_sales,
                                   units_and_revenue_by_product)
from inventory_sim.validation import validate_inputs

PRODUCTS = [
    Product("P1", "Pen", "Stationery", 30, 80, 10),
    Product("P2", "Mug", "Kitchen", 200, 500, 10),
    Product("P3", "Pad", "Stationery", 100, 250, 10),
]
SALES = [
    SaleRecord(date(2026, 1, 1), "P1", 5), SaleRecord(date(2026, 1, 1), "P2", 1),
    SaleRecord(date(2026, 1, 1), "P3", 0), SaleRecord(date(2026, 1, 2), "P1", 1),
    SaleRecord(date(2026, 1, 2), "P2", 2), SaleRecord(date(2026, 1, 2), "P3", 3),
]


@pytest.fixture
def conn(tmp_path):
    connection = connect(tmp_path / "inventory.sqlite")
    init_schema(connection)
    yield connection
    connection.close()


@pytest.fixture
def small(conn):
    import_products(conn, PRODUCTS)
    import_sales(conn, SALES)
    return conn


@pytest.fixture
def shipped(conn, repo):
    inputs = validate_inputs(repo / "data" / "products.csv", repo / "data" / "historical_sales.csv")
    import_products(conn, inputs.products.values())
    import_sales(conn, inputs.sales)
    return conn


def test_product_summary_of_a_hand_checked_example(small):
    assert units_and_revenue_by_product(small) == [
        ("P1", 2, 6, 3.0, 480, 180),
        ("P2", 2, 3, 1.5, 1500, 600),
        ("P3", 2, 3, 1.5, 750, 300),
    ]


def test_product_summary_matches_the_supplied_checks(shipped, repo):
    with (repo / "checks" / "expected_historical_by_product.csv").open(encoding="utf-8") as stream:
        expected = list(csv.DictReader(stream))
    rows = units_and_revenue_by_product(shipped)
    assert len(rows) == len(expected) == 8
    for row, check in zip(rows, expected):
        assert row.product_id == check["product_id"]
        assert (row.days, row.units_sold) == (int(check["days"]), int(check["units_sold"]))
        assert row.mean_daily_units == pytest.approx(float(check["mean_daily_units"]), abs=1e-8)
        assert format_cents(row.revenue_cents) == check["revenue"]
        assert format_cents(row.cogs_cents) == check["cost_of_goods_sold"]
        assert format_cents(row.revenue_cents - row.cogs_cents) == check["gross_profit"]


def test_category_revenue_joins_products_to_sales(small):
    assert revenue_by_category(small) == [("Kitchen", 1500), ("Stationery", 1230)]


def test_best_sellers_are_ranked_with_ties_going_to_the_lower_id(small):
    assert best_sellers(small, "2026-01-01", "2026-01-02") == [
        ("P1", "Pen", 6), ("P2", "Mug", 3), ("P3", "Pad", 3)]


def test_best_sellers_use_only_the_requested_dates_and_limit(small):
    assert best_sellers(small, "2026-01-02", "2026-01-02", limit=2) == [
        ("P3", "Pad", 3), ("P2", "Mug", 2)]
    assert best_sellers(small, "2027-01-01", "2027-12-31") == []


def test_history_matrix_has_one_row_per_day_and_one_column_per_product(small):
    product_ids, units = history_matrix(small)
    assert product_ids == ["P1", "P2", "P3"]
    assert units.tolist() == [[5, 1, 0], [1, 2, 3]]


def test_history_matrix_of_the_shipped_data(shipped):
    product_ids, units = history_matrix(shipped)
    assert product_ids == sorted(product_ids)
    assert units.shape == (90, 8)
    assert units[:, 0].sum() == 733


def test_history_matrix_of_uneven_products_is_empty(small):
    import_products(small, [Product("P4", "Cup", "Kitchen", 50, 150, 5)])
    _, units = history_matrix(small)
    assert units.shape == (0, 4)


def test_stored_sales_are_returned_by_date_then_product(conn):
    import_products(conn, PRODUCTS)
    import_sales(conn, SALES[::-1])
    assert stored_sales(conn) == SALES


def test_stored_products_are_returned_in_id_order(conn):
    import_products(conn, PRODUCTS[::-1])
    assert stored_products(conn) == PRODUCTS


def test_history_matrix_of_an_empty_database_has_no_rows(conn):
    product_ids, units = history_matrix(conn)
    assert product_ids == []
    assert len(units) == 0


def test_run_summary_totals_each_run_and_keeps_runs_without_results(small):
    run = dict(policy_name="fixed_quantity", policy_params="{}", seed=7, days=2, config_json="{}")
    first = save_run(small, scenario="baseline", **run)
    second = save_run(small, scenario="evaluation_01", **run)
    save_daily_results(small, first, [
        DailyResultRow(1, "P1", 10, 0, 5, 5, 0, 5, 0, 400, 150, 10, 0),
        DailyResultRow(2, "P1", 5, 0, 7, 5, 2, 0, 4, 400, 150, 0, 100),
    ])
    assert simulation_run_summary(small) == [
        (first, "baseline", "fixed_quantity", 7, 2, 10, 2, 800, 800 - 300 - 10 - 100),
        (second, "evaluation_01", "fixed_quantity", 7, 2, 0, 0, 0, 0),
    ]
