import json
from pathlib import Path

import pytest

from inventory_sim.config import ConfigError, TuningSettings, load_config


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
    assert config.costs.holding_per_unit_per_day_cents == 2
    assert config.costs.fixed_per_product_order_cents == 100
    assert config.policies.fixed_quantity_threshold == 20
    assert config.policies.fixed_quantity_quantity == 40
    assert config.policies.order_up_to_threshold == 20
    assert config.policies.order_up_to_target == 60
    assert config.extension == ""


def test_policy_tuning_config_loads(repo):
    config = load_config(repo / "config" / "policy_tuning.toml")
    assert config.extension == "policy_tuning"
    assert config.policy_tuning == TuningSettings(
        (10, 20, 30), (20, 40, 60), (10, 20, 30), (40, 60, 80),
        20, 20, 31001, 41001,
        "mean_operating_result")
    recorded = json.loads(config.to_json())
    assert recorded["policy_tuning"]["selection_seed"] == 31001


@pytest.mark.parametrize("old, new, message", [
    ("fixed_thresholds = [10, 20, 30]", "fixed_thresholds = []", "non-empty list"),
    ("fixed_thresholds = [10, 20, 30]", "fixed_thresholds = [10, 10]", "duplicates"),
    ("fixed_quantities = [20, 40, 60]", "fixed_quantities = [20, true]", "must contain integers"),
    ("fixed_quantities = [20, 40, 60]", "fixed_quantities = [0]", "must contain integers"),
    ("up_to_targets = [40, 60, 80]", "up_to_targets = [10]", "at least every"),
    ("up_to_thresholds = [10, 20, 30]", "up_to_thresholds = [5, 10, 15, 20, 25, 30]",
     "at most 25 candidates"),
    ("selection_runs = 20", "selection_runs = 0", "selection_runs must be an integer"),
    ("evaluation_runs = 20", "evaluation_runs = 51", "evaluation_runs must be at most"),
    ("evaluation_seed = 41001", "evaluation_seed = 31001", "must differ"),
    ('objective = "mean_operating_result"', 'objective = "revenue"', "must be one of"),
])
def test_invalid_tuning_settings_are_rejected(repo, tmp_path, old, new, message):
    path = write_config(repo, tmp_path, "policy_tuning", (old, new))
    with pytest.raises(ConfigError, match=message):
        load_config(path)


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


def test_currency_defaults_to_eur(repo, tmp_path):
    path = write_config(repo, tmp_path, "core", ('currency = "EUR"', ''))
    assert load_config(path).simulation.currency == "EUR"


@pytest.mark.parametrize("old, new, message", [
    ('currency = "EUR"', 'curency = "USD"', r"table \[simulation\] has unknown keys: curency"),
    ("quantity = 40", "quantity = 40\nsize = 1",
     r"table \[policies.fixed_quantity\] has unknown keys: size"),
    ("[extension]", "[extra]\nnote = 1\n[extension]",
     r"the configuration file has unknown keys: extra"),
    ("[extension]", "[promotion]\nstart_day = 1\n[extension]",
     r"the configuration file has unknown keys: promotion"),
])
def test_unknown_keys_are_rejected(repo, tmp_path, old, new, message):
    path = write_config(repo, tmp_path, "core", (old, new))
    with pytest.raises(ConfigError, match=message):
        load_config(path)


@pytest.mark.parametrize("value, cents", [("0.02", 2), ("0.1", 10), ("0.29", 29), ("3", 300),
                                          ("0", 0)])
def test_holding_rate_converts_to_integer_cents(repo, tmp_path, value, cents):
    path = write_config(repo, tmp_path, "core", ("per_day = 0.02", f"per_day = {value}"))
    result = load_config(path).costs.holding_per_unit_per_day_cents
    assert result == cents
    assert isinstance(result, int)


@pytest.mark.parametrize("value", ["0.015", "0.007", "0.0001"])
def test_holding_rate_with_a_fraction_of_a_cent_is_rejected(repo, tmp_path, value):
    path = write_config(repo, tmp_path, "core", ("per_day = 0.02", f"per_day = {value}"))
    with pytest.raises(ConfigError, match="holding_per_unit_per_day must be a whole number"):
        load_config(path)


def test_currency_other_than_eur_is_rejected(repo, tmp_path):
    path = write_config(repo, tmp_path, "core", ('currency = "EUR"', 'currency = "USD"'))
    with pytest.raises(ConfigError, match="simulation.currency must be one of 'EUR'"):
        load_config(path)


@pytest.mark.parametrize("value, cents", [("0.29", 29), ("2", 200), ("0", 0)])
def test_fixed_order_cost_converts_to_integer_cents(repo, tmp_path, value, cents):
    path = write_config(repo, tmp_path, "core", ("order = 1.00", f"order = {value}"))
    result = load_config(path).costs.fixed_per_product_order_cents
    assert result == cents
    assert isinstance(result, int)


@pytest.mark.parametrize("value", ["1.005", "1.004"])
def test_fixed_order_cost_with_a_fraction_of_a_cent_is_rejected(repo, tmp_path, value):
    path = write_config(repo, tmp_path, "core", ("order = 1.00", f"order = {value}"))
    with pytest.raises(ConfigError, match="fixed_per_product_order must be a whole number"):
        load_config(path)


def test_supplied_invalid_config_is_rejected(repo):
    with pytest.raises(ConfigError, match=r"simulation\.days must be an integer of at least 1, got 0"):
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

REJECTED = [
    ("core", "[files]", "[filez]", r"the configuration file has unknown keys: filez"),
    ("core", "[policies.order_up_to]", "[policies.other]",
     r"table \[policies\] has unknown keys: other"),
    ("core", 'products = "../data/products.csv"', "", r"files\.products is missing"),
    ("core", '"../data/products.csv"', '" "', r"files\.products must be a non-empty string"),
    ("core", '"../data/products.csv"', "3", r"files\.products must be a non-empty string"),
    ("core", '"../working/inventory.sqlite"', r'"inv\u0000.sqlite"', "contains a NUL character"),
    ("core", "days = 60", "days = 0", r"simulation\.days must be an integer of at least 1, got 0"),
    ("core", "days = 60", "days = true", r"simulation\.days must be an integer of at least 1"),
    ("core", "days = 60", "days = 60.0", r"simulation\.days must be an integer of at least 1"),
    ("core", "days = 60", "days = 3651", r"simulation\.days must be at most 3650"),
    ("core", "seed = 2026", "seed = -1", r"simulation\.seed must be an integer of at least 0"),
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
     r"policies\.fixed_quantity\.threshold must be an integer of at least 0"),
    ("core", FIXED, "threshold = 20\nquantity = 0",
     r"policies\.fixed_quantity\.quantity must be an integer of at least 1"),
    ("core", FIXED, "threshold = 20\nquantity = 1000001",
     r"policies\.fixed_quantity\.quantity must be at most 1000000"),
    ("core", UP_TO, "threshold = 20\ntarget = 19",
     r"policies\.order_up_to\.target must be at least threshold \(20\), got 19"),
    ("core", 'selected = ""', 'selected = "storage"', r"extension\.selected must be one of"),
    ("core", 'selected = ""', 'selected = "promotion"', r"extension\.selected must be one of"),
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
]


@pytest.mark.parametrize("name, old, new", ACCEPTED)
def test_boundary_values_are_accepted(repo, tmp_path, name, old, new):
    config = load_config(write_config(repo, tmp_path, name, (old, new)))
    assert config.extension == ("" if name == "core" else name)


def test_to_json_records_the_effective_configuration(repo):
    config = load_config(repo / "config" / "policy_tuning.toml")
    recorded = json.loads(config.to_json())
    assert recorded["simulation"] == {"days": 60, "seed": 2026, "currency": "EUR"}
    assert recorded["costs"]["fixed_per_product_order_cents"] == 100
    assert recorded["extension"] == "policy_tuning"
    assert recorded["policy_tuning"]["fixed_thresholds"] == [10, 20, 30]
    assert recorded["policy_tuning"]["up_to_targets"] == [40, 60, 80]
    assert recorded["files"]["products"] == str(config.files.products)
