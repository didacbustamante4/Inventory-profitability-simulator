from __future__ import annotations

from dataclasses import dataclass
from datetime import date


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
