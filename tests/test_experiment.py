"""Small synthetic development panels only."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from smartsupply.eda.protocol import FINAL, START
from smartsupply.forecasting.experiment import METHODS, evaluate, route, select
from smartsupply.forecasting.search import LIMIT, Ledger, Spec, choose_features
from smartsupply.forecasting.series import DAY, ORIGINS, Panel
from smartsupply.forecasting.supervised import INNER, WEEK, scheduled_folds


@pytest.fixture
def sample() -> Panel:
    panel = {}
    for i in range((FINAL - START).days):
        panel[START + i * DAY] = {"A": 100 + i % 7, "B": 10, "C": 1}
        if i % 20 == 0:
            panel[START + i * DAY]["sparse"] = 2
    panel[ORIGINS[0]]["launch"] = 3
    return panel


def test_inner_prefix_and_reserved_guard(sample: Panel, tmp_path: Path) -> None:
    before = list(scheduled_folds(sample, INNER))
    sample[ORIGINS[0] + DAY] = {"future": 90000}
    after = list(scheduled_folds(sample, INNER))
    for a, b in zip(before, after, strict=True):
        a.validate()
        assert a.train.target_end.max() <= a.origin and a.origin + WEEK <= ORIGINS[0]
        pd.testing.assert_frame_equal(a.train, b.train)
        pd.testing.assert_frame_equal(a.current, b.current)
    with pytest.raises(ValueError):
        list(scheduled_folds(sample, (FINAL - DAY,)))
    sample[FINAL] = {"future": 10}
    with pytest.raises(ValueError, match="Reserved"):
        evaluate(sample, tmp_path / "bad")
    assert not (tmp_path / "bad").exists()


def test_route_boundaries() -> None:
    assert route(6, 1, 1, 0) == ("MA28", "short")
    for age in (7, 28):
        assert route(age, 0, 20, 1) == ("XGBoost", "recent")
    assert route(29, 1, 7, 0) == ("XGBoost", "frequent_A")
    for args in [(29, 1, 7.01, 0), (29, 0, 1, 0), (29, 1, 1, 1)]:
        assert route(*args) == ("MA28", "other")


def test_ablation_and_budget(sample: Panel, tmp_path: Path) -> None:
    full = Spec("Ridge", 0)
    less = Spec("Ridge", 0, ("max_28",))
    scores = {full: dict(mae=100, rmse=120), less: dict(mae=99.5, rmse=120)}
    assert choose_features(full, scores) == less
    scores[less]["rmse"] = 121
    assert choose_features(full, scores) == full
    ledger = Ledger(tmp_path / "ledger.json", [{}] * LIMIT)
    with pytest.raises(ValueError, match="exhausted"):
        ledger.issue(full, next(scheduled_folds(sample, INNER)), np.zeros(4))


def test_selection_and_segment_veto() -> None:
    pooled = {k: dict(mae=100, rmse=120, bias=-2) for k in METHODS}
    weeks = {
        i: {k: dict(mae=100 if k == "MA28" else 99) for k in METHODS} for i in range(8)
    }
    segments = {key: {k: dict(mae=100) for k in METHODS} for key in ("C", "sparse")}
    assert select(pooled, weeks, segments)["selected"] == "MA28"
    pooled["Ridge"].update(mae=99, rmse=119)
    pooled["XGBoost"].update(mae=98.95)
    assert select(pooled, weeks, segments)["selected"] == "Ridge"
    segments["C"]["Ridge"]["mae"] = 106
    assert select(pooled, weeks, segments)["selected"] == "XGBoost"
    for i in range(4):
        weeks[i]["XGBoost"]["mae"] = 101
    assert select(pooled, weeks, segments)["selected"] == "MA28"


def test_complete_fixture_experiment(sample: Panel, tmp_path: Path) -> None:
    folder = tmp_path / "experiment"
    results = evaluate(sample, folder)
    fits = json.loads((folder / "fits.json").read_text())["fits"]
    search = json.loads((folder / "search.json").read_text())
    assert len(fits) == 46 and len(search["trials"]) == 10
    assert [len(r["features"]) for r in fits].count(19) >= 6
    assert all(
        r["label_end"] <= r["origin"] and r["status"] == "complete" for r in fits
    )
    assert len(results["weeks"]) == 8
    rows = pd.read_csv(folder / "predictions.csv")
    assert rows.target_end.max() == "2011-11-10"
    assert all(s["n"] == len(rows) for s in results["scores"].values())
    assert np.array_equal(
        rows.Hybrid, np.where(rows.route == "MA28", rows.MA28, rows.XGBoost)
    )
    assert set(rows.reason) == {"short", "recent", "frequent_A", "other"}
    with pytest.raises(FileExistsError):
        evaluate(sample, folder)
