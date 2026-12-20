"""Development-only model comparison. No custom dates or final evaluation mode."""

import argparse
import json
import os
from itertools import islice
from pathlib import Path

import numpy as np
import pandas as pd

from smartsupply.data.snapshots import digest, write_json
from smartsupply.eda.protocol import FINAL

from .backtesting import backtest, weekly_labels
from .features import KEYS
from .metrics import score
from .ml_backtesting import REFERENCES, check_reference
from .ml_report import metadata
from .results import compare
from .search import GRID, LIMIT, REMOVALS, Ledger, Spec, baseline, tune
from .series import DAY, ORIGINS, Panel, load
from .supervised import INNER, WEEK, Fold, scheduled_folds

CANDIDATES = ("Ridge", "XGBoost", "Hybrid")
METHODS = ("MA28", *CANDIDATES)


def route(age: int, abc_a: int, adi: float, cv2_missing: int) -> tuple[str, str]:
    if age < 7:
        return "MA28", "short"
    if age <= 28:
        return "XGBoost", "recent"
    if abc_a and not cv2_missing and 0 < adi <= 7:
        return "XGBoost", "frequent_A"
    return "MA28", "other"


def issue(
    panel: Panel, fold: Fold, locked: dict[str, Spec], ledger: Ledger
) -> pd.DataFrame:
    if fold.origin not in ORIGINS:
        raise ValueError("Invalid comparison origin")
    rows = fold.current.loc[:, list(KEYS)].copy()
    base = baseline(panel, fold)
    rows["MA28"] = base
    for name, spec in locked.items():
        rows[name] = ledger.issue(spec, fold, base)
    rows["route"], rows["reason"] = zip(
        *(
            route(r.age, r.abc_a, r.adi, r.cv2_missing)
            for r in fold.current.itertuples()
        ),
        strict=True,
    )
    rows["Hybrid"] = np.where(rows.route == "XGBoost", rows.XGBoost, base)
    return rows


def metrics(rows: pd.DataFrame) -> dict:
    y = rows.actual.tolist()
    return {m: score(y, rows[m].tolist()) for m in METHODS}


def select(pooled: dict, weeks: dict, segments: dict) -> dict:
    ref = pooled["MA28"]
    checks = {}
    eligible = []
    for m in CANDIDATES:
        wins = sum(w[m]["mae"] < w["MA28"]["mae"] for w in weeks.values())
        checks[m] = {
            "gain": pooled[m]["mae"] < ref["mae"]
            and pooled[m]["mae"] <= 0.99 * ref["mae"],
            "weekly": wins >= 5,
            "rmse": pooled[m]["rmse"] <= 1.01 * ref["rmse"],
            "bias": abs(pooled[m]["bias"]) <= abs(ref["bias"]),
            **{
                k: segments[k][m]["mae"] <= 1.05 * segments[k]["MA28"]["mae"]
                for k in ("C", "sparse")
            },
        }
        if all(checks[m].values()):
            eligible.append(m)
    winner = "MA28"
    if eligible:
        best = min(pooled[m]["mae"] for m in eligible)
        winner = min(
            (m for m in eligible if pooled[m]["mae"] <= best * 1.001),
            key=lambda m: (pooled[m]["rmse"], abs(pooled[m]["bias"])),
        )
    return {"selected": winner, "checks": checks}


def summarize(rows: pd.DataFrame) -> dict:
    pooled = metrics(rows)
    weeks = {k: metrics(g) for k, g in rows.groupby("forecast_origin")}
    segments = {
        key: metrics(g)
        for col in ("abc", "frequency")
        for key, g in rows.groupby(col)
        if key != "entrant" or col == "abc"
    }
    if not {"C", "sparse"} <= segments.keys():
        raise ValueError("Missing protected segments")
    errors = rows[list(METHODS)].sub(rows.actual, axis=0).abs()
    paired = {}
    for m in CANDIDATES:
        delta = errors[m] - errors.MA28
        paired[m] = {
            "wins": int((delta < -1e-9).sum()),
            "losses": int((delta > 1e-9).sum()),
            "ties": int((delta.abs() <= 1e-9).sum()),
            "leave_one_out_delta_mae": {
                k: float(delta[rows.forecast_origin != k].mean()) for k in weeks
            },
        }
    return {
        **select(pooled, weeks, segments),
        "scores": pooled,
        "weeks": weeks,
        "segments": segments,
        "paired": paired,
        "routes": {k: metrics(g) for k, g in rows.groupby("reason")},
        "quiet": metrics(rows[rows.actual == 0]),
        "large": metrics(rows[rows.actual >= 500]),
    }


def evaluate(panel: Panel, folder: Path) -> dict:
    if any(day >= FINAL for day in panel) or ORIGINS[-1] + WEEK >= FINAL:
        raise ValueError("Reserved dates forbidden")
    folder.mkdir(parents=True, exist_ok=False)
    ledger = Ledger(folder / "fits.json")
    stream = scheduled_folds(panel, INNER + ORIGINS)
    locked = tune(panel, list(islice(stream, len(INNER))), ledger)
    batches = []
    for fold in stream:
        batches.append(issue(panel, fold, locked, ledger))
        _, missing = weekly_labels(panel, fold.origin)
        if missing:
            raise ValueError(f"Incomplete validation reporting at {fold.origin}")
    forecasts = pd.concat(batches, ignore_index=True)
    if len(ledger.fits) != LIMIT:
        raise ValueError("Unexpected fit count")
    ref = backtest(panel, REFERENCES)
    if not all(c.complete for c in ref.cases):
        raise ValueError("Incomplete validation reporting")
    labels = pd.DataFrame(
        [
            (
                c.sku,
                c.origin,
                c.origin + DAY,
                c.origin + WEEK,
                c.recorded,
                c.forecast["MA28"],
                c.groups["abc"],
                c.groups["frequency"],
            )
            for c in ref.cases
        ],
        columns=[*KEYS, "actual", "reference", "abc", "frequency"],
    )
    rows = forecasts.merge(labels, on=list(KEYS), how="outer", validate="one_to_one")
    if rows.isna().any().any() or not rows.MA28.equals(rows.reference):
        raise ValueError("Incomplete or inconsistent panel")
    path = folder / "predictions.csv"
    rows.drop(columns="reference").to_csv(path, index=False)
    saved = pd.read_csv(
        path,
        dtype={"product_id": str},
        float_precision="round_trip",
        keep_default_na=False,
    )
    if saved.duplicated(list(KEYS)).any() or len(saved) != len(ref.cases):
        raise ValueError("Invalid saved keys")
    report = summarize(saved)
    report["cold_starts"] = [
        {k: f[k] for k in ("origin", "new_skus", "new_units")} for f in ref.folds
    ]
    report["reference"] = compare(ref.cases, list(REFERENCES))
    if report["scores"]["MA28"] != report["reference"]["MA28"]:
        raise ValueError("Baseline changed")
    return report


def plan() -> dict:
    return {
        "grid": {
            name: [Spec(name, i).params for i in range(len(options))]
            for name, options in GRID.items()
        },
        "removals": REMOVALS,
        "max_fits": LIMIT,
        "inner": list(map(str, INNER)),
        "validation": list(map(str, ORIGINS)),
    }


def run(root: Path) -> dict:
    folder = root / "evaluation"
    if folder.exists():
        raise ValueError("Existing experiment. Inspect it before any new run.")
    report = evaluate(load(root, FINAL), folder)
    check_reference(report["reference"])
    report.update(
        protocol=plan(),
        environment=metadata(),
        revision=os.getenv("SMARTSUPPLY_REVISION"),
        hashes={f.name: digest(f) for f in folder.iterdir() if f.is_file()},
    )
    write_json(folder / "results.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["plan", "run", "results"])
    parser.add_argument("--root", type=Path, default=Path("data"))
    args = parser.parse_args()
    try:
        if args.command == "plan":
            result = plan()
        else:
            folder = args.root / "evaluation"
            if args.command == "run":
                report = run(args.root)
            else:
                report = json.loads(
                    (folder / "results.json").read_text(encoding="utf-8")
                )
                for name in ("fits.json", "search.json", "predictions.csv"):
                    if digest(folder / name) != report["hashes"][name]:
                        raise ValueError("Experiment checksum mismatch")
            result = {k: report[k] for k in ("selected", "scores", "checks")}
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
