import json
import math
import tomllib
from collections import namedtuple
from decimal import Decimal
from pathlib import Path

from inventory_sim.models import MAX_UNITS
from inventory_sim.money import MAX_MONEY_CENTS

EXTENSIONS = ("", "promotion", "policy_tuning")
MAX_DAYS = 3650
MAX_SEED = 2**63 - 1
MAX_COST_EUR = MAX_MONEY_CENTS // 100
MAX_DEMAND_MULTIPLIER = 100
MAX_TUNING_CANDIDATES = 25
MAX_TUNING_RUNS = 50
ALLOWED_KEYS = {
    "": {"files", "simulation", "demand", "costs", "policies", "extension", "promotion",
         "policy_tuning"},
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
    "policy_tuning": {"policy", "thresholds", "quantities", "selection_runs",
                      "evaluation_runs", "selection_seed", "evaluation_seed", "objective"},
}


class ConfigError(ValueError):
    """The configuration file is missing keys or has invalid values."""


# The input, database and output paths, already resolved.
FilePaths = namedtuple("FilePaths", ["products", "historical_sales", "database",
                                     "output_directory"])

# The simulation length, random seed and currency.
SimulationSettings = namedtuple("SimulationSettings", ["days", "seed", "currency"])

# How demand is generated.
DemandSettings = namedtuple("DemandSettings", ["model", "mean_source"])

# The holding cost per unit per day and the fixed cost per order, in cents.
CostSettings = namedtuple("CostSettings", ["holding_per_unit_per_day_cents",
                                           "fixed_per_product_order_cents"])

# The parameters of the two replenishment policies.
PolicySettings = namedtuple("PolicySettings", ["fixed_quantity_threshold",
                                               "fixed_quantity_quantity",
                                               "order_up_to_threshold", "order_up_to_target"])

# The [promotion] table, already validated against the simulation length.
# product_ids is a tuple of strings.
PromotionSettings = namedtuple("PromotionSettings", ["product_ids", "start_day", "end_day",
                                                     "discount_fraction", "demand_multiplier"])

# Settings for choosing a fixed-quantity policy on one demand set and checking it on another.
TuningSettings = namedtuple("TuningSettings", ["policy", "thresholds", "quantities",
                                             "selection_runs", "evaluation_runs",
                                             "selection_seed", "evaluation_seed", "objective"])


class Config:
    """The validated configuration file; only the selected extension has settings."""

    def __init__(self, source_path: Path, files: FilePaths, simulation: SimulationSettings,
                 demand: DemandSettings, costs: CostSettings, policies: PolicySettings,
                 extension: str, promotion: PromotionSettings | None = None,
                 policy_tuning: TuningSettings | None = None) -> None:
        self.source_path = source_path
        self.files = files
        self.simulation = simulation
        self.demand = demand
        self.costs = costs
        self.policies = policies
        self.extension = extension
        self.promotion = promotion
        self.policy_tuning = policy_tuning

    def to_json(self) -> str:
        """The effective configuration as JSON text, to be stored with each simulation run."""
        promotion = None
        if self.promotion is not None:
            promotion = {
                "product_ids": self.promotion.product_ids,
                "start_day": self.promotion.start_day,
                "end_day": self.promotion.end_day,
                "discount_fraction": self.promotion.discount_fraction,
                "demand_multiplier": self.promotion.demand_multiplier,
            }
        data = {
            "source_path": str(self.source_path),
            "files": {
                "products": str(self.files.products),
                "historical_sales": str(self.files.historical_sales),
                "database": str(self.files.database),
                "output_directory": str(self.files.output_directory),
            },
            "simulation": {
                "days": self.simulation.days,
                "seed": self.simulation.seed,
                "currency": self.simulation.currency,
            },
            "demand": {
                "model": self.demand.model,
                "mean_source": self.demand.mean_source,
            },
            "costs": {
                "holding_per_unit_per_day_cents": self.costs.holding_per_unit_per_day_cents,
                "fixed_per_product_order_cents": self.costs.fixed_per_product_order_cents,
            },
            "policies": {
                "fixed_quantity_threshold": self.policies.fixed_quantity_threshold,
                "fixed_quantity_quantity": self.policies.fixed_quantity_quantity,
                "order_up_to_threshold": self.policies.order_up_to_threshold,
                "order_up_to_target": self.policies.order_up_to_target,
            },
            "extension": self.extension,
            "promotion": promotion,
        }
        if self.policy_tuning is not None:
            data["policy_tuning"] = {
                "policy": self.policy_tuning.policy,
                "thresholds": self.policy_tuning.thresholds,
                "quantities": self.policy_tuning.quantities,
                "selection_runs": self.policy_tuning.selection_runs,
                "evaluation_runs": self.policy_tuning.evaluation_runs,
                "selection_seed": self.policy_tuning.selection_seed,
                "evaluation_seed": self.policy_tuning.evaluation_seed,
                "objective": self.policy_tuning.objective,
            }
        return json.dumps(data, sort_keys=True)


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
    policy_tuning = None
    if extension == "policy_tuning" or "policy_tuning" in data:
        policy_tuning = _policy_tuning(_table(data, "policy_tuning"))
    if extension != "policy_tuning":
        policy_tuning = None
    currency = "EUR"
    if "currency" in simulation:
        currency = _choice(simulation, "simulation", "currency", ("EUR",))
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
            currency=currency,
        ),
        demand=DemandSettings(
            model=_choice(demand, "demand", "model", ("poisson",)),
            mean_source=_choice(demand, "demand", "mean_source", ("historical_daily_mean",)),
        ),
        costs=_costs(costs),
        policies=_policies(fixed_quantity, order_up_to),
        extension=extension,
        promotion=promotion,
        policy_tuning=policy_tuning,
    )


def _read_toml(source: Path) -> dict:
    try:
        return tomllib.loads(source.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise ConfigError(f"cannot read configuration file {source}: {exc.strerror}") from exc
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ConfigError(f"invalid TOML in {source}: {exc}") from exc


def _table(data: dict, path: str) -> dict:
    current_table = data
    for part in path.split("."):
        if isinstance(current_table, dict):
            current_table = current_table.get(part)
        else:
            current_table = None
    if not isinstance(current_table, dict):
        raise ConfigError(f"table [{path}] is missing or is not a table")
    _check_keys(current_table, path)
    return current_table


def _check_keys(table: dict, path: str) -> None:
    unknown = sorted(set(table) - ALLOWED_KEYS[path])
    if unknown:
        where = "the configuration file"
        if path:
            where = f"table [{path}]"
        raise ConfigError(f"{where} has unknown keys: {', '.join(unknown)}")


def _value(table: dict, where: str, key: str) -> object:
    if key not in table:
        raise ConfigError(f"{where}.{key} is missing")
    return table[key]


def _non_empty_str(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _int(table: dict, where: str, key: str, minimum: int,
         maximum: int = MAX_UNITS) -> int:
    value = _value(table, where, key)
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise ConfigError(f"{where}.{key} must be an integer of at least {minimum}, "
                          f"got {value!r}")
    if value > maximum:
        raise ConfigError(f"{where}.{key} must be at most {maximum}, got {value!r}")
    return value


def _number(table: dict, where: str, key: str) -> int | float:
    value = _value(table, where, key)
    if (not isinstance(value, (int, float)) or isinstance(value, bool)
            or not math.isfinite(value)):
        raise ConfigError(f"{where}.{key} must be a finite number, got {value!r}")
    return value


def _string(table: dict, where: str, key: str) -> str:
    value = _value(table, where, key)
    if not _non_empty_str(value):
        raise ConfigError(f"{where}.{key} must be a non-empty string, got {value!r}")
    return value


def _path(table: dict, base_dir: Path, key: str) -> Path:
    value = _string(table, "files", key)
    if "\0" in value:
        raise ConfigError(f"path {value!r} contains a NUL character")
    candidate = Path(value)
    if candidate.is_absolute():
        return candidate
    return (base_dir / candidate).resolve()


def _choice(table: dict, where: str, key: str, allowed: tuple[str, ...]) -> str:
    value = _value(table, where, key)
    if not isinstance(value, str) or value not in allowed:
        options = ", ".join(repr(option) for option in allowed)
        raise ConfigError(f"{where}.{key} must be one of {options}, got {value!r}")
    return value


def _whole_cents(table: dict, key: str) -> int:
    value = _number(table, "costs", key)
    if value < 0:
        raise ConfigError(f"costs.{key} must be non-negative, got {value!r}")
    if value > MAX_COST_EUR:
        raise ConfigError(f"costs.{key} must be at most {MAX_COST_EUR}, got {value!r}")
    # A cost with a fraction of a cent is rejected
    cents = Decimal(str(value)) * 100
    if cents != cents.to_integral_value():
        raise ConfigError(f"costs.{key} must be a whole number of cents "
                          f"(at most two decimals), got {value!r}")
    return int(cents)


def _costs(table: dict) -> CostSettings:
    return CostSettings(
        holding_per_unit_per_day_cents=_whole_cents(table, "holding_per_unit_per_day"),
        fixed_per_product_order_cents=_whole_cents(table, "fixed_per_product_order"),
    )


def _policies(fixed_quantity: dict, order_up_to: dict) -> PolicySettings:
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


def _promotion(table: dict, days: int) -> PromotionSettings:
    product_ids = _value(table, "promotion", "product_ids")
    if not isinstance(product_ids, list):
        raise ConfigError("promotion.product_ids must be a list of non-empty strings, "
                          f"got {product_ids!r}")
    for product_id in product_ids:
        if not _non_empty_str(product_id):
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
    if not 1 <= multiplier <= MAX_DEMAND_MULTIPLIER:
        raise ConfigError(f"promotion.demand_multiplier must be at least 1 and at most "
                          f"{MAX_DEMAND_MULTIPLIER}, got {multiplier!r}")
    return PromotionSettings(tuple(product_ids), start, end, discount, multiplier)


def _tuning_values(table: dict, key: str, minimum: int) -> tuple[int, ...]:
    values = _value(table, "policy_tuning", key)
    if not isinstance(values, list) or not values:
        raise ConfigError(f"policy_tuning.{key} must be a non-empty list of integers")
    for value in values:
        if not isinstance(value, int) or isinstance(value, bool) or not minimum <= value <= MAX_UNITS:
            raise ConfigError(f"policy_tuning.{key} must contain integers from "
                              f"{minimum} to {MAX_UNITS}")
    if len(set(values)) != len(values):
        raise ConfigError(f"policy_tuning.{key} must not contain duplicates")
    return tuple(sorted(values))


def _policy_tuning(table: dict) -> TuningSettings:
    policy = _choice(table, "policy_tuning", "policy", ("fixed_quantity",))
    thresholds = _tuning_values(table, "thresholds", 0)
    quantities = _tuning_values(table, "quantities", 1)
    if len(thresholds) * len(quantities) > MAX_TUNING_CANDIDATES:
        raise ConfigError(f"policy_tuning grid must contain at most "
                          f"{MAX_TUNING_CANDIDATES} candidates")
    selection_runs = _int(table, "policy_tuning", "selection_runs", 1, MAX_TUNING_RUNS)
    evaluation_runs = _int(table, "policy_tuning", "evaluation_runs", 1, MAX_TUNING_RUNS)
    selection_seed = _int(table, "policy_tuning", "selection_seed", 0, MAX_SEED)
    evaluation_seed = _int(table, "policy_tuning", "evaluation_seed", 0, MAX_SEED)
    if selection_seed == evaluation_seed:
        raise ConfigError("policy_tuning.selection_seed and evaluation_seed must differ")
    objective = _choice(table, "policy_tuning", "objective", ("mean_operating_result",))
    return TuningSettings(policy, thresholds, quantities, selection_runs, evaluation_runs,
                          selection_seed, evaluation_seed, objective)
