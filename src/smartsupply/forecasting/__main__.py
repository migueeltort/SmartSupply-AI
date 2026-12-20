"""Command line entry point for the Phase 4 evaluation."""

import argparse
import json
from datetime import date
from pathlib import Path

from .report import forecast, inspect, report, run, verify
from .series import ORIGINS


def main() -> None:
    parser = argparse.ArgumentParser(description="Seven-day gross bookings on daily-v2")
    parser.add_argument(
        "--root", type=Path, default=Path("data"), help="Local data folder"
    )
    commands = parser.add_subparsers(dest="action", required=True)
    single = commands.add_parser("forecast", help="Predict one known product at close")
    single.add_argument(
        "--origin", type=date.fromisoformat, choices=ORIGINS, required=True
    )
    single.add_argument("--product", required=True)
    commands.add_parser(
        "backtest", help="Run all validation windows and save local CSVs"
    )
    commands.add_parser("scores", help="Verify local results and show pooled metrics")
    commands.add_parser(
        "inspect", help="Display a product's forecasts and labels"
    ).add_argument("--product", required=True)
    commands.add_parser(
        "report", help="Export aggregate metrics and figures"
    ).add_argument("--output", type=Path, default=Path("docs/baselines"))
    args = parser.parse_args()
    try:
        result: dict | list
        match args.action:
            case "backtest":
                result = run(args.root)
            case "forecast":
                result = forecast(args.root, args.origin, args.product)
            case "inspect":
                result = inspect(args.root, args.product)
            case "report":
                result = report(args.root, args.output)
            case _:
                result = verify(args.root / "baselines")["scores"]
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
