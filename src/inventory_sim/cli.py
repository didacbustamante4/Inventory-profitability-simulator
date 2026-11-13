from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from inventory_sim.config import Config, ConfigError, load_config
from inventory_sim.validation import validate_inputs, write_validation_report

COMMANDS = ("validate", "init-db", "import", "summary", "simulate", "run-all")
VALIDATED_COMMANDS = ("validate", "import", "simulate", "run-all")
EXIT_VALIDATION_FAILED = 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="inventory_sim",
                                     description="Inventory and profitability simulator")
    parser.add_argument("--config", required=True, help="path to a TOML configuration file")
    parser.add_argument("command", choices=COMMANDS)
    return parser


def check_inputs(config: Config) -> bool:
    """Validate the input CSVs, write validation_report.txt and return whether they passed."""
    result = validate_inputs(config.files.products, config.files.historical_sales)
    report = config.files.output_directory / "validation_report.txt"
    write_validation_report(result, report, relative_to=config.source_path.parent)
    if result.ok:
        print(f"validation passed, see {report}")
    else:
        print(f"validation failed with {len(result.issues)} issue(s), see {report}",
              file=sys.stderr)
    return result.ok


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config(args.config)
        if args.command in VALIDATED_COMMANDS and not check_inputs(config):
            return EXIT_VALIDATION_FAILED
        if args.command == "validate":
            return 0
        print(f"{args.command}: not wired yet (config {config.source_path})")
        return 0
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2
    except NotImplementedError as exc:
        print(f"not implemented yet: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
