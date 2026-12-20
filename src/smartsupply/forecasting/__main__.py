"""Command line entry point for baseline and supervised validation."""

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
    ml = commands.add_parser("ml", help="Supervised weekly validation")
    sub = ml.add_subparsers(dest="step", required=True)
    for name in ("features", "train"):
        command = sub.add_parser(
            name, help=f"Run {name} for one origin without future labels"
        )
        command.add_argument(
            "--origin", type=date.fromisoformat, choices=ORIGINS, required=True
        )
        if name == "train":
            command.add_argument(
                "--save-model",
                action="store_true",
                help="Save trusted local fits under data/ml",
            )
            command.add_argument(
                "--model",
                choices=["all", "Ridge", "Forest", "HistGB", "XGBoost"],
                default="all",
            )
    sub.add_parser("backtest", help="Refit all four models at each origin")
    sub.add_parser("scores", help="Check saved hashes and show paired metrics")
    sub.add_parser("inspect", help="Show one product across validation").add_argument(
        "--product", required=True
    )
    sub.add_parser("report", help="Export aggregate evidence and charts").add_argument(
        "--output", type=Path, default=Path("docs/ml")
    )
    args = parser.parse_args()
    try:
        result: dict | list
        match args.action:
            case "ml":
                from . import ml_charts, ml_report

                match args.step:
                    case "features":
                        result = ml_report.prepare(args.root, args.origin)
                    case "train":
                        result = ml_report.prepare(
                            args.root, args.origin, args.model, save=args.save_model
                        )
                    case "backtest":
                        result = ml_report.run(args.root)
                    case "scores":
                        result = ml_report.read(args.root)[0]["scores"]
                    case "inspect":
                        result = ml_report.inspect(args.root, args.product)
                    case "report":
                        result = ml_charts.report(args.root, args.output)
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
