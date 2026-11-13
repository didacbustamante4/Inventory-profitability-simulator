from __future__ import annotations

import copy
import json
import math
import tomllib
from pathlib import Path

import pytest

from inventory_sim.config import ConfigError, load_config

EXTENSION_FILES = ("promotion", "storage", "policy_tuning")


def _dump_value(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and not math.isfinite(value):
        return "nan" if math.isnan(value) else ("inf" if value > 0 else "-inf")
    if isinstance(value, (int, float, str)):
        return json.dumps(value)
    if isinstance(value, list):
        return "[" + ", ".join(_dump_value(item) for item in value) + "]"
    raise TypeError(value)


def _dump_toml(data: dict, prefix: str = "") -> str:
    lines = [f"{key} = {_dump_value(value)}"
             for key, value in data.items() if not isinstance(value, dict)]
    text = "\n".join(lines) + "\n" if lines else ""
    for key, value in data.items():
        if isinstance(value, dict):
            name = f"{prefix}{key}"
            text += f"\n[{name}]\n" + _dump_toml(value, f"{name}.")
    return text


def _base(repo: Path, name: str = "core") -> dict:
    with (repo / "config" / f"{name}.toml").open("rb") as handle:
        return tomllib.load(handle)


def _write(tmp_path: Path, data: dict) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(_dump_toml(data), encoding="utf-8")
    return path


def _mutated(repo: Path, name: str, *edits) -> dict:
    data = copy.deepcopy(_base(repo, name))
    for keys, value in edits:
        node = data
        for key in keys[:-1]:
            node = node[key]
        if value is _DELETE:
            del node[keys[-1]]
        else:
            node[keys[-1]] = value
    return data


_DELETE = object()


def test_dump_toml_round_trips(repo):
    for name in ("core", *EXTENSION_FILES):
        data = _base(repo, name)
        assert tomllib.loads(_dump_toml(data)) == data


def test_core_config_loads(repo):
    config = load_config(repo / "config" / "core.toml")
    config_dir = repo / "config"
    assert config.source_path == (config_dir / "core.toml").resolve()
    assert config.files.products == (repo / "data" / "products.csv").resolve()
    assert config.files.historical_sales == (repo / "data" / "historical_sales.csv").resolve()
    assert config.files.database == (repo / "working" / "inventory.sqlite").resolve()
    assert config.files.output_directory == (repo / "results" / "core").resolve()
    assert (config.simulation.days, config.simulation.seed) == (60, 2026)
    assert config.simulation.currency == "EUR"
    assert (config.demand.model, config.demand.mean_source) == ("poisson",
                                                                "historical_daily_mean")
    assert config.costs.holding_per_unit_per_day_cents == 2.0
    assert config.costs.fixed_per_product_order_cents == 100
    assert isinstance(config.costs.fixed_per_product_order_cents, int)
    assert config.policies.fixed_quantity_threshold == 20
    assert config.policies.fixed_quantity_quantity == 40
    assert config.policies.order_up_to_threshold == 20
    assert config.policies.order_up_to_target == 60
    assert config.extension == ""
    assert config.extension_params == {}


def test_promotion_config_loads(repo):
    config = load_config(repo / "config" / "promotion.toml")
    assert config.extension == "promotion"
    assert config.extension_params == {
        "product_ids": ["P001", "P002"],
        "start_day": 15,
        "end_day": 30,
        "discount_fraction": 0.10,
        "demand_multiplier": 1.50,
    }


def test_storage_config_loads(repo):
    config = load_config(repo / "config" / "storage.toml")
    assert config.extension == "storage"
    assert config.extension_params == {
        "capacity_units": 300,
        "allocation_rules": ["product_id_ascending", "unit_margin_descending"],
    }


def test_policy_tuning_config_loads(repo):
    config = load_config(repo / "config" / "policy_tuning.toml")
    assert config.extension == "policy_tuning"
    assert config.extension_params == {
        "policy": "fixed_quantity",
        "thresholds": [10, 20, 30],
        "quantities": [20, 40, 60],
        "selection_runs": 20,
        "evaluation_runs": 20,
        "selection_seed": 31001,
        "evaluation_seed": 41001,
        "objective": "mean_operating_result",
    }


def test_paths_resolve_against_toml_directory_not_cwd(repo, tmp_path, monkeypatch):
    other = tmp_path / "elsewhere"
    other.mkdir()
    monkeypatch.chdir(other)
    config = load_config(str(repo / "config" / "core.toml"))
    assert config.files.products == (repo / "data" / "products.csv").resolve()


def test_absolute_path_is_kept(repo, tmp_path):
    absolute = str(tmp_path / "abs.csv")
    data = _mutated(repo, "core", (("files", "products"), absolute))
    assert load_config(_write(tmp_path, data)).files.products == Path(absolute)


def test_missing_data_files_are_not_an_error(repo, tmp_path):
    config = load_config(_write(tmp_path, _base(repo)))
    assert config.files.products == (tmp_path / ".." / "data" / "products.csv").resolve()
    assert not config.files.products.exists()


def test_currency_defaults_to_eur(repo, tmp_path):
    data = _mutated(repo, "core", (("simulation", "currency"), _DELETE))
    assert load_config(_write(tmp_path, data)).simulation.currency == "EUR"


def test_currency_is_kept(repo, tmp_path):
    data = _mutated(repo, "core", (("simulation", "currency"), "USD"))
    assert load_config(_write(tmp_path, data)).simulation.currency == "USD"


def test_unknown_keys_are_tolerated(repo, tmp_path):
    data = _mutated(repo, "core", (("simulation", "note"), "x"), (("extra",), {"a": 1}))
    assert load_config(_write(tmp_path, data)).simulation.days == 60


@pytest.mark.parametrize("value, cents", [
    (0.02, 2.0), (0.07, 7.0), (0.1, 10.0), (0, 0.0), (1, 100.0), (0.015, 1.5),
])
def test_holding_cost_converts_to_cents_exactly(repo, tmp_path, value, cents):
    data = _mutated(repo, "core", (("costs", "holding_per_unit_per_day"), value))
    result = load_config(_write(tmp_path, data)).costs.holding_per_unit_per_day_cents
    assert result == cents
    assert isinstance(result, float)


@pytest.mark.parametrize("value, cents", [
    (1.00, 100), (0.29, 29), (0.57, 57), (2, 200), (0, 0), (1.005, 101), (1.004, 100),
])
def test_fixed_order_cost_converts_to_cents_exactly(repo, tmp_path, value, cents):
    data = _mutated(repo, "core", (("costs", "fixed_per_product_order"), value))
    result = load_config(_write(tmp_path, data)).costs.fixed_per_product_order_cents
    assert result == cents
    assert isinstance(result, int)


def test_invalid_config_is_rejected(repo):
    with pytest.raises(ConfigError, match=r"simulation\.days must be a positive integer, got 0"):
        load_config(repo / "validation" / "invalid_config.toml")


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="cannot read configuration file"):
        load_config(tmp_path / "nope.toml")


def test_directory_instead_of_file(tmp_path):
    with pytest.raises(ConfigError, match="cannot read configuration file"):
        load_config(tmp_path)


@pytest.mark.parametrize("text", ["[files\nproducts = 1", "days = = 3", "key = 'unclosed"])
def test_malformed_toml(tmp_path, text):
    path = tmp_path / "bad.toml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError, match="invalid TOML"):
        load_config(path)


def test_non_utf8_file(tmp_path):
    path = tmp_path / "bad.toml"
    path.write_bytes(b"\xff\xfe\x00bad")
    with pytest.raises(ConfigError, match="invalid TOML"):
        load_config(path)


CORE_CASES = [
    ((("files",), _DELETE), r"table \[files\] is missing"),
    ((("simulation",), _DELETE), r"table \[simulation\] is missing"),
    ((("demand",), _DELETE), r"table \[demand\] is missing"),
    ((("costs",), _DELETE), r"table \[costs\] is missing"),
    ((("policies",), _DELETE), r"table \[policies\.fixed_quantity\] is missing"),
    ((("policies", "order_up_to"), _DELETE), r"table \[policies\.order_up_to\] is missing"),
    ((("extension",), _DELETE), r"table \[extension\] is missing"),
    ((("files",), 5), r"table \[files\] is missing"),
    ((("files", "products"), _DELETE), r"files\.products is missing"),
    ((("files", "database"), _DELETE), r"files\.database is missing"),
    ((("files", "products"), ""), r"files\.products must be a non-empty string"),
    ((("files", "output_directory"), "  "), r"files\.output_directory must be a non-empty"),
    ((("files", "historical_sales"), 3), r"files\.historical_sales must be a non-empty string"),
    ((("simulation", "days"), _DELETE), r"simulation\.days is missing"),
    ((("simulation", "days"), 0), r"simulation\.days must be a positive integer, got 0"),
    ((("simulation", "days"), -3), r"simulation\.days must be a positive integer, got -3"),
    ((("simulation", "days"), "60"), r"simulation\.days must be a positive integer, got '60'"),
    ((("simulation", "days"), 60.0), r"simulation\.days must be a positive integer"),
    ((("simulation", "days"), True), r"simulation\.days must be a positive integer, got True"),
    ((("simulation", "seed"), -1), r"simulation\.seed must be a non-negative integer, got -1"),
    ((("simulation", "seed"), True), r"simulation\.seed must be a non-negative integer"),
    ((("simulation", "seed"), 1.5), r"simulation\.seed must be a non-negative integer"),
    ((("simulation", "seed"), _DELETE), r"simulation\.seed is missing"),
    ((("simulation", "currency"), ""), r"simulation\.currency must be a non-empty string"),
    ((("simulation", "currency"), 5), r"simulation\.currency must be a non-empty string"),
    ((("demand", "model"), "normal"), r"demand\.model must be one of 'poisson', got 'normal'"),
    ((("demand", "model"), _DELETE), r"demand\.model is missing"),
    ((("demand", "mean_source"), "other"), r"demand\.mean_source must be one of"),
    ((("demand", "mean_source"), 1), r"demand\.mean_source must be one of"),
    ((("costs", "holding_per_unit_per_day"), -0.01),
     r"costs\.holding_per_unit_per_day must be non-negative"),
    ((("costs", "holding_per_unit_per_day"), "0.02"),
     r"costs\.holding_per_unit_per_day must be a finite number"),
    ((("costs", "holding_per_unit_per_day"), True),
     r"costs\.holding_per_unit_per_day must be a finite number"),
    ((("costs", "holding_per_unit_per_day"), float("inf")),
     r"costs\.holding_per_unit_per_day must be a finite"),
    ((("costs", "holding_per_unit_per_day"), float("nan")),
     r"costs\.holding_per_unit_per_day must be a finite"),
    ((("costs", "holding_per_unit_per_day"), _DELETE),
     r"costs\.holding_per_unit_per_day is missing"),
    ((("costs", "fixed_per_product_order"), -1),
     r"costs\.fixed_per_product_order must be non-negative"),
    ((("costs", "fixed_per_product_order"), False),
     r"costs\.fixed_per_product_order must be a finite number"),
    ((("costs", "fixed_per_product_order"), _DELETE), r"costs\.fixed_per_product_order is missing"),
    ((("policies", "fixed_quantity", "threshold"), -1),
     r"policies\.fixed_quantity\.threshold must be a non-negative integer"),
    ((("policies", "fixed_quantity", "threshold"), True),
     r"policies\.fixed_quantity\.threshold must be a non-negative integer"),
    ((("policies", "fixed_quantity", "threshold"), _DELETE),
     r"policies\.fixed_quantity\.threshold is missing"),
    ((("policies", "fixed_quantity", "quantity"), 0),
     r"policies\.fixed_quantity\.quantity must be a positive integer, got 0"),
    ((("policies", "fixed_quantity", "quantity"), 2.5),
     r"policies\.fixed_quantity\.quantity must be a positive integer"),
    ((("policies", "order_up_to", "threshold"), -5),
     r"policies\.order_up_to\.threshold must be a non-negative integer"),
    ((("policies", "order_up_to", "target"), 19),
     r"policies\.order_up_to\.target must be at least threshold \(20\), got 19"),
    ((("policies", "order_up_to", "target"), "60"),
     r"policies\.order_up_to\.target must be a non-negative integer"),
    ((("policies", "order_up_to", "target"), True),
     r"policies\.order_up_to\.target must be a non-negative integer"),
    ((("policies", "order_up_to", "target"), _DELETE), r"policies\.order_up_to\.target is missing"),
    ((("extension", "selected"), "bogus"),
     r"extension\.selected must be one of .*'promotion'.*got 'bogus'"),
    ((("extension", "selected"), 3), r"extension\.selected must be one of"),
    ((("extension", "selected"), _DELETE), r"extension\.selected is missing"),
    ((("extension", "selected"), "promotion"), r"table \[promotion\] is missing"),
    ((("extension", "selected"), "storage"), r"table \[storage\] is missing"),
    ((("extension", "selected"), "policy_tuning"), r"table \[policy_tuning\] is missing"),
]


@pytest.mark.parametrize("edit, message", CORE_CASES)
def test_core_config_rejects_bad_values(repo, tmp_path, edit, message):
    path = _write(tmp_path, _mutated(repo, "core", edit))
    with pytest.raises(ConfigError, match=message):
        load_config(path)


def test_equal_order_up_to_target_and_threshold_is_allowed(repo, tmp_path):
    data = _mutated(repo, "core", (("policies", "order_up_to", "target"), 20))
    assert load_config(_write(tmp_path, data)).policies.order_up_to_target == 20


def test_zero_thresholds_and_costs_are_allowed(repo, tmp_path):
    data = _mutated(repo, "core",
                    (("simulation", "seed"), 0),
                    (("costs", "holding_per_unit_per_day"), 0),
                    (("policies", "fixed_quantity", "threshold"), 0),
                    (("policies", "order_up_to", "threshold"), 0))
    config = load_config(_write(tmp_path, data))
    assert config.simulation.seed == 0
    assert config.costs.holding_per_unit_per_day_cents == 0.0
    assert config.policies.fixed_quantity_threshold == 0


PROMOTION_CASES = [
    (("product_ids",), _DELETE, r"promotion\.product_ids is missing"),
    (("product_ids",), [], r"promotion\.product_ids must contain at least 1"),
    (("product_ids",), "P001", r"promotion\.product_ids must be a list of non-empty strings"),
    (("product_ids",), ["P001", ""], r"promotion\.product_ids must be a list of non-empty strings"),
    (("product_ids",), ["P001", 2], r"promotion\.product_ids must be a list of non-empty strings"),
    (("product_ids",), ["P001", "P001"], r"promotion\.product_ids must not contain duplicates"),
    (("start_day",), 0, r"promotion\.start_day must be a positive integer, got 0"),
    (("start_day",), True, r"promotion\.start_day must be a positive integer"),
    (("start_day",), _DELETE, r"promotion\.start_day is missing"),
    (("end_day",), 14,
     r"promotion\.end_day must be between start_day \(15\) and simulation\.days \(60\), got 14"),
    (("end_day",), 61,
     r"promotion\.end_day must be between start_day \(15\) and simulation\.days \(60\), got 61"),
    (("end_day",), 30.0, r"promotion\.end_day must be a positive integer"),
    (("end_day",), _DELETE, r"promotion\.end_day is missing"),
    (("discount_fraction",), 1, r"promotion\.discount_fraction must be at least 0 and below 1"),
    (("discount_fraction",), -0.1, r"promotion\.discount_fraction must be at least 0 and below 1"),
    (("discount_fraction",), True, r"promotion\.discount_fraction must be a finite number"),
    (("discount_fraction",), "0.1", r"promotion\.discount_fraction must be a finite number"),
    (("demand_multiplier",), 0, r"promotion\.demand_multiplier must be greater than 0"),
    (("demand_multiplier",), -1.5, r"promotion\.demand_multiplier must be greater than 0"),
    (("demand_multiplier",), float("inf"), r"promotion\.demand_multiplier must be a finite number"),
    (("demand_multiplier",), _DELETE, r"promotion\.demand_multiplier is missing"),
]


@pytest.mark.parametrize("keys, value, message", PROMOTION_CASES)
def test_promotion_rejects_bad_values(repo, tmp_path, keys, value, message):
    path = _write(tmp_path, _mutated(repo, "promotion", (("promotion", *keys), value)))
    with pytest.raises(ConfigError, match=message):
        load_config(path)


@pytest.mark.parametrize("edits", [
    [(("promotion", "start_day"), 1), (("promotion", "end_day"), 60)],
    [(("promotion", "start_day"), 30), (("promotion", "end_day"), 30)],
    [(("promotion", "discount_fraction"), 0)],
    [(("promotion", "discount_fraction"), 0.99)],
    [(("promotion", "demand_multiplier"), 0.01)],
    [(("promotion", "product_ids"), ["P001"])],
])
def test_promotion_accepts_boundary_values(repo, tmp_path, edits):
    data = _mutated(repo, "promotion", *edits)
    config = load_config(_write(tmp_path, data))
    for (_, key), value in edits:
        assert config.extension_params[key] == value


def test_promotion_end_day_depends_on_simulation_days(repo, tmp_path):
    data = _mutated(repo, "promotion", (("simulation", "days"), 20), (("promotion", "end_day"), 30))
    with pytest.raises(ConfigError, match=r"promotion\.end_day must be between"):
        load_config(_write(tmp_path, data))


STORAGE_CASES = [
    (("capacity_units",), _DELETE, r"storage\.capacity_units is missing"),
    (("capacity_units",), 0, r"storage\.capacity_units must be a positive integer, got 0"),
    (("capacity_units",), -5, r"storage\.capacity_units must be a positive integer"),
    (("capacity_units",), True, r"storage\.capacity_units must be a positive integer"),
    (("capacity_units",), 300.0, r"storage\.capacity_units must be a positive integer"),
    (("allocation_rules",), _DELETE, r"storage\.allocation_rules is missing"),
    (("allocation_rules",), ["product_id_ascending"],
     r"storage\.allocation_rules must contain at least 2"),
    (("allocation_rules",), [], r"storage\.allocation_rules must contain at least 2"),
    (("allocation_rules",), ["product_id_ascending", "product_id_ascending"],
     r"storage\.allocation_rules must not contain duplicates"),
    (("allocation_rules",), ["product_id_ascending", "random"],
     r"storage\.allocation_rules must be a list of rule names"),
    (("allocation_rules",), "product_id_ascending",
     r"storage\.allocation_rules must be a list of rule names"),
    (("allocation_rules",), ["product_id_ascending", 1],
     r"storage\.allocation_rules must be a list of rule names"),
]


@pytest.mark.parametrize("keys, value, message", STORAGE_CASES)
def test_storage_rejects_bad_values(repo, tmp_path, keys, value, message):
    path = _write(tmp_path, _mutated(repo, "storage", (("storage", *keys), value)))
    with pytest.raises(ConfigError, match=message):
        load_config(path)


def test_storage_accepts_reversed_rule_order(repo, tmp_path):
    rules = ["unit_margin_descending", "product_id_ascending"]
    data = _mutated(repo, "storage", (("storage", "allocation_rules"), rules),
                    (("storage", "capacity_units"), 1))
    config = load_config(_write(tmp_path, data))
    assert config.extension_params["allocation_rules"] == rules
    assert config.extension_params["capacity_units"] == 1


TUNING_CASES = [
    (("policy",), "order_up_to", r"policy_tuning\.policy must be one of 'fixed_quantity'"),
    (("policy",), _DELETE, r"policy_tuning\.policy is missing"),
    (("thresholds",), [], r"policy_tuning\.thresholds must contain at least 1"),
    (("thresholds",), [10, 10], r"policy_tuning\.thresholds must not contain duplicates"),
    (("thresholds",), [-1, 10],
     r"policy_tuning\.thresholds must be a list of distinct integers from 0 to"),
    (("thresholds",), [True, 10],
     r"policy_tuning\.thresholds must be a list of distinct integers from 0 to"),
    (("thresholds",), [1.5],
     r"policy_tuning\.thresholds must be a list of distinct integers from 0 to"),
    (("thresholds",), 10, r"policy_tuning\.thresholds must be a list"),
    (("thresholds",), _DELETE, r"policy_tuning\.thresholds is missing"),
    (("quantities",), [], r"policy_tuning\.quantities must contain at least 1"),
    (("quantities",), [20, 20], r"policy_tuning\.quantities must not contain duplicates"),
    (("quantities",), [0, 20],
     r"policy_tuning\.quantities must be a list of distinct integers from 1 to"),
    (("quantities",), [False],
     r"policy_tuning\.quantities must be a list of distinct integers from 1 to"),
    (("quantities",), _DELETE, r"policy_tuning\.quantities is missing"),
    (("selection_runs",), 0, r"policy_tuning\.selection_runs must be a positive integer, got 0"),
    (("selection_runs",), True, r"policy_tuning\.selection_runs must be a positive integer"),
    (("selection_runs",), _DELETE, r"policy_tuning\.selection_runs is missing"),
    (("evaluation_runs",), -2, r"policy_tuning\.evaluation_runs must be a positive integer"),
    (("evaluation_runs",), "20", r"policy_tuning\.evaluation_runs must be a positive integer"),
    (("selection_seed",), -1, r"policy_tuning\.selection_seed must be a non-negative integer"),
    (("selection_seed",), True, r"policy_tuning\.selection_seed must be a non-negative integer"),
    (("evaluation_seed",), -1, r"policy_tuning\.evaluation_seed must be a non-negative integer"),
    (("evaluation_seed",), _DELETE, r"policy_tuning\.evaluation_seed is missing"),
    (("evaluation_seed",), 31001,
     r"policy_tuning\.selection_seed and policy_tuning\.evaluation_seed must differ"),
    (("objective",), "total_cost",
     r"policy_tuning\.objective must be one of 'mean_operating_result'"),
    (("objective",), _DELETE, r"policy_tuning\.objective is missing"),
]


@pytest.mark.parametrize("keys, value, message", TUNING_CASES)
def test_policy_tuning_rejects_bad_values(repo, tmp_path, keys, value, message):
    path = _write(tmp_path, _mutated(repo, "policy_tuning", (("policy_tuning", *keys), value)))
    with pytest.raises(ConfigError, match=message):
        load_config(path)


def test_policy_tuning_accepts_zero_seed_and_single_candidates(repo, tmp_path):
    data = _mutated(repo, "policy_tuning",
                    (("policy_tuning", "selection_seed"), 0),
                    (("policy_tuning", "thresholds"), [0]),
                    (("policy_tuning", "quantities"), [1]),
                    (("policy_tuning", "selection_runs"), 1))
    params = load_config(_write(tmp_path, data)).extension_params
    assert (params["selection_seed"], params["thresholds"], params["quantities"]) == (0, [0], [1])


def test_extension_table_is_ignored_for_core(repo, tmp_path):
    data = _mutated(repo, "core", (("promotion",), {"start_day": "garbage"}))
    config = load_config(_write(tmp_path, data))
    assert config.extension == ""
    assert config.extension_params == {}


def test_extension_params_is_a_copy_of_plain_dict(repo):
    config = load_config(repo / "config" / "storage.toml")
    assert type(config.extension_params) is dict


def test_to_json_records_the_effective_configuration(repo):
    config = load_config(repo / "config" / "promotion.toml")
    recorded = json.loads(config.to_json())
    assert recorded["simulation"] == {"days": 60, "seed": 2026, "currency": "EUR"}
    assert recorded["costs"]["fixed_per_product_order_cents"] == 100
    assert recorded["extension"] == "promotion"
    assert recorded["extension_params"]["product_ids"] == ["P001", "P002"]
    assert recorded["files"]["products"] == str(config.files.products)


UPPER_BOUND_CASES = [
    ("core", ("simulation", "days"), 3651, r"simulation\.days must be at most 3650"),
    ("core", ("simulation", "seed"), 2**63, r"simulation\.seed must be at most"),
    ("core", ("policies", "fixed_quantity", "quantity"), 1_000_001,
     r"policies\.fixed_quantity\.quantity must be at most 1000000"),
    ("core", ("policies", "order_up_to", "target"), 10**23,
     r"policies\.order_up_to\.target must be at most 1000000"),
    ("core", ("costs", "holding_per_unit_per_day"), 1e308,
     r"costs\.holding_per_unit_per_day must be at most 1000000"),
    ("core", ("costs", "fixed_per_product_order"), 1_000_001,
     r"costs\.fixed_per_product_order must be at most 1000000"),
    ("promotion", ("promotion", "demand_multiplier"), 101,
     r"promotion\.demand_multiplier must be greater than 0 and at most 100"),
    ("storage", ("storage", "capacity_units"), 1_000_001,
     r"storage\.capacity_units must be at most 1000000"),
    ("policy_tuning", ("policy_tuning", "selection_runs"), 1001,
     r"policy_tuning\.selection_runs must be at most 1000"),
    ("policy_tuning", ("policy_tuning", "evaluation_runs"), 10**9,
     r"policy_tuning\.evaluation_runs must be at most 1000"),
    ("policy_tuning", ("policy_tuning", "quantities"), [1_000_001],
     r"policy_tuning\.quantities must be a list of distinct integers from 1 to 1000000"),
    ("policy_tuning", ("policy_tuning", "thresholds"), list(range(34)),
     r"policy_tuning grid has 102 candidates, at most 100 are allowed"),
]


@pytest.mark.parametrize("name, keys, value, message", UPPER_BOUND_CASES)
def test_values_above_the_limits_are_rejected(repo, tmp_path, name, keys, value, message):
    path = _write(tmp_path, _mutated(repo, name, (keys, value)))
    with pytest.raises(ConfigError, match=message):
        load_config(path)


def test_values_at_the_limits_are_accepted(repo, tmp_path):
    data = _mutated(repo, "core", (("simulation", "days"), 3650),
                    (("simulation", "seed"), 2**63 - 1),
                    (("costs", "fixed_per_product_order"), 1_000_000))
    config = load_config(_write(tmp_path, data))
    assert config.simulation.days == 3650
    assert config.simulation.seed == 2**63 - 1
    assert config.costs.fixed_per_product_order_cents == 100_000_000


def test_config_with_a_byte_order_mark_loads(repo, tmp_path):
    path = tmp_path / "config.toml"
    path.write_bytes(b"\xef\xbb\xbf" + (repo / "config" / "core.toml").read_bytes())
    assert load_config(path).simulation.days == 60


def test_path_with_a_nul_character_is_rejected(repo, tmp_path):
    path = _write(tmp_path, _mutated(repo, "core", (("files", "database"), "inv\0.sqlite")))
    with pytest.raises(ConfigError, match="contains a NUL character"):
        load_config(path)
