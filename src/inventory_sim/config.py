from __future__ import annotations

import json
import math
import tomllib
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from inventory_sim.money import to_cents

EXTENSIONS = ("", "promotion", "storage", "policy_tuning")
MAX_DAYS = 3650
MAX_UNITS = 1_000_000
MAX_SEED = 2**63 - 1
MAX_RUNS = 1000
MAX_GRID_CANDIDATES = 100
MAX_COST_EUR = 1_000_000
MAX_DEMAND_MULTIPLIER = 100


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

    def to_json(self) -> str:
        """The effective configuration as JSON text, to be stored with each simulation run."""
        return json.dumps(asdict(self), default=str, sort_keys=True)


def load_config(path: str | Path) -> Config:
    """Read a TOML file and return a validated Config."""
    source = Path(path).resolve()
    data = _read_toml(source)
    base_dir = source.parent
    files = _table(data, "files")
    simulation = _table(data, "simulation")
    demand = _table(data, "demand")
    costs = _table(data, "costs")
    fixed_quantity = _table(data, "policies.fixed_quantity")
    order_up_to = _table(data, "policies.order_up_to")
    days = _int(simulation, "simulation", "days", 1, MAX_DAYS)
    extension = _choice(_table(data, "extension"), "extension", "selected", EXTENSIONS)
    params = dict(_table(data, extension)) if extension else {}
    if extension == "promotion":
        _validate_promotion(params, days)
    elif extension == "storage":
        _validate_storage(params)
    elif extension == "policy_tuning":
        _validate_policy_tuning(params)
    return Config(
        source_path=source,
        files=FilePaths(
            products=_path(files, base_dir, "products"),
            historical_sales=_path(files, base_dir, "historical_sales"),
            database=_path(files, base_dir, "database"),
            output_directory=_path(files, base_dir, "output_directory"),
        ),
        simulation=SimulationSettings(
            days=days,
            seed=_int(simulation, "simulation", "seed", 0, MAX_SEED),
            currency=_string(simulation, "simulation", "currency")
            if "currency" in simulation else "EUR",
        ),
        demand=DemandSettings(
            model=_choice(demand, "demand", "model", ("poisson",)),
            mean_source=_choice(demand, "demand", "mean_source", ("historical_daily_mean",)),
        ),
        costs=_costs(costs),
        policies=_policies(fixed_quantity, order_up_to),
        extension=extension,
        extension_params=params,
    )


def _read_toml(source: Path) -> dict[str, Any]:
    try:
        return tomllib.loads(source.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise ConfigError(f"cannot read configuration file {source}: {exc.strerror}") from exc
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ConfigError(f"invalid TOML in {source}: {exc}") from exc


def _table(data: dict[str, Any], path: str) -> dict[str, Any]:
    node: Any = data
    for part in path.split("."):
        node = node.get(part) if isinstance(node, dict) else None
    if not isinstance(node, dict):
        raise ConfigError(f"table [{path}] is missing or is not a table")
    return node


def _value(table: dict[str, Any], where: str, key: str) -> Any:
    if key not in table:
        raise ConfigError(f"{where}.{key} is missing")
    return table[key]


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _int(table: dict[str, Any], where: str, key: str, minimum: int,
         maximum: int = MAX_UNITS) -> int:
    value = _value(table, where, key)
    if not _is_int(value) or value < minimum:
        kind = "a positive" if minimum == 1 else "a non-negative"
        raise ConfigError(f"{where}.{key} must be {kind} integer, got {value!r}")
    if value > maximum:
        raise ConfigError(f"{where}.{key} must be at most {maximum}, got {value!r}")
    return value


def _number(table: dict[str, Any], where: str, key: str) -> float:
    value = _value(table, where, key)
    if not _is_number(value) or not math.isfinite(value):
        raise ConfigError(f"{where}.{key} must be a finite number, got {value!r}")
    return value


def _string(table: dict[str, Any], where: str, key: str) -> str:
    value = _value(table, where, key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{where}.{key} must be a non-empty string, got {value!r}")
    return value


def _path(table: dict[str, Any], base_dir: Path, key: str) -> Path:
    return resolve_path(base_dir, _string(table, "files", key))


def _choice(table: dict[str, Any], where: str, key: str, allowed: tuple[str, ...]) -> str:
    value = _value(table, where, key)
    if not isinstance(value, str) or value not in allowed:
        options = ", ".join(repr(option) for option in allowed)
        raise ConfigError(f"{where}.{key} must be one of {options}, got {value!r}")
    return value


def _list(table: dict[str, Any], where: str, key: str, check: Callable[[Any], bool],
          item_kind: str, minimum_length: int = 1) -> list[Any]:
    value = _value(table, where, key)
    if not isinstance(value, list) or not all(check(item) for item in value):
        raise ConfigError(f"{where}.{key} must be a list of {item_kind}, got {value!r}")
    if len(value) < minimum_length:
        raise ConfigError(f"{where}.{key} must contain at least {minimum_length} "
                          f"item(s), got {value!r}")
    if len(set(value)) != len(value):
        raise ConfigError(f"{where}.{key} must not contain duplicates, got {value!r}")
    return value


def _non_negative(table: dict[str, Any], where: str, key: str) -> float:
    value = _number(table, where, key)
    if value < 0:
        raise ConfigError(f"{where}.{key} must be non-negative, got {value!r}")
    if value > MAX_COST_EUR:
        raise ConfigError(f"{where}.{key} must be at most {MAX_COST_EUR}, got {value!r}")
    return value


def _costs(table: dict[str, Any]) -> CostSettings:
    holding = _non_negative(table, "costs", "holding_per_unit_per_day")
    fixed = _non_negative(table, "costs", "fixed_per_product_order")
    return CostSettings(
        holding_per_unit_per_day_cents=float(Decimal(str(holding)) * 100),
        fixed_per_product_order_cents=to_cents(str(fixed)),
    )


def _policies(fixed_quantity: dict[str, Any], order_up_to: dict[str, Any]) -> PolicySettings:
    fixed_where, up_to_where = "policies.fixed_quantity", "policies.order_up_to"
    up_to_threshold = _int(order_up_to, up_to_where, "threshold", 0)
    target = _int(order_up_to, up_to_where, "target", 0)
    if target < up_to_threshold:
        raise ConfigError(f"{up_to_where}.target must be at least threshold "
                          f"({up_to_threshold}), got {target}")
    return PolicySettings(
        fixed_quantity_threshold=_int(fixed_quantity, fixed_where, "threshold", 0),
        fixed_quantity_quantity=_int(fixed_quantity, fixed_where, "quantity", 1),
        order_up_to_threshold=up_to_threshold,
        order_up_to_target=target,
    )


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _validate_promotion(table: dict[str, Any], days: int) -> None:
    _list(table, "promotion", "product_ids", _non_empty_str, "non-empty strings")
    start = _int(table, "promotion", "start_day", 1)
    end = _int(table, "promotion", "end_day", 1)
    if end < start or end > days:
        raise ConfigError(f"promotion.end_day must be between start_day ({start}) and "
                          f"simulation.days ({days}), got {end}")
    discount = _number(table, "promotion", "discount_fraction")
    if not 0 <= discount < 1:
        raise ConfigError(f"promotion.discount_fraction must be at least 0 and below 1, "
                          f"got {discount!r}")
    multiplier = _number(table, "promotion", "demand_multiplier")
    if not 0 < multiplier <= MAX_DEMAND_MULTIPLIER:
        raise ConfigError(f"promotion.demand_multiplier must be greater than 0 and at most "
                          f"{MAX_DEMAND_MULTIPLIER}, got {multiplier!r}")


def _validate_storage(table: dict[str, Any]) -> None:
    _int(table, "storage", "capacity_units", 1)
    rules = ("product_id_ascending", "unit_margin_descending")
    _list(table, "storage", "allocation_rules", lambda item: item in rules,
          f"rule names ({', '.join(rules)})", minimum_length=2)


def _validate_policy_tuning(table: dict[str, Any]) -> None:
    where = "policy_tuning"
    _choice(table, where, "policy", ("fixed_quantity",))
    thresholds = _list(table, where, "thresholds",
                       lambda item: _is_int(item) and 0 <= item <= MAX_UNITS,
                       f"distinct integers from 0 to {MAX_UNITS}")
    quantities = _list(table, where, "quantities",
                       lambda item: _is_int(item) and 1 <= item <= MAX_UNITS,
                       f"distinct integers from 1 to {MAX_UNITS}")
    candidates = len(thresholds) * len(quantities)
    if candidates > MAX_GRID_CANDIDATES:
        raise ConfigError(f"{where} grid has {candidates} candidates, "
                          f"at most {MAX_GRID_CANDIDATES} are allowed")
    _int(table, where, "selection_runs", 1, MAX_RUNS)
    _int(table, where, "evaluation_runs", 1, MAX_RUNS)
    selection_seed = _int(table, where, "selection_seed", 0, MAX_SEED)
    evaluation_seed = _int(table, where, "evaluation_seed", 0, MAX_SEED)
    if selection_seed == evaluation_seed:
        raise ConfigError(f"{where}.selection_seed and {where}.evaluation_seed must differ, "
                          f"both are {selection_seed}")
    _choice(table, where, "objective", ("mean_operating_result",))


def resolve_path(base_dir: Path, value: str) -> Path:
    """Resolve a path relative to the configuration file's directory."""
    if "\0" in value:
        raise ConfigError(f"path {value!r} contains a NUL character")
    candidate = Path(value)
    return candidate if candidate.is_absolute() else (base_dir / candidate).resolve()
