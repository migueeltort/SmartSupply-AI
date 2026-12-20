"""Reproducible ML artifacts, isolated from the Phase 4 output folder."""

import csv
import json
import os
import platform
from datetime import date
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np
import xgboost

from smartsupply.data.snapshots import digest, write_json
from smartsupply.eda.protocol import SALES, SNAPSHOT

from .baselines import HORIZON, MODELS
from .features import FEATURES
from .ml_backtesting import check_reference, describe, evaluate
from .ml_models import NAMES, PARAMS, SEED, fit_predict
from .series import DAY, ORIGINS, calendar_values, known, load
from .supervised import folds


def metadata() -> dict:
    src = Path(__file__).parents[1]
    return {
        "schema": "daily-v2",
        "sales_sha256": SALES,
        "snapshot": SNAPSHOT,
        "features": list(FEATURES),
        "parameters": PARAMS,
        "seed": SEED,
        "threads": 1,
        "horizon": HORIZON,
        "min_age": HORIZON,
        "fallback": "MA28",
        "negative_policy": "clip at zero",
        "versions": {
            **{
                k: version(k)
                for k in (
                    "numpy",
                    "pandas",
                    "scikit-learn",
                    "scipy",
                    "threadpoolctl",
                    "joblib",
                    "smartsupply-ai",
                )
            },
            "xgboost": xgboost.__version__,
            "python": platform.python_version(),
        },
        "source_sha256": {
            str(p.relative_to(src)): digest(p) for p in src.rglob("*.py")
        },
    }


def prepare(
    root: Path, origin: date, model: str | None = None, *, save: bool = False
) -> dict:
    """Export a training table or issue one fold without reading its outcomes."""
    if origin not in ORIGINS:
        raise ValueError("Invalid origin")
    panel = load(root, origin + DAY)
    fold = next(folds(panel, origin, single=True))
    fold.validate()
    folder = root / "ml" / origin.isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    if model is None:
        fold.train.to_csv(folder / "training.csv", index=False)
        fold.current.to_csv(folder / "features.csv", index=False)
        result = {
            "origin": origin.isoformat(),
            "training_rows": len(fold.train),
            "eligible": len(fold.current),
            "training_sha256": digest(folder / "training.csv"),
            "features_sha256": digest(folder / "features.csv"),
        }
        write_json(folder / "table.json", {**metadata(), **result})
        return result
    events = known(panel, origin)
    fallback = np.array(
        [
            MODELS["MA28"](tuple(calendar_values(events[k], origin)))
            for k in fold.current.product_id
        ]
    )
    outputs = fit_predict(
        fold,
        fallback,
        NAMES if model == "all" else (model,),
        save_to=folder if save else None,
    )
    table = fold.current[
        ["product_id", "forecast_origin", "target_start", "target_end"]
    ].copy()
    for name, v in outputs.items():
        table[name] = v.values
    table["fallback"] = fold.current.age < HORIZON
    path = folder / f"issued-{model}.csv"
    table.to_csv(path, index=False)
    result = describe(fold, outputs)
    if save:
        result["model_sha256"] = {k: digest(folder / f"{k}.joblib") for k in outputs}
    result["revision"] = os.environ.get("SMARTSUPPLY_REVISION")
    result["seconds"] = {
        k: {"fit": v.fit_seconds, "predict": v.predict_seconds}
        for k, v in outputs.items()
    }
    write_json(
        folder / f"fit-{model}.json",
        {**metadata(), **result, "issued_sha256": digest(path)},
    )
    return result


def run(root: Path) -> dict:
    started = perf_counter()
    folder = root / "ml"
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / "predictions.csv"
    summary, timing = evaluate(load(root), path)
    check_reference(summary["scores"])
    summary["protocol"] = metadata()
    summary["predictions_sha256"] = digest(path)
    write_json(folder / "metrics.json", summary)
    timing.update(
        elapsed=perf_counter() - started,
        machine=platform.machine(),
        revision=os.environ.get("SMARTSUPPLY_REVISION"),
        metrics_sha256=digest(folder / "metrics.json"),
    )
    write_json(folder / "run.json", timing)
    return summary["scores"]


def read(root: Path) -> tuple[dict, dict]:
    folder = root / "ml"
    timing = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    path = folder / "metrics.json"
    if digest(path) != timing["metrics_sha256"]:
        raise ValueError("ML metrics checksum mismatch")
    summary = json.loads(path.read_text(encoding="utf-8"))
    if digest(folder / "predictions.csv") != summary["predictions_sha256"]:
        raise ValueError("ML predictions checksum mismatch")
    return summary, timing


def inspect(root: Path, product: str) -> list[dict]:
    read(root)
    with (root / "ml" / "predictions.csv").open(encoding="utf-8") as stream:
        rows = [r for r in csv.DictReader(stream) if r["product_id"] == product]
    if not rows:
        raise ValueError("Unknown validation product")
    return rows
