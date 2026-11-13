from inventory_sim.cli import main
from inventory_sim.policies import FixedQuantityPolicy, OrderUpToPolicy


def test_threshold_is_strict():
    assert not FixedQuantityPolicy(threshold=20, quantity=40).needs_order(20)
    assert OrderUpToPolicy(threshold=20, target=60).needs_order(19)


def test_cli_loads_valid_config(repo, capsys):
    config_path = repo / "config" / "core.toml"
    assert main(["--config", str(config_path), "summary"]) == 0
    assert "not wired yet" in capsys.readouterr().out


def test_cli_reports_configuration_error(repo, capsys):
    invalid = repo / "validation" / "invalid_config.toml"
    assert main(["--config", str(invalid), "run-all"]) == 2
    assert "configuration error" in capsys.readouterr().err
