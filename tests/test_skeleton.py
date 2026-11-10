from inventory_sim.cli import main
from inventory_sim.validation import format_cents, to_cents
from inventory_sim.policies import FixedQuantityPolicy, OrderUpToPolicy


def test_money_round_trip():
    assert to_cents("1.15") == 115
    assert to_cents("1832.50") == 183250
    assert format_cents(183250) == "1832.50"
    assert format_cents(-5) == "-0.05"


def test_threshold_is_strict():
    assert not FixedQuantityPolicy(threshold=20, quantity=40).needs_order(20)
    assert OrderUpToPolicy(threshold=20, target=60).needs_order(19)


def test_cli_reports_unfinished_function(repo, capsys):
    assert main(["--config", str(repo / "config" / "core.toml"), "run-all"]) == 3
    assert "load_config" in capsys.readouterr().err
