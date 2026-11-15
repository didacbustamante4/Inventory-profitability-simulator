from pathlib import Path

from inventory_sim.extensions.promotion import check_promotion
from inventory_sim.validation import ValidationResult


def check_extension(result: ValidationResult, config_path: Path, extension: str,
                    params: dict) -> None:
    """Record issues where the selected extension's settings do not fit the catalogue."""
    if extension == "promotion":
        check_promotion(result, config_path, params)
