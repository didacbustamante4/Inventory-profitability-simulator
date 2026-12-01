import csv
import shutil
import sqlite3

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


def test_init_db_skips_validation(repo, tmp_path):
    config = write_config(repo, tmp_path, sales="validation/sales_negative_quantity.csv")
    assert main(["--config", str(config), "init-db"]) == 0
    assert not (tmp_path / "results" / "validation_report.txt").exists()


@pytest.mark.parametrize("command", ["summary", "simulate"])
def test_commands_before_the_database_is_ready_are_reported(repo, tmp_path, capsys, command):
    config = write_config(repo, tmp_path)
    assert main(["--config", str(config), command]) == 3
    assert "run init-db and import first" in capsys.readouterr().err


def test_simulate_rejects_a_database_from_a_different_catalogue(repo, tmp_path, capsys):
    config = write_config(repo, tmp_path)
    assert main(["--config", str(config), "import"]) == 0
    products = tmp_path / "products.csv"
    lines = products.read_text(encoding="utf-8").splitlines()
    products.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    sales = tmp_path / "sales.csv"
    kept = [line for line in sales.read_text(encoding="utf-8").splitlines() if "P008" not in line]
    sales.write_text("\n".join(kept) + "\n", encoding="utf-8")
    assert main(["--config", str(config), "simulate"]) == 3
    assert "the database does not match the input files" in capsys.readouterr().err


def test_simulate_rejects_a_price_edited_after_the_import(repo, tmp_path, capsys):
    config = write_config(repo, tmp_path)
    assert main(["--config", str(config), "import"]) == 0
    products = tmp_path / "products.csv"
    products.write_text(products.read_text(encoding="utf-8").replace(",2.50,", ",2.60,", 1),
                        encoding="utf-8")
    assert main(["--config", str(config), "simulate"]) == 3
    assert "run import, or delete the database file" in capsys.readouterr().err


def test_simulate_rejects_a_database_with_a_stale_product(repo, tmp_path):
    config = write_config(repo, tmp_path)
    assert main(["--config", str(config), "import"]) == 0
    with sqlite3.connect(tmp_path / "working" / "inventory.sqlite") as conn:
        conn.execute("INSERT INTO products VALUES ('OLD', 'Old', 'Other', 100, 200, 1)")
    assert main(["--config", str(config), "simulate"]) == 3


def test_promotion_for_an_unknown_product_fails_validation(repo, tmp_path):
    config = write_config(repo, tmp_path, name="promotion",
                          edits=[('["P001", "P002"]', '["P001", "NOPE"]')])
    assert main(["--config", str(config), "validate"]) == 1
    report = (tmp_path / "results" / "validation_report.txt").read_text(encoding="utf-8")
    assert "Status: FAIL" in report
    assert "- config.toml: promotion.product_ids are not in the catalogue: NOPE" in report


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


@pytest.mark.parametrize("dates", [
    ["--start-date", "2024-13-01"],
    ["--end-date", "2024-1-1"],
    ["--start-date", "2024-02-01", "--end-date", "2024-01-01"],
])
def test_bad_best_seller_dates_are_a_usage_error(repo, tmp_path, dates):
    config = write_config(repo, tmp_path)
    with pytest.raises(SystemExit) as exc:
        main(["--config", str(config), *dates, "summary"])
    assert exc.value.code == 2


def count_rows(path):
    return len(path.read_text(encoding="utf-8").splitlines()) - 1


def test_run_all_writes_every_output_file(repo, tmp_path):
    config = write_config(repo, tmp_path)
    assert main(["--config", str(config), "run-all"]) == 0
    for name in ("historical_summary.csv", "daily_simulation.csv", "policy_comparison.csv",
                 "validation_report.txt", "report.txt"):
        assert (tmp_path / "results" / name).exists()


def test_run_all_summary_matches_the_supplied_checks(repo, tmp_path):
    config = write_config(repo, tmp_path)
    assert main(["--config", str(config), "run-all"]) == 0
    expected = (repo / "checks" / "expected_historical_by_product.csv").read_text(encoding="utf-8")
    actual = (tmp_path / "results" / "historical_summary.csv").read_text(encoding="utf-8")
    assert actual.splitlines() == expected.splitlines()


def test_importing_twice_keeps_720_sales_rows(repo, tmp_path):
    config = write_config(repo, tmp_path)
    assert main(["--config", str(config), "import"]) == 0
    assert main(["--config", str(config), "import"]) == 0
    with sqlite3.connect(tmp_path / "working" / "inventory.sqlite") as conn:
        assert conn.execute("SELECT COUNT(*) FROM historical_sales").fetchone()[0] == 720


def test_simulating_twice_replaces_the_output_files(repo, tmp_path):
    config = write_config(repo, tmp_path)
    assert main(["--config", str(config), "run-all"]) == 0
    first = count_rows(tmp_path / "results" / "daily_simulation.csv")
    assert main(["--config", str(config), "simulate"]) == 0
    assert count_rows(tmp_path / "results" / "daily_simulation.csv") == first


def test_promotion_run_all_reports_both_scenarios(repo, tmp_path):
    config = write_config(repo, tmp_path, name="promotion")
    assert main(["--config", str(config), "run-all"]) == 0
    assert count_rows(tmp_path / "results" / "policy_comparison.csv") == 4 * 9 + 2


def test_policy_tuning_selects_and_evaluates_on_fresh_runs(repo, tmp_path):
    config = write_config(repo, tmp_path, name="policy_tuning")
    assert main(["--config", str(config), "run-all"]) == 0
    output = tmp_path / "results"

    with (output / "tuning_selection.csv").open(newline="", encoding="utf-8") as stream:
        selection = list(csv.DictReader(stream))
    assert len(selection) == 9
    assert sum(row["selected"] == "yes" for row in selection) == 1

    with (output / "tuning_evaluation.csv").open(newline="", encoding="utf-8") as stream:
        evaluation = list(csv.DictReader(stream))
    assert len(evaluation) == 20
    assert count_rows(output / "policy_comparison.csv") == 42 * 9

    with (output / "daily_simulation.csv").open(newline="", encoding="utf-8") as stream:
        daily = list(csv.DictReader(stream))
    same_demand = {}
    for row in daily:
        if row["scenario"].startswith("evaluation_"):
            key = row["scenario"], row["day"], row["product_id"]
            same_demand.setdefault(key, set()).add(row["demand"])
    assert len(same_demand) == 20 * 60 * 8
    assert all(len(values) == 1 for values in same_demand.values())

    report = (output / "report.txt").read_text(encoding="utf-8")
    assert "Fresh evaluation: 20 demand paths, seed 41001" in report
    assert "Recommendation:" in report
    assert "may omit better policy settings" in report


def test_changing_only_evaluation_seed_does_not_change_selection(repo, tmp_path):
    results = []
    for seed in (41001, 41002):
        folder = tmp_path / str(seed)
        folder.mkdir()
        config = write_config(repo, folder, name="policy_tuning",
                              edits=[("evaluation_seed = 41001", f"evaluation_seed = {seed}")]
                              if seed != 41001 else ())
        assert main(["--config", str(config), "run-all"]) == 0
        results.append(((folder / "results" / "tuning_selection.csv").read_text(encoding="utf-8"),
                        (folder / "results" / "tuning_evaluation.csv").read_text(encoding="utf-8")))
    assert results[0][0] == results[1][0]
    assert results[0][1] != results[1][1]


def test_summary_prints_the_operating_result_of_saved_runs(repo, tmp_path, capsys):
    config = write_config(repo, tmp_path)
    assert main(["--config", str(config), "run-all"]) == 0
    capsys.readouterr()
    assert main(["--config", str(config), "summary"]) == 0
    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("run ")]
    assert len(lines) == 2
    assert all("operating result " in line for line in lines)


def test_simulate_rejects_sales_whose_dates_changed_since_the_import(repo, tmp_path, capsys):
    config = write_config(repo, tmp_path)
    assert main(["--config", str(config), "import"]) == 0
    sales = tmp_path / "sales.csv"
    sales.write_text(sales.read_text(encoding="utf-8").replace("2026-", "2025-"), encoding="utf-8")
    assert main(["--config", str(config), "simulate"]) == 3
    assert "does not match the input files" in capsys.readouterr().err
