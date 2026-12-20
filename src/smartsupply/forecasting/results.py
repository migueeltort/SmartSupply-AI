"""Paired scoring, diagnostic slices and local forecast exports."""

import csv
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from statistics import median

from smartsupply.eda.analysis import histogram

from .backtesting import Case, Experiment
from .baselines import HORIZON
from .metrics import score
from .series import DAY


def compare(cases: list[Case], names: list[str], field: str = "forecast") -> dict:
    actual = [c.recorded for c in cases]
    return {
        name: score(actual, [getattr(c, field)[name] for c in cases]) for name in names
    }


def split(cases: list[Case], key: Callable[[Case], str]) -> dict[str, list[Case]]:
    groups = defaultdict(list)
    for c in cases:
        groups[key(c)].append(c)
    return dict(groups)


def export(exp: Experiment, folder: Path) -> dict:
    """Aggregate public evidence. Keep detailed product outputs outside Git."""
    folder.mkdir(exist_ok=True, parents=True)
    names = list(exp.cases[0].forecast)
    valid = [c for c in exp.cases if c.complete]
    if not valid:
        raise ValueError("No validation window passed the reporting proxy")
    with (folder / "predictions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "product_id",
                "forecast_origin",
                "horizon_days",
                "target_start",
                "target_end",
                "model",
                "predicted_units",
                "actual_units",
                "recorded_units",
                "reporting_ok",
                "has_row",
                "gap_sensitivity",
                "reversal_sensitivity",
            ]
        )
        for c in exp.cases:
            for name in names:
                writer.writerow(
                    [
                        c.sku,
                        c.origin,
                        HORIZON,
                        c.origin + DAY,
                        c.origin + HORIZON * DAY,
                        name,
                        c.forecast[name],
                        c.recorded if c.complete else None,
                        c.recorded,
                        int(c.complete),
                        int(c.observed),
                        c.gap_forecast[name],
                        c.adjusted[name],
                    ]
                )
    summary = compare(valid, names)
    segments = {}
    for feature in ("abc", "pattern", "frequency", "variation", "history"):
        groups = split(valid, lambda c, f=feature: c.groups[f])
        segments[feature] = {k: compare(g, names) for k, g in groups.items()}
    per_sku = split(valid, lambda c: c.sku)
    errors = {name: [] for name in names}
    with (folder / "products.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            ["product_id", "model", "n", "volume", "mae", "rmse", "wape", "bias"]
        )
        for sku, rows in per_sku.items():
            for name, stats in compare(rows, names).items():
                writer.writerow([sku, name, *stats.values()])
                errors[name].append(stats["mae"])
    by_window = split(exp.cases, lambda c: c.origin.isoformat())
    folds = []
    for fold in exp.folds:
        rows = by_window[fold["origin"]]
        folds.append(
            {
                **fold,
                "recorded_scores": compare(rows, names),
                "sums": {name: sum(r.forecast[name] for r in rows) for name in names},
            }
        )
    # Choose examples by frozen training class and identifier only.
    examples = {}
    for segment in ("sparse stable", "sparse variable"):
        skus = sorted(
            k for k, v in per_sku.items() if v[0].groups["pattern"] == segment
        )
        if skus:
            sku = skus[0]
            examples[sku] = [
                {"origin": r.origin.isoformat(), "actual": r.recorded, **r.forecast}
                for r in per_sku[sku]
            ]
    return {
        "scores": summary,
        "segments": segments,
        "folds": folds,
        "examples": examples,
        "forecast_count": len(exp.cases),
        "score_count": len(valid),
        "sku_count": len(per_sku),
        "median_product_mae": {k: median(v) for k, v in errors.items()},
        "sensitivity": {
            "all_recorded": compare(exp.cases, names),
            "historical_gap_fill": compare(valid, names, "gap_forecast"),
            "without_reversed_line": compare(valid, names, "adjusted"),
            "absent": compare([c for c in valid if not c.observed], names),
            "observed": compare([c for c in valid if c.observed], names),
        },
        "absolute_error_bins": {
            name: histogram(
                [abs(c.forecast[name] - c.recorded) for c in valid],
                [1, 5, 10, 25, 50, 100, 500],
            )
            for name in names
        },
    }
