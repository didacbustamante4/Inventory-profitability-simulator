import json
import math
import tomllib
from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from inventory_sim.models import MAX_UNITS
from inventory_sim.money import MAX_MONEY_CENTS

EXTENSIONS = ("", "promotion")
MAX_DAYS = 3650
MAX_SEED = 2**63 - 1
MAX_COST_EUR = MAX_MONEY_CENTS // 100
MAX_DEMAND_MULTIPLIER = 100
ALLOWED_KEYS = {
    "": {"files", "simulation", "demand", "costs", "policies", "extension", "promotion"},
    "files": {"products", "historical_sales", "database", "output_directory"},
    "simulation": {"days", "seed", "currency"},
    "demand": {"model", "mean_source"},
    "costs": {"holding_per_unit_per_day", "fixed_per_product_order"},
    "policies": {"fixed_quantity", "order_up_to"},
    "policies.fixed_quantity": {"threshold", "quantity"},
    "policies.order_up_to": {"threshold", "target"},
    "extension": {"selected"},
    "promotion": {"product_ids", "start_day", "end_day", "discount_fraction",
                  "demand_multiplier"},
}


class ConfigError(ValueError):
    """The configuration file is missing keys or has invalid values."""


@dataclass(frozen=True)
class FilePaths:
    """The input, database and output paths, already resolved."""

    products: Path
    historical_sales: Path
    database: Path
    output_directory: Path


@dataclass(frozen=True)
class SimulationSettings:
    """The simulation length, random seed and currency."""

    days: int
    seed: int
    currency: str = "EUR"


@dataclass(frozen=True)
class DemandSettings:
    """How demand is generated."""

    model: str
    mean_source: str


@dataclass(frozen=True)
class CostSettings:
    """The holding cost per unit per day and the fixed cost per order, in cents."""

    holding_per_unit_per_day_cents: int
    fixed_per_product_order_cents: int


@dataclass(frozen=True)
class PolicySettings:
    """The parameters of the two replenishment policies."""

    fixed_quantity_threshold: int
    fixed_quantity_quantity: int
    order_up_to_threshold: int
    order_up_to_target: int


@dataclass(frozen=True)
class PromotionSettings:
    """The [promotion] table, already validated against the simulation length."""

    product_ids: tuple[str, ...]
    start_day: int
    end_day: int
    discount_fraction: float
    demand_multiplier: float


@dataclass(frozen=True)
class Config:
    """The validated configuration file."""

    source_path: Path
    files: FilePaths
    simulation: SimulationSettings
    demand: DemandSettings
    costs: CostSettings
    policies: PolicySettings
    extension: str
    promotion: PromotionSettings | None = None

    def to_json(self) -> str:
        """The effective configuration as JSON text, to be stored with each simulation run."""
        return json.dumps(asdict(self), default=str, sort_keys=True)


def load_config(path: str | Path) -> Config:
    """Read a TOML file and return a validated Config."""
    source = Path(path).resolve()
    data = _read_toml(source)
    base_dir = source.parent
    _check_keys(data, "")
    _table(data, "policies")
    files = _table(data, "files")
    simulation = _table(data, "simulation")
    demand = _table(data, "demand")
    costs = _table(data, "costs")
    fixed_quantity = _table(data, "policies.fixed_quantity")
    order_up_to = _table(data, "policies.order_up_to")
    days = _int(simulation, "simulation", "days", 1, MAX_DAYS)
    extension = _choice(_table(data, "extension"), "extension", "selected", EXTENSIONS)
    # A [promotion] table is checked whenever it is present, and used only when selected.
    promotion = None
    if extension == "promotion" or "promotion" in data:
        promotion = _promotion(_table(data, "promotion"), days)
    if extension != "promotion":
        promotion = None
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
            currency=_choice(simulation, "simulation", "currency", ("EUR",))
            if "currency" in simulation else "EUR",
        ),
        demand=DemandSettings(
            model=_choice(demand, "demand", "model", ("poisson",)),
            mean_source=_choice(demand, "demand", "mean_source", ("historical_daily_mean",)),
        ),
        costs=_costs(costs),
        policies=_policies(fixed_quantity, order_up_to),
        extension=extension,
        promotion=promotion,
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
    _check_keys(node, path)
    return node


def _check_keys(table: dict[str, Any], path: str) -> None:
    unknown = sorted(set(table) - ALLOWED_KEYS[path])
    if unknown:
        where = f"table [{path}]" if path else "the configuration file"
        raise ConfigError(f"{where} has unknown keys: {', '.join(unknown)}")


def _value(table: dict[str, Any], where: str, key: str) -> Any:
    if key not in table:
        raise ConfigError(f"{where}.{key} is missing")
    return table[key]


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _int(table: dict[str, Any], where: str, key: str, minimum: int,
         maximum: int = MAX_UNITS) -> int:
    value = _value(table, where, key)
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise ConfigError(f"{where}.{key} must be an integer of at least {minimum}, "
                          f"got {value!r}")
    if value > maximum:
        raise ConfigError(f"{where}.{key} must be at most {maximum}, got {value!r}")
    return value


def _number(table: dict[str, Any], where: str, key: str) -> float:
    value = _value(table, where, key)
    if (not isinstance(value, (int, float)) or isinstance(value, bool)
            or not math.isfinite(value)):
        raise ConfigError(f"{where}.{key} must be a finite number, got {value!r}")
    return value


def _string(table: dict[str, Any], where: str, key: str) -> str:
    value = _value(table, where, key)
    if not _non_empty_str(value):
        raise ConfigError(f"{where}.{key} must be a non-empty string, got {value!r}")
    return value


def _path(table: dict[str, Any], base_dir: Path, key: str) -> Path:
    value = _string(table, "files", key)
    if "\0" in value:
        raise ConfigError(f"path {value!r} contains a NUL character")
    candidate = Path(value)
    return candidate if candidate.is_absolute() else (base_dir / candidate).resolve()


def _choice(table: dict[str, Any], where: str, key: str, allowed: tuple[str, ...]) -> str:
    value = _value(table, where, key)
    if not isinstance(value, str) or value not in allowed:
        options = ", ".join(repr(option) for option in allowed)
        raise ConfigError(f"{where}.{key} must be one of {options}, got {value!r}")
    return value


def _cost(table: dict[str, Any], where: str, key: str) -> float:
    value = _number(table, where, key)
    if value < 0:
        raise ConfigError(f"{where}.{key} must be non-negative, got {value!r}")
    if value > MAX_COST_EUR:
        raise ConfigError(f"{where}.{key} must be at most {MAX_COST_EUR}, got {value!r}")
    return value


def _whole_cents(table: dict[str, Any], key: str) -> int:
    # A cost with a fraction of a cent is rejected, not rounded: rounding a holding rate of
    # 0.015 to 0.02 would silently raise the holding cost by a third.
    value = _cost(table, "costs", key)
    cents = Decimal(str(value)) * 100
    if cents != cents.to_integral_value():
        raise ConfigError(f"costs.{key} must be a whole number of cents "
                          f"(at most two decimals), got {value!r}")
    return int(cents)


def _costs(table: dict[str, Any]) -> CostSettings:
    return CostSettings(
        holding_per_unit_per_day_cents=_whole_cents(table, "holding_per_unit_per_day"),
        fixed_per_product_order_cents=_whole_cents(table, "fixed_per_product_order"),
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


def _promotion(table: dict[str, Any], days: int) -> PromotionSettings:
    product_ids = _value(table, "promotion", "product_ids")
    if not isinstance(product_ids, list) or not all(_non_empty_str(item) for item in product_ids):
        raise ConfigError("promotion.product_ids must be a list of non-empty strings, "
                          f"got {product_ids!r}")
    if not product_ids:
        raise ConfigError("promotion.product_ids must not be empty")
    if len(set(product_ids)) != len(product_ids):
        raise ConfigError(f"promotion.product_ids must not contain duplicates, got {product_ids!r}")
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
    return PromotionSettings(tuple(product_ids), start, end, discount, multiplier)
