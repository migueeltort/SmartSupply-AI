"""Known-answer and temporal isolation checks using synthetic histories."""

import csv
import json
from datetime import date
from pathlib import Path
from xml.parsers.expat import ParserCreate

import pytest

from smartsupply.eda.protocol import BOUNDARY, FINAL, START, VALIDATION
from smartsupply.forecasting import report
from smartsupply.forecasting.backtesting import backtest
from smartsupply.forecasting.baselines import (
    MODELS,
    average,
    croston,
    predict,
    seasonal,
    smoothing,
)
from smartsupply.forecasting.metrics import score
from smartsupply.forecasting.results import export
from smartsupply.forecasting.series import (
    DAY,
    ORIGINS,
    Panel,
    known,
    regularize,
    training_prefix,
)


@pytest.mark.parametrize("name", MODELS)
def test_constants_and_short_history(name: str) -> None:
    model = MODELS[name]
    assert predict((0,) * 32, model) == 0
    expected = 21 * 0.95 if name == "SBA" else 21
    for history in ((3,), (3,) * 56):
        assert predict(history, model) == pytest.approx(expected)
    with pytest.raises(ValueError):
        predict((), model)


def test_levels_and_windows() -> None:
    h = tuple(range(1, 36))
    assert predict(h, MODELS["Naive"]) == 245
    assert seasonal(h) == average(h, days=7) == 224
    assert seasonal((2, 6)) == average((2, 6), days=7) == 28
    assert predict(h, MODELS["MA14"]) == 199.5
    assert predict(h, MODELS["MA28"]) == 150.5
    assert predict(h, MODELS["Mean"]) == 126
    assert smoothing((2, 4, 0), alpha=0.5) == 10.5
    with pytest.raises(ValueError):
        average(h, days=0)


def test_intermittent_updates_only_at_positive_events() -> None:
    h = (0, 4, 0, 0, 8, 0)
    assert croston(h, alpha=0.5) == pytest.approx(7 * 6 / 2.5)
    assert croston(h, alpha=0.5, sba=True) == pytest.approx(7 * 6 / 2.5 * 0.75)
    assert croston(h) == croston(h[:-1])
    for alpha in (0, -1, 1.1, float("nan")):
        for model in (croston, smoothing):
            with pytest.raises(ValueError):
                model(h, alpha=alpha)


def test_signed_pooled_metrics_and_undefined_ratios() -> None:
    result = score([0, 2, 8], [1, 1, 6])
    assert result == pytest.approx(
        dict(n=3, volume=10, mae=4 / 3, rmse=2**0.5, wape=40, bias=-2 / 3)
    )
    assert score([0, 0], [3, 0])["wape"] is None
    assert score([0], [3])["bias"] == 3
    assert score([], [])["mae"] is None
    assert score([1], [0])["wape"] == 100
    with pytest.raises(ValueError):
        score([1], [])


@pytest.mark.parametrize("bad", [float("inf"), float("nan"), None, -1])
def test_bad_forecast_never_reduces_the_panel(bad: float | None) -> None:
    with pytest.raises(ValueError):
        score([2], [bad])
    with pytest.raises(ValueError):
        predict((1,), lambda h: bad)


@pytest.fixture
def panel() -> Panel:
    data = {START: {"A": 1, "B": 2}, ORIGINS[0]: {"A": 7}}
    for i in range(56):
        day = VALIDATION + i * DAY
        if day.weekday() != 5:
            data[day] = {"A": 1}
    data[VALIDATION]["new"] = 17
    return data


def test_inactive_and_new_products_and_origin_schedule(panel: Panel) -> None:
    exp = backtest(panel)
    assert len(exp.folds) == 8
    assert exp.folds[0]["new_skus"] == 1 and exp.folds[0]["new_units"] == 17
    assert len(exp.cases) == 2 + 7 * 3
    assert all(c.complete and set(c.forecast) == set(MODELS) for c in exp.cases)
    assert all(c.recorded == 0 and not c.observed for c in exp.cases if c.sku == "B")
    assert all(c.groups["abc"] == "entrant" for c in exp.cases if c.sku == "new")
    for i, f in enumerate(exp.folds):
        assert f["training_days"] == 289 + 7 * i
        assert date.fromisoformat(f["target_start"]) == VALIDATION + 7 * i * DAY
        assert (
            date.fromisoformat(f["target_end"])
            == VALIDATION + (7 * i + 6) * DAY
            < FINAL
        )
    assert exp.cases[0].recorded == 6
    assert set(known(panel, ORIGINS[0])) == {"A", "B"}
    with pytest.raises(ValueError):
        known(panel, FINAL - DAY)


def test_prediction_independent_of_future_and_final(panel: Panel) -> None:
    first = backtest(panel)
    panel[FINAL] = {"future": 5000, "A": 100000}
    panel[BOUNDARY] = {"23843": 80995}
    assert backtest(panel).cases == first.cases
    panel[VALIDATION + 7 * DAY] = {"A": 99999, "later": 5}
    changed = backtest(panel)

    def earlier(cases: list) -> list:
        return [
            (c.sku, c.forecast, c.gap_forecast, c.adjusted, c.groups)
            for c in cases
            if c.origin <= ORIGINS[1]
        ]

    assert earlier(first.cases) == earlier(changed.cases)
    assert first.cases != changed.cases


def test_missing_weekday_is_a_shared_flag(panel: Panel, tmp_path: Path) -> None:
    del panel[VALIDATION]
    result = backtest(panel)
    assert result.folds[0]["unexpected_silence"] == ["2011-09-16"]
    summary = export(result, tmp_path)
    for name in MODELS:
        assert summary["scores"][name]["n"] == 14
        assert summary["sensitivity"]["all_recorded"][name]["n"] == 16
    with (tmp_path / "predictions.csv").open() as stream:
        first = next(csv.DictReader(stream))
        assert first["actual_units"] == "" and first["recorded_units"] == "5"


def test_history_sensitivity_preserves_gross_and_does_not_pad_before_launch() -> None:
    origin = ORIGINS[0]
    history = regularize([(origin - 7 * DAY, 3)], origin, [origin], "A")
    assert len(history.values) == 8
    assert history.values[-1] == 0 and history.gaps[-1] == 3
    order = regularize([(date(2011, 1, 18), 74220)], origin, [], "23166")
    assert order.values[0] == 74220 and order.adjusted[0] == 5


def test_file_reader_stops_before_reserved_labels(tmp_path: Path) -> None:
    path = tmp_path / "sales.csv"
    path.write_text(
        "date,product_id,units_sold\n2011-11-10,A,2\n2011-11-11,B,forbidden\n"
    )
    assert training_prefix(path, BOUNDARY) == {FINAL - DAY: {"A": 2}}


def test_repeatable_exports(
    panel: Panel, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(report, "load", lambda root: panel)
    run1 = report.run(tmp_path)
    run2 = report.run(tmp_path)
    assert run1["metrics_sha256"] == run2["metrics_sha256"]
    assert len(report.inspect(tmp_path, "A")) == 8 * len(MODELS)
    out = tmp_path / "charts"
    scores = report.report(tmp_path, out)
    assert scores["Mean"]["n"] == 23
    for svg in out.glob("*.svg"):
        ParserCreate().Parse(svg.read_bytes(), True)
    result = json.loads((out / "metrics.json").read_text())
    assert result["forecast_count"] == result["score_count"]
    (tmp_path / "baselines/predictions.csv").write_text("tampered")
    with pytest.raises(ValueError, match="checksum"):
        report.inspect(tmp_path, "A")
