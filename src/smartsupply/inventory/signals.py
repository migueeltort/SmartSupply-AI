"""Adapter from closed daily bookings to a dated weekly replenishment signal."""

from datetime import date

from smartsupply.eda.protocol import START
from smartsupply.forecasting.baselines import (
    HORIZON,
    MODELS,
    Forecaster,
    History,
    average,
    check_history,
    checked_value,
    seasonal,
)
from smartsupply.forecasting.series import (
    DAY,
    ORIGINS,
    Panel,
    calendar_values,
    known,
    silent_days,
)

from .policy import Signal

WEEK = HORIZON * DAY


def signal(
    history: History,
    origin: date,
    gaps: set[date],
    provider: Forecaster = MODELS["MA28"],
) -> Signal:
    """Use only the supplied calendar prefix, including for historical predictions."""
    if origin not in ORIGINS or not history or len(history) > (origin - START).days + 1:
        raise ValueError("Invalid closed weekly prefix")
    check_history(history)
    gap_weeks = {(origin - g).days // HORIZON for g in gaps if g <= origin}
    first = origin - (len(history) - 1) * DAY
    opening = next(t for t in ORIGINS if t >= first)
    initial = history[: (opening - first).days + 1]
    fixed = average(initial, days=56)
    errors: list[list[float]] = [[] for _ in range(5)]
    # Walk back from Thursday in complete closed weeks. One historical
    # prediction per origin, reused for all consecutive block lengths.
    weeks: list[int] = []
    complete: list[bool] = []
    peak = 0
    for end in range(len(history), HORIZON - 1, -HORIZON):
        start = end - HORIZON
        booked = sum(history[start:end])
        peak = max(peak, booked)
        weeks.append(booked)
        complete.append(len(weeks) - 1 not in gap_weeks)
        if start == 0:
            break
        past = checked_value(provider(history[:start]))
        for k in range(1, min(4, len(weeks)) + 1):
            if not complete[-k]:
                break
            errors[k].append(sum(weeks[-k:]) - k * past)
    # Include the observed part of the earliest week in the fallback peak.
    peak = max(peak, sum(history[: len(history) % HORIZON]))
    return Signal(
        checked_value(provider(history)),
        seasonal(history),
        fixed,
        tuple(tuple(sorted(a)) for a in errors),
        peak,
    )


def at_close(panel: Panel, product_id: str, origin: date) -> Signal:
    history = known(panel, origin)
    if product_id not in history:
        raise ValueError("Product not yet known at this origin")
    return signal(
        tuple(calendar_values(history[product_id], origin)),
        origin,
        set(silent_days(panel, START, origin)),
    )
