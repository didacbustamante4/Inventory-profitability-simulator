from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from inventory_sim.config import Config, ConfigError, load_config
from inventory_sim.validation import check_extension, validate_inputs, write_validation_report

COMMANDS = ("validate", "init-db", "import", "summary", "simulate", "run-all")
VALIDATED_COMMANDS = ("validate", "import", "simulate", "run-all")
EXIT_VALIDATION_FAILED = 1
EXIT_CONFIG_ERROR = 2
EXIT_NOT_IMPLEMENTED = 3
EXIT_FILE_ERROR = 4


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="inventory_sim",
                                     description="Inventory and profitability simulator")
    parser.add_argument("--config", required=True, help="path to a TOML configuration file")
    parser.add_argument("command", choices=COMMANDS)
    return parser


def check_inputs(config: Config) -> bool:
    """Validate the input CSVs, write validation_report.txt and return whether they passed."""
    result = validate_inputs(config.files.products, config.files.historical_sales)
    if result.sales_checked:
        check_extension(result, config.source_path, config.extension, config.extension_params)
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
        raise NotImplementedError(args.command)
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return EXIT_CONFIG_ERROR
    except NotImplementedError as exc:
        print(f"not implemented yet: {exc}", file=sys.stderr)
        return EXIT_NOT_IMPLEMENTED
    except OSError as exc:
        print(f"file error: {exc}", file=sys.stderr)
        return EXIT_FILE_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
