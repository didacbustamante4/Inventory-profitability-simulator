from __future__ import annotations

from pathlib import Path

OUTPUT_FILES = (
    "historical_summary.csv",
    "daily_simulation.csv",
    "policy_comparison.csv",
    "validation_report.txt",
    "report.txt",
)


def write_historical_summary(path: Path, rows: list[tuple]) -> None:
    raise NotImplementedError("write_historical_summary")


def write_daily_simulation(path: Path, rows: list[tuple]) -> None:
    raise NotImplementedError("write_daily_simulation")


def write_policy_comparison(path: Path, rows: list[tuple]) -> None:
    raise NotImplementedError("write_policy_comparison")


def write_report(path: Path, *, comparison, recommendation: str, assumptions: list[str],
                 limitations: list[str]) -> None:
    raise NotImplementedError("write_report")
