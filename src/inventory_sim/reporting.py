import os
from collections.abc import Iterable
from pathlib import Path

from inventory_sim.models import DailyResultRow, ProductSalesRow, RunSummaryRow
from inventory_sim.validation import ValidationResult

VALIDATION_REPORT = "validation_report.txt"
OUTPUT_FILES = (
    "historical_summary.csv",
    "daily_simulation.csv",
    "policy_comparison.csv",
    VALIDATION_REPORT,
    "report.txt",
)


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


def write_historical_summary(path: Path, rows: Iterable[ProductSalesRow]) -> None:
    raise NotImplementedError("write_historical_summary")


def write_daily_simulation(path: Path, rows: Iterable[DailyResultRow]) -> None:
    raise NotImplementedError("write_daily_simulation")


def write_policy_comparison(path: Path, rows: Iterable[RunSummaryRow]) -> None:
    raise NotImplementedError("write_policy_comparison")


def write_report(path: Path, *, comparison: Iterable[RunSummaryRow],
                 recommendation: str, assumptions: list[str],
                 limitations: list[str]) -> None:
    raise NotImplementedError("write_report")
