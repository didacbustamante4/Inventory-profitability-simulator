from __future__ import annotations

import csv
from datetime import date, timedelta

import pytest

from inventory_sim.validation import (
    SALES_COLUMNS,
    ValidationResult,
    check_extension,
    read_products,
    read_sales,
    validate_inputs,
    write_validation_report,
)

PRODUCT_IDS = [f"P{i:03}" for i in range(1, 9)]


@pytest.fixture
def products(repo):
    return repo / "data" / "products.csv"


@pytest.fixture
def sales(tmp_path):
    return tmp_path / "sales.csv"


def write_sales(path, rows, header=SALES_COLUMNS):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def full_rows(days=30, product_ids=PRODUCT_IDS):
    start = date(2026, 1, 1)
    return [
        [(start + timedelta(days=day)).isoformat(), pid, "0"]
        for day in range(days) for pid in product_ids
    ]


def read_rows(products, sales, rows, header=SALES_COLUMNS) -> ValidationResult:
    write_sales(sales, rows, header)
    result = ValidationResult()
    read_products(products, result)
    assert result.ok, result.issues
    read_sales(sales, result)
    return result


def test_complete_supplied_inputs(repo, products):
    result = validate_inputs(products, repo / "data" / "historical_sales.csv")
    assert result.ok, result.issues
    assert len(result.products) == 8
    assert len(result.sales) == 720
    assert result.sales[0].sale_date == date(2026, 1, 1)
    assert result.sales[0].units_sold == 9


@pytest.mark.parametrize("filename, expected_message", [
    ("sales_negative_quantity.csv", "units_sold"),
    ("sales_unknown_product.csv", "Unknown product_id"),
    ("sales_duplicate_pair.csv", "Duplicate product-date pair"),
    ("sales_missing_day.csv", "Incomplete history"),
])
def test_each_supplied_invalid_sales_file_fails(repo, products, filename, expected_message):
    path = repo / "validation" / filename
    result = validate_inputs(products, path)
    assert not result.ok
    assert any(expected_message in i.message for i in result.issues)
    assert all(i.file == str(path) for i in result.issues)


def test_negative_quantity_is_located_at_row_two(repo, products):
    result = validate_inputs(products, repo / "validation" / "sales_negative_quantity.csv")
    assert any(i.row == 2 and "units_sold" in i.message for i in result.issues)


def test_rejected_row_is_not_also_reported_as_missing(repo, products):
    result = validate_inputs(products, repo / "validation" / "sales_negative_quantity.csv")
    assert len(result.issues) == 1
    assert len(result.sales) == 719


def test_duplicate_row_does_not_inflate_parsed_sales(repo, products):
    result = validate_inputs(products, repo / "validation" / "sales_duplicate_pair.csv")
    assert not result.ok
    assert len(result.sales) == 720
    assert any(i.row == 722 for i in result.issues)


def test_invalid_catalogue_stops_before_sales_checks(repo, sales):
    result = validate_inputs(repo / "validation" / "products_zero_cost.csv", sales)
    assert not result.ok
    assert result.sales == []
    assert len(result.issues) == 1
    assert "purchase_cost" in result.issues[0].message


def test_zero_sales_on_every_day_are_valid(products, sales):
    write_sales(sales, full_rows())
    result = validate_inputs(products, sales)
    assert result.ok, result.issues
    assert len(result.sales) == 240
    assert sum(s.units_sold for s in result.sales) == 0


def test_twenty_nine_days_are_rejected(products, sales):
    write_sales(sales, full_rows(days=29))
    result = validate_inputs(products, sales)
    assert not result.ok
    assert any("at least 30" in i.message for i in result.issues)


def test_a_day_missing_for_every_product_is_detected(products, sales):
    write_sales(sales, [row for row in full_rows() if row[0] != "2026-01-15"])
    result = validate_inputs(products, sales)
    assert not result.ok
    incomplete = [i for i in result.issues if "Incomplete history" in i.message]
    assert len(incomplete) == 8
    assert all("2026-01-15" in i.message for i in incomplete)


def test_thirty_days_each_in_different_windows_are_rejected(products, sales):
    rows = full_rows()
    for row in rows:
        if row[1] == "P001":
            row[0] = (date.fromisoformat(row[0]) + timedelta(days=1)).isoformat()
    write_sales(sales, rows)
    result = validate_inputs(products, sales)
    assert not result.ok
    assert any("Incomplete history" in i.message for i in result.issues)


def test_product_with_no_history_is_detected(products, sales):
    write_sales(sales, full_rows(product_ids=PRODUCT_IDS[:-1]))
    result = validate_inputs(products, sales)
    assert not result.ok
    assert any("'P008'" in i.message and "30 missing" in i.message for i in result.issues)


@pytest.mark.parametrize("value", ["20260101", "2026-W01-1", "01/01/2026", "2026-02-29",
                                   "2026-13-01"])
def test_dates_require_the_exact_iso_calendar_format(products, sales, value):
    result = read_rows(products, sales, [[value, "P001", "3"]])
    assert not result.ok
    assert result.sales == []
    assert "YYYY-MM-DD" in result.issues[0].message


@pytest.mark.parametrize("value", ["-1", "2.0", "1.5", "True", "1_000"])
def test_quantities_must_be_non_negative_integers(products, sales, value):
    result = read_rows(products, sales, [["2026-01-01", "P001", value]])
    assert not result.ok
    assert result.sales == []
    assert "units_sold" in result.issues[0].message


@pytest.mark.parametrize("column", range(3))
def test_missing_values_are_rejected(products, sales, column):
    row = ["2026-01-01", "P001", "3"]
    row[column] = " "
    result = read_rows(products, sales, [row])
    assert not result.ok
    assert SALES_COLUMNS[column] in result.issues[0].message


@pytest.mark.parametrize("header", [SALES_COLUMNS[:-1], (*SALES_COLUMNS, "date")])
def test_missing_or_duplicate_headers_are_rejected(products, sales, header):
    result = read_rows(products, sales, [], header)
    assert not result.ok
    assert result.issues[0].row == 1


@pytest.mark.parametrize("row", [["2026-01-01", "P001"], ["2026-01-01", "P001", "3", "extra"]])
def test_wrong_row_width_is_rejected(products, sales, row):
    result = read_rows(products, sales, [row])
    assert not result.ok
    assert result.issues[0].row == 2


def test_empty_and_header_only_history_are_rejected(products, sales):
    sales.write_text("", encoding="utf-8")
    assert not validate_inputs(products, sales).ok
    write_sales(sales, [])
    assert not validate_inputs(products, sales).ok


def test_missing_history_file_is_reported(products, sales):
    result = validate_inputs(products, sales)
    assert not result.ok
    assert any("Cannot read" in i.message for i in result.issues)


def test_invalid_utf8_and_malformed_csv_are_reported(products, sales):
    sales.write_bytes(b"\xff\xfe")
    result = validate_inputs(products, sales)
    assert any("UTF-8" in i.message for i in result.issues)
    sales.write_text('date,product_id,units_sold\n"unfinished,P001,3\n', encoding="utf-8")
    result = validate_inputs(products, sales)
    assert any("Malformed CSV" in i.message for i in result.issues)


def test_a_duplicate_after_an_invalid_quantity_still_fails(products, sales):
    result = read_rows(products, sales, [
        ["2026-01-01", "P001", "-1"],
        ["2026-01-01", "P001", "3"],
    ])
    assert not result.ok
    assert any(i.row == 3 and "Duplicate" in i.message for i in result.issues)


def test_validation_calls_do_not_share_mutable_state(repo, products):
    invalid = validate_inputs(products, repo / "validation" / "sales_negative_quantity.csv")
    valid = validate_inputs(products, repo / "data" / "historical_sales.csv")
    assert not invalid.ok
    assert valid.ok, valid.issues
    assert len(valid.sales) == 720


def test_success_report_is_written_and_can_be_replaced(repo, products, tmp_path):
    result = validate_inputs(products, repo / "data" / "historical_sales.csv")
    path = tmp_path / "nested" / "results" / "validation_report.txt"
    write_validation_report(result, path)
    text = path.read_text(encoding="utf-8")
    assert "Status: PASS" in text
    assert "Valid product rows parsed: 8" in text
    assert "Valid sales rows parsed: 720" in text
    assert "Issues: 0" in text
    path.write_text("old report", encoding="utf-8")
    write_validation_report(result, path)
    assert "old report" not in path.read_text(encoding="utf-8")


def test_failure_report_contains_a_located_error(repo, products, tmp_path):
    result = validate_inputs(products, repo / "validation" / "sales_negative_quantity.csv")
    path = tmp_path / "validation_report.txt"
    write_validation_report(result, path)
    text = path.read_text(encoding="utf-8")
    assert "Status: FAIL" in text
    assert "sales_negative_quantity.csv, row 2" in text
    assert "units_sold" in text
    assert "Do not import or simulate" in text


def test_report_paths_can_be_relative_to_a_directory(repo, products, tmp_path):
    result = validate_inputs(products, repo / "validation" / "sales_negative_quantity.csv")
    path = tmp_path / "validation_report.txt"
    write_validation_report(result, path, relative_to=repo / "config")
    text = path.read_text(encoding="utf-8")
    assert "Products file: ../data/products.csv\n" in text
    assert "- ../validation/sales_negative_quantity.csv, row 2:" in text
    assert str(repo) not in text


@pytest.mark.parametrize("value", ["1000001", "9" * 30])
def test_quantities_above_the_limit_are_rejected(products, sales, value):
    result = read_rows(products, sales, [["2026-01-01", "P001", value]])
    assert result.sales == []
    assert "units_sold" in result.issues[0].message
    assert "must be at most 1000000" in result.issues[0].message


def test_quantity_at_the_limit_is_accepted(products, sales):
    result = read_rows(products, sales, [["2026-01-01", "P001", "1000000"]])
    assert result.ok, result.issues
    assert result.sales[0].units_sold == 1_000_000


def test_report_says_when_sales_were_not_checked(repo, tmp_path):
    result = validate_inputs(repo / "validation" / "products_zero_cost.csv",
                             repo / "data" / "historical_sales.csv")
    path = tmp_path / "validation_report.txt"
    write_validation_report(result, path)
    text = path.read_text(encoding="utf-8")
    assert "Sales file not checked because the catalogue is invalid" in text
    assert "Valid sales rows parsed" not in text


@pytest.mark.parametrize("extension, params, expected", [
    ("promotion", {"product_ids": ["P001", "P002"]}, None),
    ("promotion", {"product_ids": ["P001", "NOPE", "ALSO"]}, "not in the catalogue: ALSO, NOPE"),
    ("storage", {"capacity_units": 270}, None),
    ("storage", {"capacity_units": 269}, "269 is below the total initial stock 270"),
    ("policy_tuning", {}, None),
    ("", {}, None),
])
def test_extension_settings_are_checked_against_the_catalogue(repo, products, extension, params,
                                                              expected):
    result = validate_inputs(products, repo / "data" / "historical_sales.csv")
    check_extension(result, repo / "config" / "x.toml", extension, params)
    if expected is None:
        assert result.ok, result.issues
    else:
        assert len(result.issues) == 1
        assert expected in result.issues[0].message
        assert result.issues[0].file == str(repo / "config" / "x.toml")
