from __future__ import annotations

import shutil

import pytest

from inventory_sim.cli import main


def write_config(repo, tmp_path, products="data/products.csv",
                 sales="data/historical_sales.csv", name="core", edits=()):
    shutil.copy(repo / products, tmp_path / "products.csv")
    shutil.copy(repo / sales, tmp_path / "sales.csv")
    text = (repo / "config" / f"{name}.toml").read_text(encoding="utf-8")
    for old, new in [
        ("../data/products.csv", "products.csv"),
        ("../data/historical_sales.csv", "sales.csv"),
        ("../working/inventory.sqlite", "working/inventory.sqlite"),
        (f"../results/{name}", "results"),
        *edits,
    ]:
        assert old in text
        text = text.replace(old, new)
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_validate_writes_a_passing_report(repo, tmp_path, capsys):
    config = write_config(repo, tmp_path)
    assert main(["--config", str(config), "validate"]) == 0
    report = (tmp_path / "results" / "validation_report.txt").read_text(encoding="utf-8")
    assert "Status: PASS" in report
    assert "Valid sales rows parsed: 720" in report
    assert "validation passed" in capsys.readouterr().out


@pytest.mark.parametrize("command", ["validate", "import", "simulate", "run-all"])
@pytest.mark.parametrize("products, sales", [
    ("data/products.csv", "validation/sales_negative_quantity.csv"),
    ("data/products.csv", "validation/sales_missing_day.csv"),
    ("data/products.csv", "validation/sales_duplicate_pair.csv"),
    ("data/products.csv", "validation/sales_unknown_product.csv"),
    ("validation/products_zero_cost.csv", "data/historical_sales.csv"),
])
def test_invalid_inputs_stop_the_command(repo, tmp_path, capsys, command, products, sales):
    config = write_config(repo, tmp_path, products, sales)
    assert main(["--config", str(config), command]) == 1
    report = (tmp_path / "results" / "validation_report.txt").read_text(encoding="utf-8")
    assert "Status: FAIL" in report
    captured = capsys.readouterr()
    assert "validation failed" in captured.err
    assert captured.out == ""


def test_report_paths_are_relative_to_the_config_file(repo, tmp_path):
    config = write_config(repo, tmp_path, sales="validation/sales_negative_quantity.csv")
    main(["--config", str(config), "validate"])
    report = (tmp_path / "results" / "validation_report.txt").read_text(encoding="utf-8")
    assert "Products file: products.csv\n" in report
    assert "- sales.csv, row 2:" in report


@pytest.mark.parametrize("command", ["init-db", "summary"])
def test_commands_without_input_files_skip_validation(repo, tmp_path, command):
    config = write_config(repo, tmp_path, sales="validation/sales_negative_quantity.csv")
    assert main(["--config", str(config), command]) == 3
    assert not (tmp_path / "results").exists()


@pytest.mark.parametrize("name, edit, expected", [
    ("promotion", ('["P001", "P002"]', '["P001", "NOPE"]'), "not in the catalogue: NOPE"),
    ("storage", ("capacity_units = 300", "capacity_units = 100"),
     "100 is below the total initial stock 270"),
])
def test_extension_settings_that_do_not_fit_the_catalogue_fail(repo, tmp_path, name, edit,
                                                                expected):
    config = write_config(repo, tmp_path, name=name, edits=[edit])
    assert main(["--config", str(config), "validate"]) == 1
    report = (tmp_path / "results" / "validation_report.txt").read_text(encoding="utf-8")
    assert "Status: FAIL" in report
    assert "- config.toml: " in report
    assert expected in report


@pytest.mark.parametrize("name", ["promotion", "storage", "policy_tuning"])
def test_shipped_extension_configs_pass_validation(repo, tmp_path, name):
    config = write_config(repo, tmp_path, name=name)
    assert main(["--config", str(config), "validate"]) == 0


def test_unusable_output_directory_is_reported_without_a_traceback(repo, tmp_path, capsys):
    (tmp_path / "blocked").write_text("not a directory", encoding="utf-8")
    config = write_config(repo, tmp_path, edits=[('"results"', '"blocked"')])
    assert main(["--config", str(config), "validate"]) == 4
    assert "file error" in capsys.readouterr().err
