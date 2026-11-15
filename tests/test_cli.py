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


@pytest.mark.parametrize("command, products, sales", [
    ("validate", "data/products.csv", "validation/sales_negative_quantity.csv"),
    ("import", "data/products.csv", "validation/sales_missing_day.csv"),
    ("simulate", "data/products.csv", "validation/sales_duplicate_pair.csv"),
    ("run-all", "data/products.csv", "validation/sales_unknown_product.csv"),
    ("run-all", "validation/products_zero_cost.csv", "data/historical_sales.csv"),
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


def test_promotion_for_an_unknown_product_fails_validation(repo, tmp_path):
    config = write_config(repo, tmp_path, name="promotion",
                          edits=[('["P001", "P002"]', '["P001", "NOPE"]')])
    assert main(["--config", str(config), "validate"]) == 1
    report = (tmp_path / "results" / "validation_report.txt").read_text(encoding="utf-8")
    assert "Status: FAIL" in report
    assert "- config.toml: promotion.product_ids are not in the catalogue: NOPE" in report


def test_shipped_promotion_config_passes_validation(repo, tmp_path):
    config = write_config(repo, tmp_path, name="promotion")
    assert main(["--config", str(config), "validate"]) == 0


def test_unusable_output_directory_is_reported_without_a_traceback(repo, tmp_path, capsys):
    (tmp_path / "blocked").write_text("not a directory", encoding="utf-8")
    config = write_config(repo, tmp_path, edits=[('"results"', '"blocked"')])
    assert main(["--config", str(config), "validate"]) == 4
    assert "file error" in capsys.readouterr().err


def test_promotion_discount_below_purchase_cost_fails_validation(repo, tmp_path):
    config = write_config(repo, tmp_path, name="promotion",
                          edits=[("discount_fraction = 0.10", "discount_fraction = 0.70")])
    assert main(["--config", str(config), "validate"]) == 1
    report = (tmp_path / "results" / "validation_report.txt").read_text(encoding="utf-8")
    assert "takes the price of 'P001' to 0.75, below its purchase cost 1.20" in report
    assert "takes the price of 'P002' to 0.24, below its purchase cost 0.30" in report


def test_invalid_configuration_exits_with_a_configuration_error(repo, capsys):
    invalid = repo / "validation" / "invalid_config.toml"
    assert main(["--config", str(invalid), "run-all"]) == 2
    assert "configuration error" in capsys.readouterr().err
