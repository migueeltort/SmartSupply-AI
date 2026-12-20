"""Run from the checkout root with python -m smartsupply.eda."""

import argparse
from pathlib import Path

from .report import generate


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Rebuild the audited Phase 3 figures and tables."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("data"),
        help="Data root with the approved daily-v2 snapshot",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("docs/eda"),
        help="Public aggregates and SVG directory",
    )
    args = parser.parse_args()
    try:
        summary = generate(args.root, args.output)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Training gross units: {summary['units']:,} • Report files: {args.output}")


if __name__ == "__main__":
    main()
