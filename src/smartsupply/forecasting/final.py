"""Authorized rolling evaluation with a pinned manifest and independent replay."""

import argparse
import csv
import json
from datetime import date
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from smartsupply.data.pipeline import output_dir
from smartsupply.data.snapshots import digest, write_json
from smartsupply.eda.protocol import BOUNDARY, SALES, SNAPSHOT, START

from .backtesting import _totals
from .baselines import MODELS
from .experiment import route
from .features import KEYS
from .final_scoring import METHODS, summarize
from .freeze_id import LOCK
from .ml_models import fit_predict
from .ml_report import metadata
from .series import DAY, Panel, _closed_history, calendar_values, segments
from .supervised import FINAL_ORIGINS, WEEK, Fold, _expand

MANIFEST = Path("docs/evaluation/frozen.json")


def protocol(path: Path = MANIFEST) -> dict:
    if digest(path) != LOCK:
        raise ValueError("Frozen manifest mismatch")
    return json.loads(path.read_text(encoding="utf-8"))


def authorize(token: str, config: dict) -> None:
    if token != LOCK or config != protocol():
        raise ValueError("Explicit frozen SHA-256 authorization required")
    info = metadata()
    if (
        config["versions"] != info["versions"]
        or config["sales"] != SALES
        or config["snapshot"] != SNAPSHOT
        or config["origins"] != list(map(str, FINAL_ORIGINS))
        or any(info["source_sha256"].get(k) != h for k, h in config["sources"].items())
    ):
        raise ValueError("Frozen runtime mismatch")


def _release(path: Path, panel: Panel, through: date) -> None:
    """Append newly closed dates only. Never parse units beyond the release date."""
    if through >= BOUNDARY:
        raise ValueError("Excluded date")
    after = max(panel, default=START - DAY)
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            d = date.fromisoformat(row["date"])
            if d > through:
                break
            if d <= after:
                continue
            sku = row["product_id"]
            units = int(row["units_sold"])
            if units < 0 or sku in panel.setdefault(d, {}):
                raise ValueError("Invalid pinned record")
            panel[d][sku] = units


def _issue(panel: Panel, fold: Fold, config: dict) -> tuple[pd.DataFrame, dict, dict]:
    fold.validate()
    if not fold.final or max(panel) > fold.origin:
        raise ValueError("Future records at issuance")
    current = fold.current
    rows = current.loc[:, list(KEYS)].copy()
    history = _closed_history(panel, fold.origin)
    series = [calendar_values(history[k], fold.origin) for k in rows.product_id]
    times = {}
    for m in ("MA28", "Seasonal"):
        start = perf_counter()
        rows[m] = [MODELS[m](tuple(v)) for v in series]
        times[m] = {"fit": 0, "infer": perf_counter() - start}
    info = {
        "origin": str(fold.origin),
        "eligible": len(rows),
        "train_rows": len(fold.train),
        "label_end": str(fold.train.target_end.max()),
        "base_score": float(fold.train.actual_units.mean()),
        "excluded": list(fold.excluded_weeks),
        "clipped": {},
    }
    for name in ("Ridge", "XGBoost"):
        spec = config["models"][name]
        out = fit_predict(
            fold,
            rows.MA28.to_numpy(),
            (name,),
            columns=tuple(spec["features"]),
            overrides=spec["parameters"],
        )[name]
        rows[name] = out.values
        times[name] = {"fit": out.fit_seconds, "infer": out.predict_seconds}
        info["clipped"][name] = out.clipped
    start = perf_counter()
    rows["route"], rows["reason"] = zip(
        *(route(r.age, r.abc_a, r.adi, r.cv2_missing) for r in current.itertuples()),
        strict=True,
    )
    rows["Hybrid"] = np.where(rows.route == "XGBoost", rows.XGBoost, rows.MA28)
    times["Hybrid"] = {"fit": 0, "infer": perf_counter() - start}
    rows["age_band"] = np.select(
        [current.age < 7, current.age <= 28], ["under_7", "7_to_28"], "older"
    )
    rows["volume_band"] = [
        "under_100"
        if sum(x) < 100
        else ("100_to_999" if sum(x) < 1000 else "1000_plus")
        for x in series
    ]
    info["fallback"] = int((current.age < 7).sum())
    return rows, info, times


def _evaluate(path: Path, config: dict, folder: Path) -> dict:
    panel: Panel = {}
    _release(path, panel, FINAL_ORIGINS[0])
    cohorts = segments(panel)
    batches = []
    details = []
    times = {}
    for fold in _expand(panel, FINAL_ORIGINS, final=True):
        rows, info, timing = _issue(panel, fold, config)
        for key in ("abc", "frequency", "history", "pattern", "variation"):
            rows[key] = [
                cohorts.get(k, {}).get(key, "entrant") for k in rows.product_id
            ]
        _release(path, panel, fold.origin + WEEK)
        actual, gaps = _totals(panel, fold.origin + DAY, fold.origin + WEEK)
        new = actual.keys() - set(rows.product_id)
        info.update(
            new_skus=len(new),
            new_units=sum(actual[k] for k in new),
            gaps=list(map(str, gaps)),
        )
        times[str(fold.origin)] = timing
        details.append(info)
        rows["forecast_origin"] = str(fold.origin)
        rows["actual"] = [actual[k] for k in rows.product_id]
        rows["complete"] = not gaps
        for m in METHODS:
            rows[m + "_error"] = (rows[m] - rows.actual).where(rows.complete)
        batches.append(rows)
    panel_rows = pd.concat(batches, ignore_index=True)
    report = summarize(panel_rows, config["limits"])
    file = folder / "predictions.csv"
    panel_rows.to_csv(file, index=False)
    report.update(folds=details, manifest=LOCK, predictions_sha256=digest(file))
    write_json(folder / "results.json", report)
    write_json(
        folder / "timing.json",
        {"weeks": times, "results_sha256": digest(folder / "results.json")},
    )
    return report


def read(folder: Path) -> dict:
    file = folder / "results.json"
    timing = json.loads((folder / "timing.json").read_text())
    if timing["results_sha256"] != digest(file):
        raise ValueError("Result checksum mismatch")
    results = json.loads(file.read_text())
    if (
        results["manifest"] != LOCK
        or digest(folder / "predictions.csv") != results["predictions_sha256"]
    ):
        raise ValueError("Forecast checksum mismatch")
    return results


def run(root: Path, token: str, replay: bool = False) -> dict:
    config = protocol()
    authorize(token, config)
    target = root / "final"
    if not replay and (MANIFEST.parent / "results.json").exists():
        raise ValueError("Final evidence already published. Use replay.")
    if replay:
        expected = (
            read(target)
            if target.exists()
            else json.loads((MANIFEST.parent / "results.json").read_text())
        )
        target = root / "replay"
    if target.exists():
        raise ValueError("Existing output. Never overwrite final evidence.")
    path = output_dir(root, SNAPSHOT) / "sales.csv"
    if digest(path) != SALES:
        raise ValueError("Unrecognized daily-v2 snapshot")
    target.mkdir()
    result = _evaluate(path, config, target)
    if replay and result != expected:
        raise ValueError("Replay differs from frozen evidence")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=["protocol", "run", "replay", "results", "report"]
    )
    parser.add_argument("--authorize", help="SHA-256 of reviewed manifest")
    args = parser.parse_args()
    root = Path("data")
    try:
        if args.command == "protocol":
            print(json.dumps({"sha256": LOCK, **protocol()}, indent=2))
            return
        if args.command in ("run", "replay"):
            result = run(root, args.authorize, args.command == "replay")
        else:
            result = read(root / "final")
            if args.command == "report":
                from .final_charts import publish

                publish(root / "final", MANIFEST.parent, result)
        print(json.dumps({k: result[k] for k in ("scores", "outcome")}, indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
