from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

EXTENSIONS = ("", "promotion", "storage", "policy_tuning")


class ConfigError(ValueError):
    """The configuration file is missing keys or has invalid values."""


@dataclass(frozen=True)
class FilePaths:
    products: Path
    historical_sales: Path
    database: Path
    output_directory: Path


@dataclass(frozen=True)
class SimulationSettings:
    days: int
    seed: int
    currency: str = "EUR"


@dataclass(frozen=True)
class DemandSettings:
    model: str
    mean_source: str


@dataclass(frozen=True)
class CostSettings:
    holding_per_unit_per_day_cents: float
    fixed_per_product_order_cents: int


@dataclass(frozen=True)
class PolicySettings:
    fixed_quantity_threshold: int
    fixed_quantity_quantity: int
    order_up_to_threshold: int
    order_up_to_target: int


@dataclass(frozen=True)
class Config:
    source_path: Path
    files: FilePaths
    simulation: SimulationSettings
    demand: DemandSettings
    costs: CostSettings
    policies: PolicySettings
    extension: str
    extension_params: dict = field(default_factory=dict)


def load_config(path: str | Path) -> Config:
    """Read a TOML file and return a validated Config."""
    raise NotImplementedError("load_config")


def resolve_path(base_dir: Path, value: str) -> Path:
    """Resolve a path relative to the configuration file's directory."""
    candidate = Path(value)
    return candidate if candidate.is_absolute() else (base_dir / candidate).resolve()
