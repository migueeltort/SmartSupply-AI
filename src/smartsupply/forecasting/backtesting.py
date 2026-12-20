"""Issue a complete panel first, then attach validation labels."""

from collections import Counter
from dataclasses import dataclass
from datetime import date
from time import perf_counter

from smartsupply.eda.protocol import FINAL, START

from .baselines import HORIZON, MODELS, Forecaster, check_history, checked_value
from .series import DAY, ORIGINS, Panel, known, regularize, segments, silent_days

type Forecasts = dict[str, float]


@dataclass(frozen=True)
class Case:
    sku: str
    origin: date
    forecast: Forecasts
    gap_forecast: Forecasts
    adjusted: Forecasts
    recorded: int
    complete: bool
    observed: bool
    groups: dict[str, str]


@dataclass
class Experiment:
    cases: list[Case]
    folds: list[dict]
    timings: Counter[str]


def issue(
    panel: Panel, origin: date, models: dict[str, Forecaster], timings: Counter[str]
) -> dict[str, tuple[Forecasts, Forecasts, Forecasts]]:
    history = known(panel, origin)
    if not history or not models:
        raise ValueError("Empty history or model set")
    gaps = silent_days(panel, START, origin)
    series = {k: regularize(history[k], origin, gaps, k) for k in sorted(history)}
    for row in series.values():
        check_history(row.values)
    results: dict[str, tuple[Forecasts, Forecasts, Forecasts]] = {
        k: ({}, {}, {}) for k in series
    }
    for name, model in models.items():
        start = perf_counter()
        for sku, row in series.items():
            results[sku][0][name] = checked_value(model(row.values))
        timings[name] += perf_counter() - start
        for sku, row in series.items():
            primary, gap, adjusted = results[sku]
            gap[name] = (
                checked_value(model(row.gaps))
                if row.gaps != row.values
                else primary[name]
            )
            adjusted[name] = (
                checked_value(model(row.adjusted))
                if row.adjusted != row.values
                else primary[name]
            )
    return results


def backtest(panel: Panel, models: dict[str, Forecaster] | None = None) -> Experiment:
    models = MODELS if models is None else models
    exp = Experiment([], [], Counter())
    cohorts = segments(panel)
    new = {
        k: "entrant" for k in ("abc", "pattern", "history", "variation", "frequency")
    }
    for origin in ORIGINS:
        predictions = issue(panel, origin, models, exp.timings)
        start = origin + DAY
        end = origin + HORIZON * DAY
        actual, missing = weekly_labels(panel, origin)
        cold = actual.keys() - predictions.keys()
        exp.folds.append(
            {
                "origin": origin.isoformat(),
                "target_start": start.isoformat(),
                "target_end": end.isoformat(),
                "training_days": (origin - START).days + 1,
                "history_gaps": len(silent_days(panel, START, origin)),
                "unexpected_silence": [d.isoformat() for d in missing],
                "catalog_dates": sum(
                    bool(panel.get(start + i * DAY)) for i in range(HORIZON)
                ),
                "eligible": len(predictions),
                "new_skus": len(cold),
                "new_units": sum(actual[k] for k in cold),
                "all_units": sum(actual.values()),
                "no_row": len(predictions.keys() - actual.keys()),
            }
        )
        for sku, (pred, gap, adj) in predictions.items():
            exp.cases.append(
                Case(
                    sku,
                    origin,
                    pred,
                    gap,
                    adj,
                    actual[sku],
                    not missing,
                    sku in actual,
                    cohorts.get(sku, new),
                )
            )
    return exp


def weekly_labels(panel: Panel, origin: date) -> tuple[Counter[str], list[date]]:
    """Gross totals and unexpected catalog silence for one development week."""
    start = origin + DAY
    end = origin + HORIZON * DAY
    if origin < START or end >= FINAL:
        raise ValueError("Target outside development history")
    return _totals(panel, start, end)


def _totals(panel: Panel, start: date, end: date) -> tuple[Counter[str], list[date]]:
    actual: Counter[str] = Counter()
    for i in range(HORIZON):
        actual.update(panel.get(start + i * DAY, {}))
    return actual, silent_days(panel, start, end)
