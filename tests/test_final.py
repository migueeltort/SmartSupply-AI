"""Use only synthetic dates and quantities. Never open production sales in CI."""

import csv
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from smartsupply.eda.protocol import BOUNDARY, FINAL, START
from smartsupply.forecasting import final
from smartsupply.forecasting.final_scoring import METHODS, decision, summarize
from smartsupply.forecasting.supervised import FINAL_ORIGINS, scheduled_folds


def fixture(path: Path, mutate: bool = False, gap: bool = False) -> None:
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["date", "product_id", "units_sold", "price", "cancellation"])
        for i in range((BOUNDARY - START).days):
            d = START + i * final.DAY
            if gap and d == FINAL:
                continue
            writer.writerow(
                [
                    d,
                    "A",
                    999 if mutate and d >= FINAL else 80 + i % 7,
                    int(mutate),
                    int(mutate),
                ]
            )
            writer.writerow([d, "C", 2, 4, 0])
            if i % 20 == 0:
                writer.writerow([d, "S", 1, 3, 0])
            if d == FINAL + final.DAY * 6:
                writer.writerow([d, "launch", 5, 0, 0])
        writer.writerow([BOUNDARY, "excluded", "forbidden", 0, 0])


def test_frozen_authorization(tmp_path: Path) -> None:
    config = final.protocol()
    assert config["selected"] == "Hybrid"
    assert config["models"]["XGBoost"]["parameters"]["min_child_weight"] == 30
    with pytest.raises(ValueError, match="authorization"):
        final.run(tmp_path, "wrong")
    config["models"]["Ridge"]["parameters"]["alpha"] = 1
    with pytest.raises(ValueError, match="authorization"):
        final.authorize(final.LOCK, config)
    path = tmp_path / "changed.json"
    path.write_bytes(final.MANIFEST.read_bytes() + b" ")
    with pytest.raises(ValueError, match="mismatch"):
        final.protocol(path)
    with pytest.raises(ValueError):
        list(scheduled_folds({}, FINAL_ORIGINS))


def test_final_isolation_and_reproduction(tmp_path: Path) -> None:
    path = tmp_path / "fixture.csv"
    config = final.protocol()
    fixture(path)
    first = final._evaluate(path, config, tmp_path)
    assert final.read(tmp_path) == first
    file = tmp_path / "predictions.csv"
    before = file.read_bytes()
    rows = pd.read_csv(file, float_precision="round_trip")
    assert set(rows.product_id) == {"A", "C", "S", "launch"}
    assert len(rows) == 15 and rows.target_end.max() == "2011-12-08"
    assert rows[rows.product_id == "launch"].iloc[0].reason == "short"
    assert all(f["label_end"] <= f["origin"] for f in first["folds"])
    assert all(x["n"] == 15 for x in first["scores"].values())
    assert np.array_equal(
        rows.Hybrid, np.where(rows.route == "MA28", rows.MA28, rows.XGBoost)
    )
    assert summarize(rows, config["limits"])["scores"] == first["scores"]
    assert final._evaluate(path, config, tmp_path) == first
    assert file.read_bytes() == before
    fixture(path, mutate=True, gap=True)
    changed = final._evaluate(path, config, tmp_path)
    assert changed["outcome"] == "inconclusive" and changed["scored"] == 12
    later = pd.read_csv(file, float_precision="round_trip")
    cols = ["product_id", "reason", "route", *METHODS]
    pd.testing.assert_frame_equal(rows[cols].head(3), later[cols].head(3))
    assert later.Hybrid.iloc[3] != rows.Hybrid.iloc[3]
    file.write_text("bad")
    with pytest.raises(ValueError, match="checksum"):
        final.read(tmp_path)


def test_three_strict_wins_required() -> None:
    limits = final.protocol()["limits"]
    pair = {
        "MA28": dict(mae=10, bias=-1, rmse=20),
        "Hybrid": dict(mae=9, bias=1, rmse=20),
    }
    groups = {"C": pair, "sparse": pair}
    weeks = {i: pair for i in range(4)}
    for i in range(2):
        weeks[i] = {"MA28": pair["MA28"], "Hybrid": pair["MA28"]}
        assert decision(pair, weeks, groups, limits)["checks"]["weekly"] == (i == 0)
