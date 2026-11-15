from dataclasses import dataclass
from datetime import date

MAX_UNITS = 1_000_000
SHOP_KEY = "SHOP"


@dataclass(frozen=True)
class Product:
    """A row of products.csv, with money in integer cents."""

    product_id: str
    name: str
    category: str
    purchase_cost_cents: int
    selling_price_cents: int
    initial_stock: int


@dataclass(frozen=True)
class SaleRecord:
    """A row of historical_sales.csv."""

    sale_date: date
    product_id: str
    units_sold: int
