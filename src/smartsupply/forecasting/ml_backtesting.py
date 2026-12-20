"""Pair supervised predictions with the Phase 4 cases and scoring utilities."""

import csv
from collections import Counter
from dataclasses import replace
from math import isclose
from pathlib import Path
from statistics import mean

import numpy as np

from smartsupply.eda.analysis import histogram

from .backtesting import Case, backtest
from .baselines import HORIZON, MODELS
from .ml_models import NAMES, Output, explain_histogram, fit_predict
from .results import compare, split
from .series import DAY, Panel, known
from .supervised import Fold, folds

REFERENCES = {k: MODELS[k] for k in ("MA28", "Seasonal")}
METHODS = [*REFERENCES, *NAMES]
GROUPS = ("abc", "history", "frequency", "variation", "pattern")
BINS = [1, 5, 10, 25, 50, 100, 500]


def check_reference(scores: dict) -> None:
    for name, mae, rmse, wape, bias in (
        ("MA28", 27.9735162651, 100.6264337216, 71.2334971977, -2.2585321636),
        ("Seasonal", 31.8705527655, 121.7793054026, 81.1571527011, -0.7209426419),
    ):
        s = scores[name]
        if (
            s["n"] != 30266
            or s["volume"] != 1188551
            or not all(
                isclose(s[k], expected, rel_tol=0, abs_tol=1e-9)
                for k, expected in zip(
                    ("mae", "rmse", "wape", "bias"),
                    (mae, rmse, wape, bias),
                    strict=True,
                )
            )
        ):
            raise ValueError(f"{name} differs from approved daily-v2 reference")


def paired(cases: list[Case]) -> dict:
    """Compare errors within each product-week. Expose ties explicitly."""
    result = {}
    for name in NAMES:
        delta = [
            abs(c.forecast[name] - c.recorded) - abs(c.forecast["MA28"] - c.recorded)
            for c in cases
        ]
        result[name] = {
            "better": sum(x < -1e-9 for x in delta),
            "worse": sum(x > 1e-9 for x in delta),
            "tied": sum(abs(x) <= 1e-9 for x in delta),
        }
    return result


def describe(fold: Fold, outputs: dict[str, Output]) -> dict:
    return {
        "origin": fold.origin.isoformat(),
        "training_rows": len(fold.train),
        "training_weeks": fold.train.forecast_origin.nunique(),
        "max_label_date": fold.train.target_end.max().isoformat(),
        "excluded_training_origins": list(fold.excluded_weeks),
        "xgb_base_score": float(fold.train.actual_units.mean()),
        "eligible": len(fold.current),
        "fallback": {k: int(v.fallback.sum()) for k, v in outputs.items()},
        "clipped": {k: v.clipped for k, v in outputs.items()},
        "importance": {k: v.importance for k, v in outputs.items()},
    }


def evaluate(panel: Panel, path: Path) -> tuple[dict, dict]:
    # Baseline labels belong to the evaluator. Only past-based MA28 values and
    # a Thursday's features cross the estimator boundary at inference time.
    reference = backtest(panel, REFERENCES)
    by_origin = split(reference.cases, lambda c: c.origin.isoformat())
    cases = []
    manifest = []
    timings = []
    fallback_counts = Counter()
    clip_counts = Counter()
    for fold in folds(panel):
        rows = by_origin[fold.origin.isoformat()]
        if [r.sku for r in rows] != fold.current.product_id.tolist():
            raise ValueError("Phase 4 eligibility mismatch")
        fallback = np.array([r.forecast["MA28"] for r in rows])
        outputs = fit_predict(fold, fallback)
        if not all(
            np.array_equal(v.fallback, fold.current.age.to_numpy() < HORIZON)
            for v in outputs.values()
        ):
            raise ValueError("Inconsistent fallback policy")
        if not all(r.complete for r in rows):
            raise ValueError("Incomplete validation week. Cannot claim a paired run.")
        explain_histogram(outputs["HistGB"], fold, np.array([r.recorded for r in rows]))
        events = known(panel, fold.origin)
        added = []
        for i, r in enumerate(rows):
            predictions = {
                **r.forecast,
                **{m: float(v.values[i]) for m, v in outputs.items()},
            }
            positive = sum(n > 0 for _, n in events[r.sku])
            tags = {
                **r.groups,
                "positive_days": "few" if positive < 12 else "many",
                "actual_band": "silent"
                if not r.observed
                else ("large" if r.recorded >= 500 else "other"),
                "source": "fallback" if fold.current.age.iat[i] < HORIZON else "model",
            }
            added.append(replace(r, forecast=predictions, groups=tags))
        cases.extend(added)
        info = describe(fold, outputs)
        info["scores"] = compare(added, METHODS)
        info["totals"] = {k: sum(c.forecast[k] for c in added) for k in METHODS}
        manifest.append(info)
        timings.append(
            {
                "origin": info["origin"],
                "fit": {k: v.fit_seconds for k, v in outputs.items()},
                "predict": {k: v.predict_seconds for k, v in outputs.items()},
            }
        )
        fallback_counts.update(info["fallback"])
        clip_counts.update(info["clipped"])
    write_predictions(path, cases)
    slices = {}
    for field in (*GROUPS, "positive_days", "actual_band", "source"):
        groups = split(cases, lambda c, f=field: c.groups[f])
        slices[field] = {k: compare(g, METHODS) for k, g in groups.items()}
    diagnostics = {
        k: compare([r for r in cases if r.sku == k], METHODS) for k in ("23166",)
    }
    summary = {
        "scores": compare(cases, METHODS),
        "folds": manifest,
        "segments": slices,
        "cases": len(cases),
        "paired_vs_ma28": paired(cases),
        "fallback": dict(fallback_counts),
        "clipped": dict(clip_counts),
        "model_predictions": {k: len(cases) - fallback_counts[k] for k in NAMES},
        "diagnostics": diagnostics,
        "importance": {
            k: {
                feature: mean(f["importance"][k][feature] for f in manifest)
                for feature in manifest[0]["importance"][k]
            }
            for k in NAMES
        },
        "absolute_error_bins": {
            k: histogram([abs(c.forecast[k] - c.recorded) for c in cases], BINS)
            for k in METHODS
        },
    }
    runtime = {
        "folds": timings,
        "fit": {k: sum(f["fit"].get(k, 0) for f in timings) for k in METHODS},
        "predict": {
            **dict(reference.timings),
            **{k: sum(f["predict"][k] for f in timings) for k in NAMES},
        },
    }
    return summary, runtime


def write_predictions(path: Path, cases: list[Case]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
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
                "source",
                *GROUPS,
            ]
        )
        for c in cases:
            for name in METHODS:
                writer.writerow(
                    [
                        c.sku,
                        c.origin,
                        HORIZON,
                        c.origin + DAY,
                        c.origin + HORIZON * DAY,
                        name,
                        c.forecast[name],
                        c.recorded,
                        "baseline" if name in REFERENCES else c.groups["source"],
                        *(c.groups[g] for g in GROUPS),
                    ]
                )
