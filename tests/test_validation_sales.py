"""Historical-input and reporting checks for phase 2."""

from __future__ import annotations

import csv
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from inventory_sim.validation import (
    SALES_COLUMNS,
    ValidationResult,
    check_completeness,
    read_products,
    read_sales,
    validate_inputs,
    write_validation_report,
)

REPO = Path(__file__).resolve().parents[1]


class SalesValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.path = self.directory / "sales.csv"

    def new_result(self) -> ValidationResult:
        result = ValidationResult()
        read_products(REPO / "data/products.csv", result)
        self.assertTrue(result.ok, result.issues)
        return result

    def write_sales(self, rows, header=SALES_COLUMNS) -> None:
        with self.path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)

    def full_rows(self, days=30, product_ids=None):
        if product_ids is None:
            product_ids = [f"P{i:03}" for i in range(1, 9)]
        start = date(2026, 1, 1)
        return [
            [(start + timedelta(days=day)).isoformat(), pid, "0"]
            for day in range(days) for pid in product_ids
        ]

    def validate_temporary(self):
        return validate_inputs(REPO / "data/products.csv", self.path)

    def test_complete_supplied_inputs(self) -> None:
        result = validate_inputs(REPO / "data/products.csv", REPO / "data/historical_sales.csv")
        self.assertTrue(result.ok, result.issues)
        self.assertEqual(len(result.products), 8)
        self.assertEqual(len(result.sales), 720)
        self.assertEqual(result.sales[0].sale_date, date(2026, 1, 1))
        self.assertEqual(result.sales[0].units_sold, 9)

    def test_each_supplied_invalid_sales_file_fails(self) -> None:
        cases = {
            "sales_negative_quantity.csv": "units_sold",
            "sales_unknown_product.csv": "Unknown product_id",
            "sales_duplicate_pair.csv": "Duplicate product-date pair",
            "sales_missing_day.csv": "Incomplete history",
        }
        for filename, expected_message in cases.items():
            with self.subTest(filename=filename):
                path = REPO / "validation" / filename
                result = validate_inputs(REPO / "data/products.csv", path)
                self.assertFalse(result.ok)
                self.assertTrue(any(expected_message in i.message for i in result.issues))
                self.assertTrue(all(i.file == str(path) for i in result.issues))

    def test_negative_quantity_is_located_at_row_two(self) -> None:
        path = REPO / "validation/sales_negative_quantity.csv"
        result = validate_inputs(REPO / "data/products.csv", path)
        self.assertTrue(any(i.row == 2 and "units_sold" in i.message for i in result.issues))

    def test_rejected_row_is_not_also_reported_as_missing(self) -> None:
        path = REPO / "validation/sales_negative_quantity.csv"
        result = validate_inputs(REPO / "data/products.csv", path)
        self.assertEqual(len(result.issues), 1)
        self.assertEqual(len(result.sales), 719)

    def test_duplicate_row_does_not_inflate_parsed_sales(self) -> None:
        result = validate_inputs(
            REPO / "data/products.csv", REPO / "validation/sales_duplicate_pair.csv"
        )
        self.assertFalse(result.ok)
        self.assertEqual(len(result.sales), 720)
        self.assertTrue(any(i.row == 722 for i in result.issues))

    def test_invalid_catalogue_stops_before_sales_checks(self) -> None:
        result = validate_inputs(REPO / "validation/products_zero_cost.csv", self.path)
        self.assertFalse(result.ok)
        self.assertEqual(result.sales, [])
        self.assertEqual(len(result.issues), 1)
        self.assertIn("purchase_cost", result.issues[0].message)

    def test_zero_sales_on_every_day_are_valid(self) -> None:
        self.write_sales(self.full_rows())
        result = self.validate_temporary()
        self.assertTrue(result.ok, result.issues)
        self.assertEqual(len(result.sales), 240)
        self.assertEqual(sum(s.units_sold for s in result.sales), 0)

    def test_twenty_nine_days_are_rejected(self) -> None:
        self.write_sales(self.full_rows(days=29))
        result = self.validate_temporary()
        self.assertFalse(result.ok)
        self.assertTrue(any("at least 30" in i.message for i in result.issues))

    def test_a_day_missing_for_every_product_is_detected(self) -> None:
        self.write_sales([row for row in self.full_rows() if row[0] != "2026-01-15"])
        result = self.validate_temporary()
        self.assertFalse(result.ok)
        incomplete = [i for i in result.issues if "Incomplete history" in i.message]
        self.assertEqual(len(incomplete), 8)
        self.assertTrue(all("2026-01-15" in i.message for i in incomplete))

    def test_thirty_days_each_in_different_windows_are_rejected(self) -> None:
        rows = self.full_rows()
        for row in rows:
            if row[1] == "P001":
                row[0] = (date.fromisoformat(row[0]) + timedelta(days=1)).isoformat()
        self.write_sales(rows)
        result = self.validate_temporary()
        self.assertFalse(result.ok)
        self.assertTrue(any("Incomplete history" in i.message for i in result.issues))

    def test_product_with_no_history_is_detected(self) -> None:
        self.write_sales(self.full_rows(product_ids=[f"P{i:03}" for i in range(1, 8)]))
        result = self.validate_temporary()
        self.assertFalse(result.ok)
        self.assertTrue(any("'P008'" in i.message and "30 missing" in i.message for i in result.issues))

    def test_dates_require_the_exact_iso_calendar_format(self) -> None:
        for value in ["20260101", "2026-W01-1", "01/01/2026", "2026-02-29", "2026-13-01"]:
            with self.subTest(value=value):
                self.write_sales([[value, "P001", "3"]])
                result = self.new_result()
                read_sales(self.path, result)
                self.assertFalse(result.ok)
                self.assertEqual(result.sales, [])
                self.assertIn("YYYY-MM-DD", result.issues[0].message)

    def test_quantities_must_be_non_negative_integers(self) -> None:
        for value in ["-1", "2.0", "1.5", "True", "1_000"]:
            with self.subTest(value=value):
                self.write_sales([["2026-01-01", "P001", value]])
                result = self.new_result()
                read_sales(self.path, result)
                self.assertFalse(result.ok)
                self.assertEqual(result.sales, [])
                self.assertIn("units_sold", result.issues[0].message)

    def test_missing_values_are_rejected(self) -> None:
        for column in range(3):
            with self.subTest(column=column):
                row = ["2026-01-01", "P001", "3"]
                row[column] = " "
                self.write_sales([row])
                result = self.new_result()
                read_sales(self.path, result)
                self.assertFalse(result.ok)
                self.assertIn(SALES_COLUMNS[column], result.issues[0].message)

    def test_missing_or_duplicate_headers_are_rejected(self) -> None:
        for header in [SALES_COLUMNS[:-1], (*SALES_COLUMNS, "date")]:
            with self.subTest(header=header):
                self.write_sales([], header)
                result = self.new_result()
                read_sales(self.path, result)
                self.assertFalse(result.ok)
                self.assertEqual(result.issues[0].row, 1)

    def test_wrong_row_width_is_rejected(self) -> None:
        for row in [["2026-01-01", "P001"], ["2026-01-01", "P001", "3", "extra"]]:
            with self.subTest(row=row):
                self.write_sales([row])
                result = self.new_result()
                read_sales(self.path, result)
                self.assertFalse(result.ok)
                self.assertEqual(result.issues[0].row, 2)

    def test_empty_and_header_only_history_are_rejected(self) -> None:
        self.path.write_text("", encoding="utf-8")
        self.assertFalse(self.validate_temporary().ok)
        self.write_sales([])
        self.assertFalse(self.validate_temporary().ok)

    def test_missing_history_file_is_reported(self) -> None:
        result = self.validate_temporary()
        self.assertFalse(result.ok)
        self.assertTrue(any("Cannot read" in i.message for i in result.issues))

    def test_invalid_utf8_and_malformed_csv_are_reported(self) -> None:
        self.path.write_bytes(b"\xff\xfe")
        result = self.validate_temporary()
        self.assertTrue(any("UTF-8" in i.message for i in result.issues))
        self.path.write_text('date,product_id,units_sold\n"unfinished,P001,3\n', encoding="utf-8")
        result = self.validate_temporary()
        self.assertTrue(any("Malformed CSV" in i.message for i in result.issues))

    def test_a_duplicate_after_an_invalid_quantity_still_fails(self) -> None:
        self.write_sales([
            ["2026-01-01", "P001", "-1"],
            ["2026-01-01", "P001", "3"],
        ])
        result = self.new_result()
        read_sales(self.path, result)
        self.assertFalse(result.ok)
        self.assertTrue(any(i.row == 3 and "Duplicate" in i.message for i in result.issues))

    def test_validation_calls_do_not_share_mutable_state(self) -> None:
        products = REPO / "data/products.csv"
        invalid = validate_inputs(products, REPO / "validation/sales_negative_quantity.csv")
        valid = validate_inputs(products, REPO / "data/historical_sales.csv")
        self.assertFalse(invalid.ok)
        self.assertTrue(valid.ok, valid.issues)
        self.assertEqual(len(valid.sales), 720)

    def test_success_report_is_written_and_can_be_replaced(self) -> None:
        result = validate_inputs(REPO / "data/products.csv", REPO / "data/historical_sales.csv")
        path = self.directory / "nested/results/validation_report.txt"
        write_validation_report(result, path)
        text = path.read_text(encoding="utf-8")
        self.assertIn("Status: PASS", text)
        self.assertIn("Valid product rows parsed: 8", text)
        self.assertIn("Valid sales rows parsed: 720", text)
        self.assertIn("Issues: 0", text)
        path.write_text("old report", encoding="utf-8")
        write_validation_report(result, path)
        self.assertNotIn("old report", path.read_text(encoding="utf-8"))

    def test_failure_report_contains_a_located_error(self) -> None:
        result = validate_inputs(
            REPO / "data/products.csv", REPO / "validation/sales_negative_quantity.csv"
        )
        path = self.directory / "validation_report.txt"
        write_validation_report(result, path)
        text = path.read_text(encoding="utf-8")
        self.assertIn("Status: FAIL", text)
        self.assertIn("sales_negative_quantity.csv, row 2", text)
        self.assertIn("units_sold", text)
        self.assertIn("Do not import or simulate", text)

    def test_report_paths_can_be_relative_to_a_directory(self) -> None:
        result = validate_inputs(
            REPO / "data/products.csv", REPO / "validation/sales_negative_quantity.csv"
        )
        path = self.directory / "validation_report.txt"
        write_validation_report(result, path, relative_to=REPO / "config")
        text = path.read_text(encoding="utf-8")
        self.assertIn("Products file: ../data/products.csv\n", text)
        self.assertIn("- ../validation/sales_negative_quantity.csv, row 2:", text)
        self.assertNotIn(str(REPO), text)


if __name__ == "__main__":
    unittest.main()
