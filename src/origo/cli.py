"""Command-line entry point for origo."""

import argparse
from collections.abc import Sequence

from origo import __version__


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="origo", description="origo: AI spec framework")
    parser.add_argument("--version", action="version", version=f"origo {__version__}")
    parser.parse_args(argv)
    return 0


def run() -> None:
    raise SystemExit(main())
