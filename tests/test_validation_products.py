"""Behaviour checks for phase 2 catalogue validation, using the standard library."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from inventory_sim.validation import PRODUCT_COLUMNS, ValidationResult, read_products

REPO = Path(__file__).resolve().parents[1]


class ProductValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "products.csv"

    def write_catalogue(self, rows: list[list[str]], header=PRODUCT_COLUMNS) -> None:
        with self.path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)

    def check_file(self, path: Path | None = None) -> ValidationResult:
        result = ValidationResult()
        read_products(path or self.path, result)
        return result

    def test_supplied_valid_catalogue(self) -> None:
        result = self.check_file(REPO / "data" / "products.csv")
        self.assertTrue(result.ok, result.issues)
        self.assertEqual(len(result.products), 8)
        self.assertEqual(sum(p.initial_stock for p in result.products.values()), 270)
        notebook = result.products["P001"]
        self.assertEqual(notebook.name, "Notebook")
        self.assertEqual(notebook.purchase_cost_cents, 120)
        self.assertEqual(notebook.selling_price_cents, 250)
        self.assertEqual(notebook.initial_stock, 40)

    def test_supplied_zero_cost_reports_file_row_and_column(self) -> None:
        path = REPO / "validation" / "products_zero_cost.csv"
        result = self.check_file(path)
        self.assertFalse(result.ok)
        self.assertNotIn("P001", result.products)
        self.assertTrue(any(
            issue.file == str(path) and issue.row == 2 and "purchase_cost" in issue.message
            for issue in result.issues
        ))

    def test_duplicate_ids_are_rejected(self) -> None:
        self.write_catalogue([
            ["P001", "Notebook", "Stationery", "1.20", "2.50", "40"],
            ["P001", "Other name", "Stationery", "1.20", "2.50", "40"],
        ])
        result = self.check_file()
        self.assertFalse(result.ok)
        self.assertEqual(len(result.products), 1)
        self.assertEqual(result.products["P001"].name, "Notebook")
        self.assertTrue(any(i.row == 3 and "Duplicate" in i.message for i in result.issues))

    def test_invalid_first_row_still_reserves_its_identifier(self) -> None:
        self.write_catalogue([
            ["P001", "Notebook", "Stationery", "", "2.50", "40"],
            ["P001", "Notebook", "Stationery", "1.20", "2.50", "40"],
        ])
        result = self.check_file()
        self.assertFalse(result.ok)
        self.assertTrue(any(i.row == 3 and "Duplicate" in i.message for i in result.issues))

    def test_stock_must_be_a_non_negative_integer(self) -> None:
        for stock in ["-1", "1.5", "2.0", "many", "1_000"]:
            with self.subTest(stock=stock):
                self.write_catalogue([["P001", "Notebook", "Stationery", "1.20", "2.50", stock]])
                result = self.check_file()
                self.assertFalse(result.ok)
                self.assertFalse(result.products)
                self.assertIn("initial_stock", result.issues[0].message)

    def test_money_must_be_positive_finite_and_representable_in_cents(self) -> None:
        for column_index in [3, 4]:
            for money in ["0", "-1.20", "NaN", "Infinity", "EUR 2.50", "1_000", "0.001"]:
                with self.subTest(column=PRODUCT_COLUMNS[column_index], money=money):
                    row = ["P001", "Notebook", "Stationery", "1.20", "2.50", "40"]
                    row[column_index] = money
                    self.write_catalogue([row])
                    result = self.check_file()
                    self.assertFalse(result.ok)
                    self.assertFalse(result.products)
                    self.assertIn(PRODUCT_COLUMNS[column_index], result.issues[0].message)

    def test_zero_stock_and_half_up_rounding_are_supported(self) -> None:
        self.write_catalogue([["P001", "Notebook", "Stationery", "1.235", "2.505", "0"]])
        result = self.check_file()
        self.assertTrue(result.ok, result.issues)
        product = result.products["P001"]
        self.assertEqual(product.initial_stock, 0)
        self.assertEqual(product.purchase_cost_cents, 124)
        self.assertEqual(product.selling_price_cents, 251)

    def test_missing_values_are_reported(self) -> None:
        for column_index in range(len(PRODUCT_COLUMNS)):
            with self.subTest(column=PRODUCT_COLUMNS[column_index]):
                row = ["P001", "Notebook", "Stationery", "1.20", "2.50", "40"]
                row[column_index] = " "
                self.write_catalogue([row])
                result = self.check_file()
                self.assertFalse(result.ok)
                self.assertIn(PRODUCT_COLUMNS[column_index], result.issues[0].message)

    def test_missing_or_duplicate_headers_are_rejected(self) -> None:
        headers = [PRODUCT_COLUMNS[:-1], (*PRODUCT_COLUMNS, "product_id")]
        for header in headers:
            with self.subTest(header=header):
                self.write_catalogue([], header)
                result = self.check_file()
                self.assertFalse(result.ok)
                self.assertEqual(result.issues[0].row, 1)

    def test_wrong_row_width_is_rejected(self) -> None:
        valid = ["P001", "Notebook", "Stationery", "1.20", "2.50", "40"]
        for row in [valid[:-1], [*valid, "unexpected"]]:
            with self.subTest(row=row):
                self.write_catalogue([row])
                result = self.check_file()
                self.assertFalse(result.ok)
                self.assertEqual(result.issues[0].row, 2)

    def test_empty_file_and_header_only_catalogue_are_rejected(self) -> None:
        self.path.write_text("", encoding="utf-8")
        self.assertFalse(self.check_file().ok)
        self.write_catalogue([])
        self.assertFalse(self.check_file().ok)

    def test_missing_file_becomes_a_validation_issue(self) -> None:
        result = self.check_file()
        self.assertFalse(result.ok)
        self.assertEqual(result.issues[0].file, str(self.path))
        self.assertIn("Cannot read", result.issues[0].message)

    def test_invalid_utf8_is_reported(self) -> None:
        self.path.write_bytes(b"\xff\xfe")
        result = self.check_file()
        self.assertFalse(result.ok)
        self.assertIn("UTF-8", result.issues[0].message)

    def test_malformed_csv_is_reported(self) -> None:
        self.path.write_text(
            ",".join(PRODUCT_COLUMNS) + '\nP001,"unfinished,Stationery,1.20,2.50,40\n',
            encoding="utf-8",
        )
        result = self.check_file()
        self.assertFalse(result.ok)
        self.assertIn("Malformed CSV", result.issues[0].message)

    def test_valid_rows_are_kept_while_errors_are_collected(self) -> None:
        self.write_catalogue([
            ["P001", "Notebook", "Stationery", "0", "2.50", "40"],
            ["P002", "Pen", "Stationery", "0.30", "0.80", "0"],
        ])
        result = self.check_file()
        self.assertFalse(result.ok)
        self.assertEqual(set(result.products), {"P002"})
        self.assertEqual(result.issues[0].row, 2)

    def test_bom_and_extra_named_columns_are_supported(self) -> None:
        self.write_catalogue(
            [["P001", "Notebook", "Stationery", "1.20", "2.50", "40", "optional"]],
            (*PRODUCT_COLUMNS, "notes"),
        )
        self.path.write_bytes(b"\xef\xbb\xbf" + self.path.read_bytes())
        result = self.check_file()
        self.assertTrue(result.ok, result.issues)
        self.assertEqual(len(result.products), 1)


if __name__ == "__main__":
    unittest.main()
