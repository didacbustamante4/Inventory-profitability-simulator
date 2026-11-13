from __future__ import annotations

import csv
import os
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from inventory_sim.money import format_cents, to_cents

PRODUCT_COLUMNS = ("product_id", "name", "category", "purchase_cost",
                   "selling_price", "initial_stock")
SALES_COLUMNS = ("date", "product_id", "units_sold")
MIN_HISTORY_DAYS = 30
MAX_QUANTITY = 1_000_000
MAX_MONEY_CENTS = 100_000_000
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
    seen_pairs: set[tuple[date, str]] = field(default_factory=set)
    products_path: Path | None = None
    sales_path: Path | None = None
    sales_checked: bool = False

    @property
    def ok(self) -> bool:
        return not self.issues


def _shown(text: str) -> str:
    return repr(text if len(text) <= 30 else text[:30] + "...")


def _quantity(text: str, column: str) -> int:
    if re.fullmatch(r"[0-9]+", text) is None:
        raise ValueError(f"{column}: {_shown(text)} must be a non-negative integer")
    if len(text.lstrip("0")) > 7 or int(text) > MAX_QUANTITY:
        raise ValueError(f"{column}: {_shown(text)} must be at most {MAX_QUANTITY}")
    return int(text)


def _positive_money_cents(text: str, column: str) -> int:
    if re.fullmatch(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", text) is None:
        raise ValueError(f"{column}: {_shown(text)} must be a positive decimal amount")
    whole_digits = len(text.split(".")[0].lstrip("0"))
    if whole_digits > 7 or to_cents(text) > MAX_MONEY_CENTS:
        raise ValueError(f"{column}: {_shown(text)} must be at most {format_cents(MAX_MONEY_CENTS)}")
    cents = to_cents(text)
    if cents == 0:
        raise ValueError(f"{column}: {_shown(text)} must be at least 0.01 after rounding")
    return cents


def _read_rows(path: Path, required: tuple[str, ...], result: ValidationResult,
               noun: str, empty_message: str) -> Iterator[tuple[int, dict[str, str]]]:
    """Yield (line, stripped required values) for each well-formed row, recording issues."""
    reader = None

    def issue(row: int | None, message: str) -> None:
        result.issues.append(ValidationIssue(str(path), row, message))

    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            columns = [column.strip() for column in (reader.fieldnames or [])]
            if not columns:
                issue(1, "Missing CSV header")
                return
            if any(not column for column in columns) or len(columns) != len(set(columns)):
                issue(1, "Column names must be non-empty and unique")
                return
            missing = [column for column in required if column not in columns]
            if missing:
                issue(1, f"Missing required columns: {', '.join(missing)}")
                return
            reader.fieldnames = columns

            row_count = 0
            for row in reader:
                row_count += 1
                if None in row or any(row[column] is None for column in columns):
                    issue(reader.line_num, "Row has a different number of fields from the header")
                    continue
                yield reader.line_num, {column: row[column].strip() for column in required}

            if row_count == 0:
                issue(2, empty_message)
    except OSError as exc:
        issue(None, f"Cannot read {noun}: {exc}")
    except UnicodeDecodeError:
        issue(None, f"{noun.capitalize()} must be UTF-8 text")
    except csv.Error as exc:
        issue(reader.line_num if reader is not None else None, f"Malformed CSV: {exc}")


def _missing_values(values: dict[str, str]) -> str | None:
    empty = [column for column, value in values.items() if not value]
    return f"Missing required values: {', '.join(empty)}" if empty else None


def read_products(path: Path, result: ValidationResult) -> None:
    """Parse products.csv into result.products, recording any issues."""
    path = Path(path)
    result.products_path = path
    seen_ids = set(result.products)

    def issue(row: int, message: str) -> None:
        result.issues.append(ValidationIssue(str(path), row, message))

    rows = _read_rows(path, PRODUCT_COLUMNS, result, "catalogue",
                      "Catalogue must contain at least one product")
    for line, values in rows:
        product_id = values["product_id"]
        if product_id:
            if product_id in seen_ids:
                issue(line, f"Duplicate product_id: {product_id!r}")
                continue
            seen_ids.add(product_id)

        if message := _missing_values(values):
            issue(line, message)
            continue

        if product_id == SHOP_KEY:
            issue(line, f"product_id {SHOP_KEY!r} is reserved for the whole-shop totals")
            continue

        try:
            stock = _quantity(values["initial_stock"], "initial_stock")
            purchase_cost = _positive_money_cents(values["purchase_cost"], "purchase_cost")
            selling_price = _positive_money_cents(values["selling_price"], "selling_price")
        except ValueError as exc:
            issue(line, str(exc))
            continue

        result.products[product_id] = Product(
            product_id=product_id,
            name=values["name"],
            category=values["category"],
            purchase_cost_cents=purchase_cost,
            selling_price_cents=selling_price,
            initial_stock=stock,
        )


def read_sales(path: Path, result: ValidationResult) -> None:
    """Parse historical_sales.csv into result.sales, recording any issues."""
    path = Path(path)
    result.sales_path = path
    result.sales_checked = True
    seen_pairs = result.seen_pairs
    seen_pairs.update((sale.sale_date, sale.product_id) for sale in result.sales)

    def issue(row: int, message: str) -> None:
        result.issues.append(ValidationIssue(str(path), row, message))

    rows = _read_rows(path, SALES_COLUMNS, result, "sales history",
                      "Sales history must contain daily records")
    for line, values in rows:
        if message := _missing_values(values):
            issue(line, message)
            continue

        date_text = values["date"]
        try:
            if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", date_text) is None:
                raise ValueError
            sale_date = date.fromisoformat(date_text)
        except ValueError:
            issue(line, f"date: {date_text!r} must be a valid YYYY-MM-DD date")
            continue

        product_id = values["product_id"]
        pair = (sale_date, product_id)
        if pair in seen_pairs:
            issue(line, f"Duplicate product-date pair: {product_id!r}, {date_text}")
            continue
        seen_pairs.add(pair)
        if product_id not in result.products:
            issue(line, f"Unknown product_id: {product_id!r}")
            continue

        try:
            quantity = _quantity(values["units_sold"], "units_sold")
        except ValueError as exc:
            issue(line, str(exc))
            continue

        result.sales.append(SaleRecord(sale_date, product_id, quantity))


def check_completeness(result: ValidationResult) -> None:
    """Record an issue for every product without the full consecutive date window."""
    if not result.products:
        return

    source = str(result.sales_path) if result.sales_path is not None else "historical_sales.csv"
    dates_by_product: dict[str, set[date]] = {pid: set() for pid in result.products}
    pairs = result.seen_pairs | {(sale.sale_date, sale.product_id) for sale in result.sales}
    for sale_date, product_id in pairs:
        if product_id in dates_by_product:
            dates_by_product[product_id].add(sale_date)

    all_dates = {day for dates in dates_by_product.values() for day in dates}
    if not all_dates:
        result.issues.append(ValidationIssue(source, None, "No valid historical daily records"))
        return

    start = min(all_dates)
    end = max(all_dates)
    days = (end - start).days + 1
    if days < MIN_HISTORY_DAYS:
        result.issues.append(ValidationIssue(
            source, None,
            f"History must span at least {MIN_HISTORY_DAYS} consecutive days; "
            f"observed window {start} to {end} contains {days} days",
        ))

    for product_id in sorted(dates_by_product):
        present = dates_by_product[product_id]
        missing_count = days - len(present)
        if missing_count == 0:
            continue

        # Keep the report readable even when a whole product history is missing.
        examples = []
        for offset in range(days):
            day = start + timedelta(days=offset)
            if day not in present:
                examples.append(day.isoformat())
                if len(examples) == 5:
                    break
        more = " ..." if missing_count > len(examples) else ""
        result.issues.append(ValidationIssue(
            source, None,
            f"Incomplete history for {product_id!r}: {missing_count} missing "
            f"product-date row(s) in {start} to {end}; missing dates: "
            f"{', '.join(examples)}{more}. Zero sales require an explicit row",
        ))


def validate_inputs(products_path: Path, sales_path: Path) -> ValidationResult:
    """Validate inputs; callers may import or simulate only when result.ok is true.

    An invalid catalogue stops the checks before sales are read, because product
    references cannot be checked reliably against an invalid catalogue.
    """
    result = ValidationResult(
        products_path=Path(products_path), sales_path=Path(sales_path)
    )
    read_products(products_path, result)
    if not result.ok:
        return result
    read_sales(sales_path, result)
    check_completeness(result)
    return result


def check_extension(result: ValidationResult, config_path: Path, extension: str,
                    params: dict) -> None:
    """Record issues where the selected extension's settings do not fit the catalogue."""
    message = None
    if extension == "promotion":
        unknown = sorted(set(params["product_ids"]) - set(result.products))
        if unknown:
            message = f"promotion.product_ids are not in the catalogue: {', '.join(unknown)}"
    elif extension == "storage":
        stock = sum(product.initial_stock for product in result.products.values())
        if stock > params["capacity_units"]:
            message = (f"storage.capacity_units {params['capacity_units']} is below "
                       f"the total initial stock {stock}")
    if message:
        result.issues.append(ValidationIssue(str(config_path), None, message))


def _display_path(path: str | Path, base: Path | None) -> str:
    if base is None:
        return str(path)
    try:
        return Path(os.path.relpath(path, base)).as_posix()
    except ValueError:
        return str(path)


def write_validation_report(result: ValidationResult, path: Path,
                            relative_to: Path | None = None) -> None:
    """Write validation_report.txt, showing input paths relative to relative_to if given."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write("INPUT VALIDATION REPORT\n")
        stream.write(f"Status: {'PASS' if result.ok else 'FAIL'}\n")
        if result.products_path is not None:
            stream.write(f"Products file: {_display_path(result.products_path, relative_to)}\n")
        if result.sales_path is not None:
            stream.write(f"Sales file: {_display_path(result.sales_path, relative_to)}\n")
        stream.write(f"Valid product rows parsed: {len(result.products)}\n")
        if result.sales_checked:
            stream.write(f"Valid sales rows parsed: {len(result.sales)}\n")
        else:
            stream.write("Sales file not checked because the catalogue is invalid\n")
        stream.write(f"Issues: {len(result.issues)}\n\n")
        if result.ok:
            stream.write("All input checks passed.\n")
        else:
            stream.write("Validation failed. Do not import or simulate these inputs.\n")
            for item in result.issues:
                location = _display_path(item.file, relative_to)
                if item.row is not None:
                    location += f", row {item.row}"
                stream.write(f"- {location}: {item.message}\n")
