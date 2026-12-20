"""Small fully local supervised examples, including temporal adversarial changes."""

import csv
import json
from dataclasses import replace
from pathlib import Path
from xml.parsers.expat import ParserCreate

import numpy as np
import pandas as pd
import pytest

from smartsupply.eda.protocol import BOUNDARY, FINAL, START, VALIDATION
from smartsupply.forecasting import ml_charts, ml_report
from smartsupply.forecasting.backtesting import backtest, weekly_labels
from smartsupply.forecasting.features import FEATURES, features
from smartsupply.forecasting.metrics import score
from smartsupply.forecasting.ml_backtesting import (
    METHODS,
    REFERENCES,
    check_reference,
    evaluate,
)
from smartsupply.forecasting.ml_models import NAMES, estimator, fit_predict, nonnegative
from smartsupply.forecasting.series import DAY, ORIGINS, Panel
from smartsupply.forecasting.supervised import WEEK, Fold, folds


@pytest.fixture
def sample() -> Panel:
    panel = {}
    for i in range((FINAL - START).days):
        day = START + i * DAY
        panel[day] = {"A": 1 + i % 9, "B": 2 + i % 4}
        if i % 16 == 0:
            panel[day]["C"] = 6
    panel[START]["inactive"] = 2
    panel[ORIGINS[0]]["launch"] = 3
    panel[VALIDATION]["new"] = 17
    return panel


@pytest.fixture
def first(sample: Panel) -> Fold:
    return next(folds(sample, ORIGINS[0]))


def test_lag_origins_and_windows() -> None:
    origin = ORIGINS[0]
    panel = {origin - (i - 1) * DAY: {"A": i} for i in range(1, 60)}
    panel[origin + DAY] = {"A": 5000, "future": 7000}
    row = features(panel, origin).iloc[0]
    assert [row[f"lag_{i}"] for i in (1, 7, 14, 28)] == [1, 7, 14, 28]
    assert [row[f"mean_{i}"] for i in (7, 14, 28, 56)] == [4, 7.5, 14.5, 28.5]
    assert row.std_28 == pytest.approx(np.std(np.arange(1, 29)))
    assert row.max_28 == 28 and row.abc_a == 1
    assert row.age == 59 and row.active_28 == 1 and row.since_sale == 0
    assert row.adi == 1 and row.cv2_missing == 0
    assert row.target_start == VALIDATION and row.target_end == origin + WEEK
    assert len(FEATURES) == 20 and "product_id" not in FEATURES


def test_sparse_and_cold_features() -> None:
    origin = ORIGINS[0]
    df = features({origin - 2 * DAY: {"A": 3}, origin + DAY: {"A": 8}}, origin)
    row = df.iloc[0]
    assert row.lag_1 == row.lag_7 == 0
    assert (
        row.since_sale == 2 and row.age == 3 and row.active_28 == pytest.approx(1 / 3)
    )
    assert row.mean_28 == 1 and row.cv2_missing == 1 and row.cv2 == 0


def test_labels_are_complete_and_silent_weeks_are_zero(first: Fold) -> None:
    first.validate()
    assert first.train.target_end.max() == ORIGINS[0]
    assert "actual_units" not in first.current
    assert (
        first.train.loc[first.train.product_id == "inactive", "actual_units"]
        .eq(0)
        .all()
    )
    assert "new" not in first.current.product_id.values
    assert "launch" not in first.train.product_id.values
    assert first.train.age.min() >= 7
    last = first.train[first.train.target_end == first.origin]
    assert last.loc[last.product_id == "A", "actual_units"].item() == sum(
        1 + i % 9 for i in range(282, 289)
    )


def test_incomplete_labels_rejected(first: Fold) -> None:
    leaking = first.train.copy()
    for col in ("target_end", "target_start", "forecast_origin"):
        leaking.loc[0, col] = getattr(first.current, col).iloc[0]
    with pytest.raises(ValueError, match="Incomplete"):
        replace(first, train=leaking).validate()
    with pytest.raises(ValueError):
        replace(first, current=first.current.assign(actual_units=2)).validate()


def test_training_reporting_gap(sample: Panel) -> None:
    del sample[ORIGINS[0] - DAY]
    fold = next(folds(sample))
    assert fold.train.target_end.max() == ORIGINS[0] - WEEK
    assert (ORIGINS[0] - WEEK).isoformat() in fold.excluded_weeks


@pytest.mark.parametrize("name", NAMES)
def test_models_fit_with_fallback_and_reproduce(first: Fold, name: str) -> None:
    fallback = np.full(len(first.current), 21.0)
    a = fit_predict(first, fallback, (name,))[name]
    b = fit_predict(first, fallback, (name,))[name]
    assert a.fallback.sum() == 1 and a.values[a.fallback].item() == 21
    assert np.isfinite(a.values).all() and (a.values >= 0).all()
    assert np.allclose(a.values, b.values, rtol=0, atol=1e-10)
    assert a.fit_seconds >= 0 and a.predict_seconds >= 0


def test_ridge_scaler_is_fitted_on_training_only(first: Fold) -> None:
    model = estimator("Ridge", 1.0)
    x = first.train.loc[:, FEATURES]
    model.fit(x, first.train.actual_units)
    assert np.allclose(model[0].mean_, x.mean().to_numpy())
    assert model[0].n_samples_seen_ == len(first.train)


def test_later_changes_cannot_affect_fit_or_prediction(sample: Panel) -> None:
    origin = ORIGINS[1]
    a = next(folds(sample, origin, single=True))
    sample[origin + DAY] = {"A": 900000, "future": 99}
    sample[FINAL] = {"new": 100000}
    sample[BOUNDARY] = {"something": 200000}
    b = next(folds(sample, origin, single=True))
    pd.testing.assert_frame_equal(a.train, b.train)
    pd.testing.assert_frame_equal(a.current, b.current)
    fallback = np.ones(len(a.current))
    first = fit_predict(a, fallback)
    second = fit_predict(b, fallback)
    for k in NAMES:
        np.testing.assert_allclose(
            first[k].values, second[k].values, rtol=0, atol=1e-10
        )
        assert first[k].importance == second[k].importance


def test_reserved_period_cannot_be_requested(sample: Panel) -> None:
    for fn in (
        lambda: next(folds(sample, FINAL - DAY)),
        lambda: features(sample, FINAL - DAY),
        lambda: weekly_labels(sample, FINAL - DAY),
    ):
        with pytest.raises(ValueError):
            fn()
    assert ORIGINS[-1] + WEEK == FINAL - DAY


def test_clipping_and_invalid_forecasts() -> None:
    assert nonnegative(np.array([-3.0, 0.0, 3.0])).tolist() == [0, 0, 3]
    for v in (np.nan, np.inf):
        with pytest.raises(ValueError):
            nonnegative(np.array([v]))


def test_paired_export_and_shared_metrics(sample: Panel, tmp_path: Path) -> None:
    ref = backtest(sample, REFERENCES)
    path = tmp_path / "predictions.csv"
    s, t = evaluate(sample, path)
    assert len(s["folds"]) == 8
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == len(ref.cases) * len(METHODS)
    assert max(r["target_end"] for r in rows) < FINAL.isoformat()
    for k in METHODS:
        sub = [r for r in rows if r["model"] == k]
        assert [
            (r["product_id"], r["forecast_origin"], int(r["actual_units"])) for r in sub
        ] == [(c.sku, c.origin.isoformat(), c.recorded) for c in ref.cases]
        assert s["scores"][k] == score(
            [c.recorded for c in ref.cases], [float(r["predicted_units"]) for r in sub]
        )
        if k in NAMES:
            assert sum(s["paired_vs_ma28"][k].values()) == len(ref.cases)
            assert s["fallback"][k] + s["model_predictions"][k] == len(ref.cases)
    with pytest.raises(ValueError, match="reference"):
        check_reference(s["scores"])
    out = tmp_path / "charts"
    ml_charts.render(out, s, t)
    assert len(list(out.glob("*.svg"))) == 10
    for p in out.glob("*.svg"):
        ParserCreate().Parse(p.read_bytes(), True)


def test_cli_artifact_integrity(
    tmp_path: Path, sample: Panel, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ml_report, "load", lambda root, stop: sample)
    result = ml_report.prepare(tmp_path, ORIGINS[0])
    folder = tmp_path / "ml" / ORIGINS[0].isoformat()
    assert result["training_rows"] == len(pd.read_csv(folder / "training.csv"))
    assert "actual_units" not in pd.read_csv(folder / "features.csv")
    ml_report.prepare(tmp_path, ORIGINS[0], "Ridge")
    assert json.loads((folder / "fit-Ridge.json").read_text())["fallback"]["Ridge"] == 1
    (folder.parent / "run.json").write_text('{"metrics_sha256":"bad"}')
    (folder.parent / "metrics.json").write_text("{}")
    with pytest.raises(ValueError, match="checksum"):
        ml_report.read(tmp_path)


def test_persistence_only_on_request(tmp_path: Path, first: Fold) -> None:
    from smartsupply.data.snapshots import digest

    fallback = np.ones(len(first.current))
    fit_predict(first, fallback, ("Ridge",))
    assert not list(tmp_path.iterdir())
    fit_predict(first, fallback, ("Ridge",), save_to=tmp_path)
    assert (tmp_path / "Ridge.joblib").stat().st_size > 0
    assert len(digest(tmp_path / "Ridge.joblib")) == 64


def test_reporting_gap_cannot_silently_change_validation(
    sample: Panel, tmp_path: Path
) -> None:
    del sample[VALIDATION]
    with pytest.raises(ValueError, match="Incomplete validation week"):
        evaluate(sample, tmp_path / "bad.csv")
    assert not (tmp_path / "bad.csv").exists()


def test_holdout_mutation_preserves_all_predictions(
    sample: Panel, tmp_path: Path
) -> None:
    a, _ = evaluate(sample, tmp_path / "original.csv")
    sample[FINAL] = {"A": 8888, "extra": 99}
    sample[BOUNDARY] = {"C": 40000}
    b, _ = evaluate(sample, tmp_path / "changed.csv")
    assert (tmp_path / "original.csv").read_bytes() == (
        tmp_path / "changed.csv"
    ).read_bytes()
    assert a == b
