from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

PRODUCT_COLUMNS = ("product_id", "name", "category", "purchase_cost",
                   "selling_price", "initial_stock")
SALES_COLUMNS = ("date", "product_id", "units_sold")
MIN_HISTORY_DAYS = 30


@dataclass(frozen=True)
class Product:
    """A row of products.csv, with money in integer cents."""

    product_id: str
    name: str
    category: str
    purchase_cost_cents: int
    selling_price_cents: int
    initial_stock: int

    @property
    def unit_margin_cents(self) -> int:
        """Selling price minus purchase cost."""
        return self.selling_price_cents - self.purchase_cost_cents


@dataclass(frozen=True)
class SaleRecord:
    """A row of historical_sales.csv."""

    sale_date: date
    product_id: str
    units_sold: int


def to_cents(text: str) -> int:
    """Convert a decimal money string such as "2.50" to integer cents."""
    return int((Decimal(text) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_cents(cents: int) -> str:
    """Format integer cents as a decimal money string such as "1832.50"."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100}.{cents % 100:02d}"


@dataclass(frozen=True)
class ValidationIssue:
    file: str
    row: int | None
    message: str


@dataclass
class ValidationResult:
    products: dict[str, Product] = field(default_factory=dict)
    sales: list[SaleRecord] = field(default_factory=list)
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.issues


def read_products(path: Path, result: ValidationResult) -> None:
    """Parse products.csv into result.products, recording any issues."""
    raise NotImplementedError("read_products")


def read_sales(path: Path, result: ValidationResult) -> None:
    """Parse historical_sales.csv into result.sales, recording any issues."""
    raise NotImplementedError("read_sales")


def check_completeness(result: ValidationResult) -> None:
    """Record an issue for every product without the full consecutive date window."""
    raise NotImplementedError("check_completeness")


def validate_inputs(products_path: Path, sales_path: Path) -> ValidationResult:
    """Run all input checks and return the combined result."""
    result = ValidationResult()
    read_products(products_path, result)
    read_sales(sales_path, result)
    check_completeness(result)
    return result


def write_validation_report(result: ValidationResult, path: Path) -> None:
    """Write validation_report.txt."""
    raise NotImplementedError("write_validation_report")
