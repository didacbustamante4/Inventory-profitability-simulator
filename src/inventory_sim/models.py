from dataclasses import dataclass
from datetime import date
from typing import NamedTuple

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


class DailyResultRow(NamedTuple):
    """A row of daily_results for one day and product, without its run_id."""

    day: int
    product_id: str
    opening_stock: int
    arrivals: int
    demand: int
    units_sold: int
    lost_sales: int
    closing_stock: int
    order_quantity: int
    revenue_cents: int
    cogs_cents: int
    holding_cost_cents: int
    ordering_cost_cents: int


class ProductSalesRow(NamedTuple):
    """Historical units sold and revenue of one product."""

    product_id: str
    days: int
    units_sold: int
    mean_daily_units: float
    revenue_cents: int
    cogs_cents: int


class CategoryRevenueRow(NamedTuple):
    """Historical revenue of one category."""

    category: str
    revenue_cents: int


class BestSellerRow(NamedTuple):
    """Units sold of one product in a date range."""

    product_id: str
    name: str
    units_sold: int


class RunSummaryRow(NamedTuple):
    """One saved simulation run with its headline totals."""

    run_id: int
    scenario: str
    policy_name: str
    seed: int
    days: int
    units_sold: int
    lost_sales: int
    revenue_cents: int
    operating_result_cents: int
