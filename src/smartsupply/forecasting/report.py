"""Reproducible validation exports, separate from environment-specific runtimes."""

import csv
import json
import platform
from datetime import date
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from smartsupply.data.snapshots import digest, write_json
from smartsupply.eda.protocol import SALES, SNAPSHOT, START

from .backtesting import backtest
from .baselines import ALPHA, HORIZON, MODELS, predict
from .charts import render
from .results import export
from .series import DAY, ORIGINS, known, load, regularize, silent_days


def forecast(root: Path, origin: date, product: str) -> dict:
    if origin not in ORIGINS:
        raise ValueError("Origin outside validation protocol")
    panel = load(root, origin + DAY)
    observations = known(panel, origin).get(product)
    if not observations:
        raise ValueError("Product not yet observed at this origin")
    series = regularize(
        observations, origin, silent_days(panel, START, origin), product
    )
    return {name: predict(series.values, method) for name, method in MODELS.items()}


def run(root: Path) -> dict:
    start = perf_counter()
    folder = root / "baselines"
    experiment = backtest(load(root))
    summary = export(experiment, folder)
    summary["protocol"] = {
        "schema": "daily-v2",
        "snapshot": SNAPSHOT,
        "sales_sha256": SALES,
        "horizon_days": HORIZON,
        "alpha": ALPHA,
        "seasonal_days": 7,
        "moving_windows": [7, 14, 28],
        "training_start": START.isoformat(),
        "predictions_sha256": digest(folder / "predictions.csv"),
        "products_sha256": digest(folder / "products.csv"),
    }
    write_json(folder / "metrics.json", summary)
    metadata = {
        "seconds": dict(experiment.timings),
        "elapsed": perf_counter() - start,
        "python": platform.python_version(),
        "machine": platform.machine(),
        "package": version("smartsupply-ai"),
        "metrics_sha256": digest(folder / "metrics.json"),
        "source_sha256": {
            str(p.relative_to(Path(__file__).parents[1])): digest(p)
            for p in Path(__file__).parents[1].rglob("*.py")
        },
    }
    write_json(folder / "run.json", metadata)
    return metadata


def verify(folder: Path) -> dict:
    metadata = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    metrics = folder / "metrics.json"
    if digest(metrics) != metadata["metrics_sha256"]:
        raise ValueError("Metrics checksum mismatch")
    summary = json.loads(metrics.read_text(encoding="utf-8"))
    for name in ("products", "predictions"):
        if digest(folder / f"{name}.csv") != summary["protocol"][f"{name}_sha256"]:
            raise ValueError(f"{name} checksum mismatch")
    return summary


def report(root: Path, output: Path) -> dict:
    summary = verify(root / "baselines")
    render(output, summary)
    write_json(output / "metrics.json", summary)
    return summary["scores"]


def inspect(root: Path, product: str) -> list[dict]:
    folder = root / "baselines"
    verify(folder)
    with (folder / "predictions.csv").open(encoding="utf-8") as stream:
        rows = [row for row in csv.DictReader(stream) if row["product_id"] == product]
    if not rows:
        raise ValueError("No validation forecasts for this product")
    return rows
