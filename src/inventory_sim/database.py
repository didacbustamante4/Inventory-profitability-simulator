import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from importlib import resources
from pathlib import Path

from inventory_sim.models import DailyResultRow, Product, SaleRecord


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
    """Insert products, updating rows with the same product_id, and return the rows stored."""
    rows = [(p.product_id, p.name, p.category, p.purchase_cost_cents, p.selling_price_cents,
             p.initial_stock) for p in products]
    conn.executemany(
        """
        INSERT INTO products (product_id, name, category, purchase_cost_cents,
                              selling_price_cents, initial_stock)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT (product_id) DO UPDATE SET
            name = excluded.name,
            category = excluded.category,
            purchase_cost_cents = excluded.purchase_cost_cents,
            selling_price_cents = excluded.selling_price_cents,
            initial_stock = excluded.initial_stock
        """,
        rows,
    )
    return len(rows)


def import_sales(conn: sqlite3.Connection, sales: Iterable[SaleRecord]) -> int:
    """Make the stored sales equal the given sales and return how many there are."""
    rows = [(s.sale_date.isoformat(), s.product_id, s.units_sold) for s in sales]
    conn.executemany(
        """
        INSERT INTO historical_sales (sale_date, product_id, units_sold)
        VALUES (?, ?, ?)
        ON CONFLICT (sale_date, product_id) DO UPDATE SET units_sold = excluded.units_sold
        """,
        rows,
    )
    kept = {(sale_date, product_id) for sale_date, product_id, _ in rows}
    stored = conn.execute("SELECT sale_date, product_id FROM historical_sales").fetchall()
    conn.executemany("DELETE FROM historical_sales WHERE sale_date = ? AND product_id = ?",
                     [key for key in stored if key not in kept])
    return len(rows)


def save_run(conn: sqlite3.Connection, *, scenario: str, policy_name: str, policy_params: str,
             seed: int, days: int, config_json: str) -> int:
    """Insert a simulation_runs row and return its run_id."""
    cursor = conn.execute(
        """
        INSERT INTO simulation_runs (created_at, scenario, policy_name, policy_params, seed,
                                     days, config_json)
        VALUES (datetime('now'), ?, ?, ?, ?, ?, ?)
        """,
        (scenario, policy_name, policy_params, seed, days, config_json),
    )
    return cursor.lastrowid


def save_daily_results(conn: sqlite3.Connection, run_id: int, rows: Iterable[DailyResultRow]) -> None:
    """Insert the daily_results rows of one run."""
    conn.executemany(
        """
        INSERT INTO daily_results (run_id, day, product_id, opening_stock, arrivals, demand,
                                   units_sold, lost_sales, closing_stock, order_quantity,
                                   revenue_cents, cogs_cents, holding_cost_cents,
                                   ordering_cost_cents)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [(run_id, *row) for row in rows],
    )
