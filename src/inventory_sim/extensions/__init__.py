from inventory_sim.config import Config
from inventory_sim.extensions.promotion import check_promotion
from inventory_sim.validation import ValidationResult


def check_extension(result: ValidationResult, config: Config) -> None:
    """Record issues where the selected extension's settings do not fit the catalogue."""
    if config.promotion is not None:
        check_promotion(result, config.source_path, config.promotion)
