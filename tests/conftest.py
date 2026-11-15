import csv
import sqlite3
from pathlib import Path

import numpy as np
import pytest

from inventory_sim.database import import_products, init_schema
from inventory_sim.demand import estimate_daily_means
from inventory_sim.validation import validate_inputs

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def repo() -> Path:
    return REPO


def write_csv(path: Path, rows, header) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def historical_units(repo: Path) -> tuple[list[str], np.ndarray]:
    result = validate_inputs(repo / "data" / "products.csv", repo / "data" / "historical_sales.csv")
    product_ids = sorted(result.products)
    dates = sorted({sale.sale_date for sale in result.sales})
    units = np.zeros((len(dates), len(product_ids)), dtype=np.int64)
    for sale in result.sales:
        units[dates.index(sale.sale_date), product_ids.index(sale.product_id)] = sale.units_sold
    return product_ids, units


@pytest.fixture
def catalogue_and_means(repo):
    result = validate_inputs(repo / "data" / "products.csv", repo / "data" / "historical_sales.csv")
    products = [result.products[product_id] for product_id in sorted(result.products)]
    _, units = historical_units(repo)
    return products, estimate_daily_means(units)


def phase3_ready() -> bool:
    conn = sqlite3.connect(":memory:")
    try:
        init_schema(conn)
        import_products(conn, [])
    except NotImplementedError:
        return False
    finally:
        conn.close()
    return True
