import sqlite3

import numpy as np

from inventory_sim.models import (BestSellerRow, CategoryRevenueRow, Product, ProductSalesRow,
                                  RunSummaryRow, SaleRecord)


def units_and_revenue_by_product(conn: sqlite3.Connection) -> list[ProductSalesRow]:
    """Days, units sold, mean daily units, revenue and cost of goods sold per product."""
    rows = conn.execute(
        """
        SELECT p.product_id,
               COUNT(*),
               SUM(s.units_sold),
               AVG(s.units_sold),
               SUM(s.units_sold * p.selling_price_cents),
               SUM(s.units_sold * p.purchase_cost_cents)
        FROM products AS p
        JOIN historical_sales AS s ON s.product_id = p.product_id
        GROUP BY p.product_id
        ORDER BY p.product_id
        """
    )
    return [ProductSalesRow(*row) for row in rows]


def revenue_by_category(conn: sqlite3.Connection) -> list[CategoryRevenueRow]:
    """Revenue per category."""
    rows = conn.execute(
        """
        SELECT p.category, SUM(s.units_sold * p.selling_price_cents)
        FROM products AS p
        JOIN historical_sales AS s ON s.product_id = p.product_id
        GROUP BY p.category
        ORDER BY p.category
        """
    )
    return [CategoryRevenueRow(*row) for row in rows]


def best_sellers(conn: sqlite3.Connection, start: str, end: str,
                 limit: int = 5) -> list[BestSellerRow]:
    """Best-selling products between two ISO dates, inclusive; ties go to the lower product id."""
    rows = conn.execute(
        """
        SELECT p.product_id, p.name, SUM(s.units_sold) AS units
        FROM products AS p
        JOIN historical_sales AS s ON s.product_id = p.product_id
        WHERE s.sale_date BETWEEN ? AND ?
        GROUP BY p.product_id, p.name
        ORDER BY units DESC, p.product_id
        LIMIT ?
        """,
        (start, end, limit),
    )
    return [BestSellerRow(*row) for row in rows]


def stored_products(conn: sqlite3.Connection) -> list[Product]:
    """The stored products in product id order."""
    rows = conn.execute("SELECT product_id, name, category, purchase_cost_cents, "
                        "selling_price_cents, initial_stock FROM products ORDER BY product_id")
    return [Product(*row) for row in rows]


def history_matrix(conn: sqlite3.Connection) -> tuple[list[str], np.ndarray]:
    """Ascending product ids and units sold as a (history_days, products) array by date.

    The array is empty when the products have different numbers of stored rows.
    """
    product_ids = [row[0] for row in conn.execute(
        "SELECT product_id FROM products ORDER BY product_id")]
    columns = [[row[0] for row in conn.execute(
        "SELECT units_sold FROM historical_sales WHERE product_id = ? ORDER BY sale_date",
        (product_id,))] for product_id in product_ids]
    if len({len(column) for column in columns}) != 1:
        return product_ids, np.zeros((0, len(product_ids)), dtype=np.int64)
    return product_ids, np.array(columns, dtype=np.int64).T


def sales_matrix(product_ids: list[str], sales: list[SaleRecord]) -> np.ndarray:
    """Units sold as a (history_days, products) array by date, like history_matrix."""
    dates = sorted({sale.sale_date for sale in sales})
    matrix = np.zeros((len(dates), len(product_ids)), dtype=np.int64)
    for sale in sales:
        matrix[dates.index(sale.sale_date), product_ids.index(sale.product_id)] = sale.units_sold
    return matrix


def simulation_run_summary(conn: sqlite3.Connection) -> list[RunSummaryRow]:
    """One row per saved simulation run, with zero totals for a run without daily results."""
    rows = conn.execute(
        """
        SELECT r.run_id, r.scenario, r.policy_name, r.seed, r.days,
               COALESCE(SUM(d.units_sold), 0),
               COALESCE(SUM(d.lost_sales), 0),
               COALESCE(SUM(d.revenue_cents), 0),
               COALESCE(SUM(d.revenue_cents - d.cogs_cents - d.holding_cost_cents
                            - d.ordering_cost_cents), 0)
        FROM simulation_runs AS r
        LEFT JOIN daily_results AS d ON d.run_id = r.run_id
        GROUP BY r.run_id
        ORDER BY r.run_id
        """
    )
    return [RunSummaryRow(*row) for row in rows]
