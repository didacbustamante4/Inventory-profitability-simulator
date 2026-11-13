from __future__ import annotations

import json
from pathlib import Path

import pytest

from inventory_sim.config import ConfigError, load_config


def write_config(repo, tmp_path, name="core", *edits) -> Path:
    text = (repo / "config" / f"{name}.toml").read_text(encoding="utf-8")
    for old, new in edits:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_core_config_loads(repo):
    config = load_config(repo / "config" / "core.toml")
    assert config.source_path == (repo / "config" / "core.toml").resolve()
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
    assert config.policies.fixed_quantity_threshold == 20
    assert config.policies.fixed_quantity_quantity == 40
    assert config.policies.order_up_to_threshold == 20
    assert config.policies.order_up_to_target == 60
    assert config.extension == ""
    assert config.extension_params == {}


@pytest.mark.parametrize("name, params", [
    ("promotion", {"product_ids": ["P001", "P002"], "start_day": 15, "end_day": 30,
                   "discount_fraction": 0.10, "demand_multiplier": 1.50}),
    ("storage", {"capacity_units": 300,
                 "allocation_rules": ["product_id_ascending", "unit_margin_descending"]}),
    ("policy_tuning", {"policy": "fixed_quantity", "thresholds": [10, 20, 30],
                       "quantities": [20, 40, 60], "selection_runs": 20, "evaluation_runs": 20,
                       "selection_seed": 31001, "evaluation_seed": 41001,
                       "objective": "mean_operating_result"}),
])
def test_extension_configs_load(repo, name, params):
    config = load_config(repo / "config" / f"{name}.toml")
    assert config.extension == name
    assert config.extension_params == params


def test_paths_resolve_against_the_toml_directory_not_the_working_directory(repo, tmp_path,
                                                                            monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = load_config(str(repo / "config" / "core.toml"))
    assert config.files.products == (repo / "data" / "products.csv").resolve()


def test_absolute_paths_are_kept_and_files_need_not_exist(repo, tmp_path):
    absolute = (tmp_path / "abs.csv").as_posix()
    path = write_config(repo, tmp_path, "core", ("../data/products.csv", absolute))
    config = load_config(path)
    assert config.files.products == Path(absolute)
    assert config.files.historical_sales == (tmp_path.parent / "data" / "historical_sales.csv")
    assert not config.files.historical_sales.exists()


def test_currency_defaults_to_eur_and_unknown_keys_are_tolerated(repo, tmp_path):
    path = write_config(repo, tmp_path, "core", ('currency = "EUR"', 'note = "extra"'))
    assert load_config(path).simulation.currency == "EUR"


@pytest.mark.parametrize("value, cents", [("0.02", 2.0), ("0.1", 10.0), ("0.015", 1.5), ("0", 0.0)])
def test_holding_rate_converts_to_exact_and_possibly_fractional_cents(repo, tmp_path, value,
                                                                      cents):
    path = write_config(repo, tmp_path, "core", ("per_day = 0.02", f"per_day = {value}"))
    assert load_config(path).costs.holding_per_unit_per_day_cents == cents


@pytest.mark.parametrize("value, cents", [("0.29", 29), ("2", 200), ("0", 0), ("1.005", 101),
                                          ("1.004", 100)])
def test_fixed_order_cost_rounds_half_up_to_integer_cents(repo, tmp_path, value, cents):
    path = write_config(repo, tmp_path, "core", ("order = 1.00", f"order = {value}"))
    result = load_config(path).costs.fixed_per_product_order_cents
    assert result == cents
    assert isinstance(result, int)


def test_supplied_invalid_config_is_rejected(repo):
    with pytest.raises(ConfigError, match=r"simulation\.days must be a positive integer, got 0"):
        load_config(repo / "validation" / "invalid_config.toml")


def test_missing_file_and_directory_are_rejected(tmp_path):
    for path in (tmp_path / "nope.toml", tmp_path):
        with pytest.raises(ConfigError, match="cannot read configuration file"):
            load_config(path)


@pytest.mark.parametrize("content", [b"[files\nproducts = 1", b"days = = 3", b"\xff\xfe\x00bad"])
def test_malformed_or_non_utf8_toml_is_rejected(tmp_path, content):
    path = tmp_path / "bad.toml"
    path.write_bytes(content)
    with pytest.raises(ConfigError, match="invalid TOML"):
        load_config(path)


def test_config_with_a_byte_order_mark_loads(repo, tmp_path):
    path = tmp_path / "config.toml"
    path.write_bytes(b"\xef\xbb\xbf" + (repo / "config" / "core.toml").read_bytes())
    assert load_config(path).simulation.days == 60


FIXED = "threshold = 20\nquantity = 40"
UP_TO = "threshold = 20\ntarget = 60"
IDS = 'product_ids = ["P001", "P002"]'
RULES = 'allocation_rules = ["product_id_ascending", "unit_margin_descending"]'

REJECTED = [
    ("core", "[files]", "[filez]", r"table \[files\] is missing"),
    ("core", "[policies.order_up_to]", "[policies.other]",
     r"table \[policies\.order_up_to\] is missing"),
    ("core", 'products = "../data/products.csv"', "", r"files\.products is missing"),
    ("core", '"../data/products.csv"', '" "', r"files\.products must be a non-empty string"),
    ("core", '"../data/products.csv"', "3", r"files\.products must be a non-empty string"),
    ("core", '"../working/inventory.sqlite"', r'"inv\u0000.sqlite"', "contains a NUL character"),
    ("core", "days = 60", "days = 0", r"simulation\.days must be a positive integer, got 0"),
    ("core", "days = 60", "days = true", r"simulation\.days must be a positive integer"),
    ("core", "days = 60", "days = 60.0", r"simulation\.days must be a positive integer"),
    ("core", "days = 60", "days = 3651", r"simulation\.days must be at most 3650"),
    ("core", "seed = 2026", "seed = -1", r"simulation\.seed must be a non-negative integer"),
    ("core", "seed = 2026", f"seed = {2**63}", r"simulation\.seed must be at most"),
    ("core", '"poisson"', '"normal"', r"demand\.model must be one of 'poisson', got 'normal'"),
    ("core", '"historical_daily_mean"', '"guess"', r"demand\.mean_source must be one of"),
    ("core", "per_day = 0.02", "per_day = -0.01", r"holding_per_unit_per_day must be non-neg"),
    ("core", "per_day = 0.02", "per_day = nan", r"holding_per_unit_per_day must be a finite"),
    ("core", "per_day = 0.02", 'per_day = "0.02"', r"holding_per_unit_per_day must be a finite"),
    ("core", "per_day = 0.02", "per_day = 1e308", r"holding_per_unit_per_day must be at most"),
    ("core", "order = 1.00", "order = -1", r"fixed_per_product_order must be non-negative"),
    ("core", "order = 1.00", "order = 1000001", r"fixed_per_product_order must be at most"),
    ("core", FIXED, "threshold = -1\nquantity = 40",
     r"policies\.fixed_quantity\.threshold must be a non-negative integer"),
    ("core", FIXED, "threshold = 20\nquantity = 0",
     r"policies\.fixed_quantity\.quantity must be a positive integer"),
    ("core", FIXED, "threshold = 20\nquantity = 1000001",
     r"policies\.fixed_quantity\.quantity must be at most 1000000"),
    ("core", UP_TO, "threshold = 20\ntarget = 19",
     r"policies\.order_up_to\.target must be at least threshold \(20\), got 19"),
    ("core", 'selected = ""', 'selected = "bogus"', r"extension\.selected must be one of"),
    ("core", 'selected = ""', 'selected = "promotion"', r"table \[promotion\] is missing"),
    ("promotion", IDS, "product_ids = []", r"product_ids must contain at least 1"),
    ("promotion", IDS, 'product_ids = "P001"', r"product_ids must be a list of non-empty str"),
    ("promotion", IDS, 'product_ids = ["P001", 2]', r"product_ids must be a list of non-empty"),
    ("promotion", IDS, 'product_ids = ["P001", "P001"]', r"must not contain duplicates"),
    ("promotion", "start_day = 15", "start_day = 0", r"start_day must be a positive integer"),
    ("promotion", "end_day = 30", "end_day = 14",
     r"end_day must be between start_day \(15\) and simulation\.days \(60\), got 14"),
    ("promotion", "end_day = 30", "end_day = 61", r"end_day must be between start_day"),
    ("promotion", "fraction = 0.10", "fraction = 1.0", r"must be at least 0 and below 1"),
    ("promotion", "fraction = 0.10", "fraction = -0.1", r"must be at least 0 and below 1"),
    ("promotion", "multiplier = 1.50", "multiplier = 0", r"greater than 0 and at most 100"),
    ("promotion", "multiplier = 1.50", "multiplier = 101", r"greater than 0 and at most 100"),
    ("promotion", "multiplier = 1.50", "multiplier = inf", r"must be a finite number"),
    ("storage", "capacity_units = 300", "capacity_units = 0", r"must be a positive integer"),
    ("storage", RULES, 'allocation_rules = ["product_id_ascending"]', r"at least 2"),
    ("storage", RULES, 'allocation_rules = ["product_id_ascending", "random"]',
     r"allocation_rules must be a list of rule names"),
    ("storage", RULES, 'allocation_rules = ["product_id_ascending", "product_id_ascending"]',
     r"must not contain duplicates"),
    ("policy_tuning", 'policy = "fixed_quantity"', 'policy = "order_up_to"',
     r"policy_tuning\.policy must be one of 'fixed_quantity'"),
    ("policy_tuning", "thresholds = [10, 20, 30]", "thresholds = []", r"at least 1"),
    ("policy_tuning", "thresholds = [10, 20, 30]", "thresholds = [-1]",
     r"thresholds must be a list of distinct integers from 0 to 1000000"),
    ("policy_tuning", "thresholds = [10, 20, 30]", f"thresholds = {list(range(34))}",
     r"grid has 102 candidates, at most 100 are allowed"),
    ("policy_tuning", "quantities = [20, 40, 60]", "quantities = [0]",
     r"quantities must be a list of distinct integers from 1 to 1000000"),
    ("policy_tuning", "selection_runs = 20", "selection_runs = 0", r"must be a positive integer"),
    ("policy_tuning", "selection_runs = 20", "selection_runs = 1001", r"must be at most 1000"),
    ("policy_tuning", "evaluation_seed = 41001", "evaluation_seed = 31001", r"must differ"),
    ("policy_tuning", '"mean_operating_result"', '"total_cost"', r"objective must be one of"),
]


@pytest.mark.parametrize("name, old, new, message", REJECTED)
def test_invalid_values_are_rejected_with_a_message_naming_the_key(repo, tmp_path, name, old,
                                                                   new, message):
    path = write_config(repo, tmp_path, name, (old, new))
    with pytest.raises(ConfigError, match=message):
        load_config(path)


ACCEPTED = [
    ("core", UP_TO, "threshold = 20\ntarget = 20"),
    ("core", FIXED, "threshold = 0\nquantity = 1"),
    ("core", "per_day = 0.02", "per_day = 0"),
    ("core", "days = 60", "days = 3650"),
    ("core", "seed = 2026", f"seed = {2**63 - 1}"),
    ("promotion", "start_day = 15", "start_day = 30"),
    ("promotion", "end_day = 30", "end_day = 60"),
    ("promotion", "fraction = 0.10", "fraction = 0"),
    ("storage", RULES, 'allocation_rules = ["unit_margin_descending", "product_id_ascending"]'),
    ("policy_tuning", "thresholds = [10, 20, 30]", "thresholds = [0]"),
    ("policy_tuning", "selection_seed = 31001", "selection_seed = 0"),
]


@pytest.mark.parametrize("name, old, new", ACCEPTED)
def test_boundary_values_are_accepted(repo, tmp_path, name, old, new):
    config = load_config(write_config(repo, tmp_path, name, (old, new)))
    assert config.extension == ("" if name == "core" else name)


def test_promotion_window_is_checked_against_the_simulation_length(repo, tmp_path):
    path = write_config(repo, tmp_path, "promotion", ("days = 60", "days = 29"))
    with pytest.raises(ConfigError, match=r"simulation\.days \(29\)"):
        load_config(path)


def test_extension_table_is_ignored_when_no_extension_is_selected(repo, tmp_path):
    path = write_config(repo, tmp_path, "promotion", ('selected = "promotion"', 'selected = ""'),
                        ("start_day = 15", "start_day = -5"))
    config = load_config(path)
    assert config.extension == ""
    assert config.extension_params == {}


def test_to_json_records_the_effective_configuration(repo):
    config = load_config(repo / "config" / "promotion.toml")
    recorded = json.loads(config.to_json())
    assert recorded["simulation"] == {"days": 60, "seed": 2026, "currency": "EUR"}
    assert recorded["costs"]["fixed_per_product_order_cents"] == 100
    assert recorded["extension"] == "promotion"
    assert recorded["extension_params"]["product_ids"] == ["P001", "P002"]
    assert recorded["files"]["products"] == str(config.files.products)
