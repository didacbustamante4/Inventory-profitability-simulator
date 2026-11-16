"""CSV structure checks shared by products.csv and historical_sales.csv (both use _read_rows)."""
import pytest
from conftest import write_csv

from inventory_sim.validation import (
    PRODUCT_COLUMNS,
    SALES_COLUMNS,
    ValidationResult,
    read_products,
    read_sales,
)


class Product:
    header = PRODUCT_COLUMNS
    valid_row = ["P001", "Notebook", "Stationery", "1.20", "2.50", "40"]

    @staticmethod
    def read(repo, path):
        result = ValidationResult()
        read_products(path, result)
        return result


class Sales:
    header = SALES_COLUMNS
    valid_row = ["2026-01-01", "P001", "3"]

    @staticmethod
    def read(repo, path):
        result = ValidationResult()
        read_products(repo / "data" / "products.csv", result)
        read_sales(path, result)
        return result


@pytest.fixture(params=[Product, Sales], ids=["products", "sales"])
def kind(request):
    return request.param


@pytest.fixture
def csv_file(tmp_path):
    return tmp_path / "input.csv"


def test_missing_or_duplicate_headers_are_rejected(repo, kind, csv_file):
    for header in (kind.header[:-1], (*kind.header, kind.header[0])):
        write_csv(csv_file, [], header)
        result = kind.read(repo, csv_file)
        assert not result.ok()
        assert result.issues[0].row == 1


def test_wrong_row_width_is_rejected(repo, kind, csv_file):
    for row in (kind.valid_row[:-1], [*kind.valid_row, "unexpected"]):
        write_csv(csv_file, [row], kind.header)
        result = kind.read(repo, csv_file)
        assert not result.ok()
        assert result.issues[0].row == 2


def test_empty_file_and_header_only_file_are_rejected(repo, kind, csv_file):
    csv_file.write_text("", encoding="utf-8")
    assert not kind.read(repo, csv_file).ok()
    write_csv(csv_file, [], kind.header)
    assert not kind.read(repo, csv_file).ok()


def test_missing_file_becomes_a_validation_issue(repo, kind, csv_file):
    result = kind.read(repo, csv_file)
    assert not result.ok()
    assert result.issues[0].file == str(csv_file)
    assert "Cannot read" in result.issues[0].message


def test_invalid_utf8_is_reported(repo, kind, csv_file):
    csv_file.write_bytes(b"\xff\xfe")
    result = kind.read(repo, csv_file)
    assert "UTF-8" in result.issues[0].message


def test_malformed_csv_is_reported(repo, kind, csv_file):
    csv_file.write_text(",".join(kind.header) + '\n"unfinished,' + ",".join(kind.valid_row[1:]) + "\n",
                        encoding="utf-8")
    result = kind.read(repo, csv_file)
    assert "Malformed CSV" in result.issues[0].message
