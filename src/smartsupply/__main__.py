"""Inspect the installed SmartSupply AI package."""

from argparse import ArgumentParser
from importlib.metadata import version


def main() -> None:
    """Display package information without accessing external services."""
    parser = ArgumentParser(prog="python -m smartsupply")
    parser.add_argument(
        "--version",
        action="version",
        version=f"SmartSupply AI {version('smartsupply-ai')}",
    )
    parser.parse_args()
    parser.print_help()


if __name__ == "__main__":
    main()
