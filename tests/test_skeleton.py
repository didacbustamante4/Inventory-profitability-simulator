from inventory_sim.cli import main
from inventory_sim.policies import FixedQuantityPolicy, OrderUpToPolicy


def test_threshold_is_strict():
    assert not FixedQuantityPolicy(threshold=20, quantity=40).needs_order(20)
    assert OrderUpToPolicy(threshold=20, target=60).needs_order(19)


def test_cli_reports_commands_that_are_not_implemented(repo, capsys):
    config_path = repo / "config" / "core.toml"
    assert main(["--config", str(config_path), "summary"]) == 3
    assert "not implemented yet: summary" in capsys.readouterr().err


def test_cli_reports_configuration_error(repo, capsys):
    invalid = repo / "validation" / "invalid_config.toml"
    assert main(["--config", str(invalid), "run-all"]) == 2
    assert "configuration error" in capsys.readouterr().err
