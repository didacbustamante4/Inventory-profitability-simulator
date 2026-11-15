import sqlite3

import numpy as np

from inventory_sim.models import BestSellerRow, CategoryRevenueRow, ProductSalesRow, RunSummaryRow


def units_and_revenue_by_product(conn: sqlite3.Connection) -> list[ProductSalesRow]:
    """Units sold and revenue per product."""
    raise NotImplementedError("units_and_revenue_by_product")


def revenue_by_category(conn: sqlite3.Connection) -> list[CategoryRevenueRow]:
    """Revenue per category."""
    raise NotImplementedError("revenue_by_category")


def best_sellers(conn: sqlite3.Connection, start: str, end: str,
                 limit: int = 5) -> list[BestSellerRow]:
    """Best-selling products between two ISO dates, inclusive."""
    raise NotImplementedError("best_sellers")


def history_matrix(conn: sqlite3.Connection) -> tuple[list[str], np.ndarray]:
    """Ascending product ids and units sold as a (history_days, products) array by date."""
    raise NotImplementedError("history_matrix")


def simulation_run_summary(conn: sqlite3.Connection) -> list[RunSummaryRow]:
    """One row per saved simulation run."""
    raise NotImplementedError("simulation_run_summary")
