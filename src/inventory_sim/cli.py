from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from inventory_sim.config import ConfigError, load_config

COMMANDS = ("init-db", "import", "summary", "simulate", "run-all")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="inventory_sim",
                                     description="Inventory and profitability simulator")
    parser.add_argument("--config", required=True, help="path to a TOML configuration file")
    parser.add_argument("command", choices=COMMANDS)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config(args.config)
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
