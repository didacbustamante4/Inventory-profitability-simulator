import csv
import re
from collections import namedtuple
from datetime import date, timedelta
from pathlib import Path

from inventory_sim.models import MAX_UNITS, SHOP_KEY, Product, SaleRecord
from inventory_sim.money import MAX_MONEY_CENTS, format_cents, to_cents

PRODUCT_COLUMNS = ("product_id", "name", "category", "purchase_cost",
                   "selling_price", "initial_stock")
SALES_COLUMNS = ("date", "product_id", "units_sold")
MIN_HISTORY_DAYS = 30

# One problem found in an input file; row is None when the row is not known.
ValidationIssue = namedtuple("ValidationIssue", ["file", "row", "message"])


class ValidationResult:
    """The parsed inputs and every issue found while validating them."""

    def __init__(self, products_path: Path | None = None,
                 sales_path: Path | None = None) -> None:
        self.products = {}          # product_id -> Product
        self.sales = []             # list of SaleRecord
        self.issues = []            # list of ValidationIssue
        self.products_path = products_path
        self.sales_path = sales_path
        self.sales_checked = False

    def ok(self) -> bool:
        """Whether no issue was found."""
        return len(self.issues) == 0

    def add_issue(self, file: str | Path, row: int | None, message: str) -> None:
        """Record an issue."""
        self.issues.append(ValidationIssue(str(file), row, message))


def parse_iso_date(text: str) -> date:
    """Parse a strict YYYY-MM-DD date, raising ValueError for anything else."""
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text) is None:
        raise ValueError(text)
    return date.fromisoformat(text)


def _shown(text: str) -> str:
    if len(text) > 30:
        text = text[:30] + "..."
    return repr(text)


def _quantity(text: str, column: str) -> int:
    if re.fullmatch(r"[0-9]+", text) is None:
        raise ValueError(f"{column}: {_shown(text)} must be a non-negative integer")
    digits = text.lstrip("0") or "0"
    # The digit count is checked first so that int() never sees a huge string.
    if len(digits) > 7 or int(digits) > MAX_UNITS:
        raise ValueError(f"{column}: {_shown(text)} must be at most {MAX_UNITS}")
    return int(digits)


def _positive_money_cents(text: str, column: str) -> int:
    if re.fullmatch(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", text) is None:
        raise ValueError(f"{column}: {_shown(text)} must be a positive decimal amount")
    # The whole-digit count is checked first so that to_cents() never sees a huge string.
    whole_digits = len(text.split(".")[0].lstrip("0"))
    if whole_digits > 7:
        cents = MAX_MONEY_CENTS + 1
    else:
        cents = to_cents(text)
    if cents > MAX_MONEY_CENTS:
        raise ValueError(f"{column}: {_shown(text)} must be at most {format_cents(MAX_MONEY_CENTS)}")
    if cents == 0:
        raise ValueError(f"{column}: {_shown(text)} must be at least 0.01 after rounding")
    return cents


def _read_rows(path: Path, required: tuple[str, ...], noun: str,
               empty_message: str) -> tuple[list, tuple | None]:
    """Read a CSV file and return (rows, problem).

    rows is a list of (line number, values), where values maps each required column to its
    stripped text, or is None when the row has a different number of fields from the header.
    problem is None, or the (row, message) of a problem with the file as a whole. The rows
    read before the problem are still returned.
    """
    rows = []
    reader = None
    try:
        with open(path, encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            columns = [column.strip() for column in (reader.fieldnames or [])]
            if not columns:
                return rows, (1, "Missing CSV header")
            if "" in columns or len(columns) != len(set(columns)):
                return rows, (1, "Column names must be non-empty and unique")
            missing = [column for column in required if column not in columns]
            if missing:
                return rows, (1, f"Missing required columns: {', '.join(missing)}")
            reader.fieldnames = columns

            for row in reader:
                # DictReader stores extra fields under the key None and fills missing
                # fields with the value None.
                if None in row or None in row.values():
                    rows.append((reader.line_num, None))
                else:
                    values = {column: row[column].strip() for column in required}
                    rows.append((reader.line_num, values))
    except OSError as exc:
        return rows, (None, f"Cannot read {noun}: {exc}")
    except UnicodeDecodeError:
        return rows, (None, f"{noun.capitalize()} must be UTF-8 text")
    except csv.Error as exc:
        line = None
        if reader is not None:
            line = reader.line_num
        return rows, (line, f"Malformed CSV: {exc}")
    if not rows:
        return rows, (2, empty_message)
    return rows, None


WRONG_FIELD_COUNT = "Row has a different number of fields from the header"


def _missing_values(values: dict[str, str]) -> str | None:
    empty = [column for column, value in values.items() if not value]
    if empty:
        return f"Missing required values: {', '.join(empty)}"
    return None


def read_products(path: Path, result: ValidationResult) -> None:
    """Parse products.csv into result.products, recording any issues."""
    seen_ids = set()
    rows, problem = _read_rows(path, PRODUCT_COLUMNS, "catalogue",
                               "Catalogue must contain at least one product")
    for line, values in rows:
        if values is None:
            result.add_issue(path, line, WRONG_FIELD_COUNT)
            continue

        product_id = values["product_id"]
        if product_id:
            if product_id in seen_ids:
                result.add_issue(path, line, f"Duplicate product_id: {product_id!r}")
                continue
            seen_ids.add(product_id)

        message = _missing_values(values)
        if message is not None:
            result.add_issue(path, line, message)
            continue

        if product_id == SHOP_KEY:
            result.add_issue(path, line, f"product_id {SHOP_KEY!r} is reserved for the whole-shop totals")
            continue

        try:
            stock = _quantity(values["initial_stock"], "initial_stock")
            purchase_cost = _positive_money_cents(values["purchase_cost"], "purchase_cost")
            selling_price = _positive_money_cents(values["selling_price"], "selling_price")
        except ValueError as exc:
            result.add_issue(path, line, str(exc))
            continue

        result.products[product_id] = Product(
            product_id=product_id,
            name=values["name"],
            category=values["category"],
            purchase_cost_cents=purchase_cost,
            selling_price_cents=selling_price,
            initial_stock=stock,
        )
    if problem is not None:
        result.add_issue(path, problem[0], problem[1])


def read_sales(path: Path, result: ValidationResult) -> set[tuple[date, str]]:
    """Parse historical_sales.csv into result.sales and return every (date, product_id) seen."""
    seen_pairs = set()
    rows, problem = _read_rows(path, SALES_COLUMNS, "sales history",
                               "Sales history must contain daily records")
    for line, values in rows:
        if values is None:
            result.add_issue(path, line, WRONG_FIELD_COUNT)
            continue

        message = _missing_values(values)
        if message is not None:
            result.add_issue(path, line, message)
            continue

        date_text = values["date"]
        try:
            sale_date = parse_iso_date(date_text)
        except ValueError:
            result.add_issue(path, line, f"date: {date_text!r} must be a valid YYYY-MM-DD date")
            continue

        product_id = values["product_id"]
        pair = (sale_date, product_id)
        if pair in seen_pairs:
            result.add_issue(path, line, f"Duplicate product-date pair: {product_id!r}, {date_text}")
            continue
        seen_pairs.add(pair)
        if product_id not in result.products:
            result.add_issue(path, line, f"Unknown product_id: {product_id!r}")
            continue

        try:
            quantity = _quantity(values["units_sold"], "units_sold")
        except ValueError as exc:
            result.add_issue(path, line, str(exc))
            continue

        result.sales.append(SaleRecord(sale_date, product_id, quantity))
    if problem is not None:
        result.add_issue(path, problem[0], problem[1])
    return seen_pairs


def check_completeness(result: ValidationResult, seen_pairs: set[tuple[date, str]]) -> None:
    """Record an issue for every product without the full consecutive date window."""
    source = str(result.sales_path)
    dates_by_product = {product_id: set() for product_id in result.products}
    for sale_date, product_id in seen_pairs:
        if product_id in dates_by_product:
            dates_by_product[product_id].add(sale_date)

    all_dates = {day for dates in dates_by_product.values() for day in dates}
    if not all_dates:
        result.add_issue(source, None, "No valid historical daily records")
        return

    start = min(all_dates)
    end = max(all_dates)
    days = (end - start).days + 1
    if days < MIN_HISTORY_DAYS:
        result.add_issue(
            source, None,
            f"History must span at least {MIN_HISTORY_DAYS} consecutive days; "
            f"observed window {start} to {end} contains {days} days",
        )

    for product_id in sorted(dates_by_product):
        present = dates_by_product[product_id]
        if len(present) == days:
            continue

        window = [start + timedelta(days=offset) for offset in range(days)]
        missing = [day.isoformat() for day in window if day not in present]
        examples = missing[:5]
        more = ""
        if len(missing) > len(examples):
            more = " ..."
        result.add_issue(
            source, None,
            f"Incomplete history for {product_id!r}: {len(missing)} missing "
            f"product-date row(s) in {start} to {end}; missing dates: "
            f"{', '.join(examples)}{more}. Zero sales require an explicit row",
        )


def validate_inputs(products_path: Path, sales_path: Path) -> ValidationResult:
    """Validate both input files; an invalid catalogue stops the checks before sales are read."""
    result = ValidationResult(products_path=products_path, sales_path=sales_path)
    read_products(products_path, result)
    if not result.ok():
        return result
    result.sales_checked = True
    seen_pairs = read_sales(sales_path, result)
    check_completeness(result, seen_pairs)
    return result
