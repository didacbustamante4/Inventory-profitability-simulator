from __future__ import annotations

import csv

import pytest

from inventory_sim.validation import PRODUCT_COLUMNS, ValidationResult, read_products

VALID_ROW = ["P001", "Notebook", "Stationery", "1.20", "2.50", "40"]


@pytest.fixture
def catalogue(tmp_path):
    return tmp_path / "products.csv"


def write_catalogue(path, rows, header=PRODUCT_COLUMNS):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def check(path) -> ValidationResult:
    result = ValidationResult()
    read_products(path, result)
    return result


def with_value(column, value):
    row = list(VALID_ROW)
    row[PRODUCT_COLUMNS.index(column)] = value
    return row


def test_supplied_valid_catalogue(repo):
    result = check(repo / "data" / "products.csv")
    assert result.ok, result.issues
    assert len(result.products) == 8
    assert sum(p.initial_stock for p in result.products.values()) == 270
    notebook = result.products["P001"]
    assert notebook.name == "Notebook"
    assert notebook.purchase_cost_cents == 120
    assert notebook.selling_price_cents == 250
    assert notebook.initial_stock == 40


def test_supplied_zero_cost_reports_file_row_and_column(repo):
    path = repo / "validation" / "products_zero_cost.csv"
    result = check(path)
    assert not result.ok
    assert "P001" not in result.products
    assert any(
        issue.file == str(path) and issue.row == 2 and "purchase_cost" in issue.message
        for issue in result.issues
    )


def test_duplicate_ids_are_rejected(catalogue):
    write_catalogue(catalogue, [VALID_ROW, with_value("name", "Other name")])
    result = check(catalogue)
    assert not result.ok
    assert len(result.products) == 1
    assert result.products["P001"].name == "Notebook"
    assert any(i.row == 3 and "Duplicate" in i.message for i in result.issues)


def test_invalid_first_row_still_reserves_its_identifier(catalogue):
    write_catalogue(catalogue, [with_value("purchase_cost", ""), VALID_ROW])
    result = check(catalogue)
    assert not result.ok
    assert any(i.row == 3 and "Duplicate" in i.message for i in result.issues)


@pytest.mark.parametrize("stock", ["-1", "1.5", "2.0", "many", "1_000"])
def test_stock_must_be_a_non_negative_integer(catalogue, stock):
    write_catalogue(catalogue, [with_value("initial_stock", stock)])
    result = check(catalogue)
    assert not result.ok
    assert not result.products
    assert "initial_stock" in result.issues[0].message


@pytest.mark.parametrize("column", ["purchase_cost", "selling_price"])
@pytest.mark.parametrize("money", ["0", "-1.20", "NaN", "Infinity", "EUR 2.50", "1_000", "0.001"])
def test_money_must_be_positive_finite_and_representable_in_cents(catalogue, column, money):
    write_catalogue(catalogue, [with_value(column, money)])
    result = check(catalogue)
    assert not result.ok
    assert not result.products
    assert column in result.issues[0].message


def test_zero_stock_and_half_up_rounding_are_supported(catalogue):
    write_catalogue(catalogue, [["P001", "Notebook", "Stationery", "1.235", "2.505", "0"]])
    result = check(catalogue)
    assert result.ok, result.issues
    product = result.products["P001"]
    assert product.initial_stock == 0
    assert product.purchase_cost_cents == 124
    assert product.selling_price_cents == 251


@pytest.mark.parametrize("column", PRODUCT_COLUMNS)
def test_missing_values_are_reported(catalogue, column):
    write_catalogue(catalogue, [with_value(column, " ")])
    result = check(catalogue)
    assert not result.ok
    assert column in result.issues[0].message


@pytest.mark.parametrize("header", [PRODUCT_COLUMNS[:-1], (*PRODUCT_COLUMNS, "product_id")])
def test_missing_or_duplicate_headers_are_rejected(catalogue, header):
    write_catalogue(catalogue, [], header)
    result = check(catalogue)
    assert not result.ok
    assert result.issues[0].row == 1


@pytest.mark.parametrize("row", [VALID_ROW[:-1], [*VALID_ROW, "unexpected"]])
def test_wrong_row_width_is_rejected(catalogue, row):
    write_catalogue(catalogue, [row])
    result = check(catalogue)
    assert not result.ok
    assert result.issues[0].row == 2


def test_empty_file_and_header_only_catalogue_are_rejected(catalogue):
    catalogue.write_text("", encoding="utf-8")
    assert not check(catalogue).ok
    write_catalogue(catalogue, [])
    assert not check(catalogue).ok


def test_missing_file_becomes_a_validation_issue(catalogue):
    result = check(catalogue)
    assert not result.ok
    assert result.issues[0].file == str(catalogue)
    assert "Cannot read" in result.issues[0].message


def test_invalid_utf8_is_reported(catalogue):
    catalogue.write_bytes(b"\xff\xfe")
    result = check(catalogue)
    assert not result.ok
    assert "UTF-8" in result.issues[0].message


def test_malformed_csv_is_reported(catalogue):
    catalogue.write_text(
        ",".join(PRODUCT_COLUMNS) + '\nP001,"unfinished,Stationery,1.20,2.50,40\n',
        encoding="utf-8",
    )
    result = check(catalogue)
    assert not result.ok
    assert "Malformed CSV" in result.issues[0].message


def test_valid_rows_are_kept_while_errors_are_collected(catalogue):
    write_catalogue(catalogue, [
        with_value("purchase_cost", "0"),
        ["P002", "Pen", "Stationery", "0.30", "0.80", "0"],
    ])
    result = check(catalogue)
    assert not result.ok
    assert set(result.products) == {"P002"}
    assert result.issues[0].row == 2


def test_bom_and_extra_named_columns_are_supported(catalogue):
    write_catalogue(catalogue, [[*VALID_ROW, "optional"]], (*PRODUCT_COLUMNS, "notes"))
    catalogue.write_bytes(b"\xef\xbb\xbf" + catalogue.read_bytes())
    result = check(catalogue)
    assert result.ok, result.issues
    assert len(result.products) == 1


@pytest.mark.parametrize("stock", ["1000001", "9" * 25, "9" * 5000])
def test_stock_above_the_limit_is_rejected(catalogue, stock):
    write_catalogue(catalogue, [with_value("initial_stock", stock)])
    result = check(catalogue)
    assert not result.products
    assert "initial_stock" in result.issues[0].message
    assert "must be at most 1000000" in result.issues[0].message
    assert len(result.issues[0].message) < 120


@pytest.mark.parametrize("column", ["purchase_cost", "selling_price"])
@pytest.mark.parametrize("money", ["1000000.01", "9" * 12, "9" * 400])
def test_money_above_the_limit_is_rejected(catalogue, column, money):
    write_catalogue(catalogue, [with_value(column, money)])
    result = check(catalogue)
    assert not result.products
    assert f"{column}:" in result.issues[0].message
    assert "must be at most 1000000.00" in result.issues[0].message


def test_values_at_the_limits_are_accepted(catalogue):
    write_catalogue(catalogue, [["P001", "Notebook", "Stationery", "999999.99", "1000000.00",
                                 "1000000"]])
    result = check(catalogue)
    assert result.ok, result.issues
    assert result.products["P001"].selling_price_cents == 100_000_000
    assert result.products["P001"].initial_stock == 1_000_000


def test_the_whole_shop_key_cannot_be_a_product_id(catalogue):
    write_catalogue(catalogue, [with_value("product_id", "SHOP")])
    result = check(catalogue)
    assert not result.products
    assert "reserved" in result.issues[0].message
