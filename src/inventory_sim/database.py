from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from importlib import resources
from pathlib import Path

from inventory_sim.validation import Product, SaleRecord


@contextmanager
def connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Open a connection that commits on success, rolls back on error and always closes."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_schema(conn: sqlite3.Connection) -> None:
    """Create all tables from schema.sql."""
    conn.executescript(resources.files("inventory_sim").joinpath("schema.sql").read_text("utf-8"))


def import_products(conn: sqlite3.Connection, products: Iterable[Product]) -> int:
    """Insert products, replacing rows with the same product_id, and return the rows stored."""
    raise NotImplementedError("import_products")


def import_sales(conn: sqlite3.Connection, sales: Iterable[SaleRecord]) -> int:
    """Insert sales, replacing rows with the same date and product, and return the rows stored."""
    raise NotImplementedError("import_sales")


def save_run(conn: sqlite3.Connection, *, scenario: str, policy_name: str, policy_params: str,
             seed: int, days: int, config_json: str, run_index: int = 0) -> int:
    """Insert a simulation_runs row and return its run_id."""
    raise NotImplementedError("save_run")


def save_daily_results(conn: sqlite3.Connection, run_id: int, rows: Iterable[tuple]) -> None:
    """Insert the daily_results rows of one run."""
    raise NotImplementedError("save_daily_results")
