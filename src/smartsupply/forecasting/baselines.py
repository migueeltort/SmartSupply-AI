"""Forecast one seven-day total from an immutable, regular daily history."""

from collections.abc import Callable
from functools import partial
from math import isfinite

HORIZON = 7
ALPHA = 0.1
type History = tuple[int, ...]
type Forecaster = Callable[[History], float]


def check_history(history: History) -> None:
    if not history or any(n < 0 or not isfinite(n) for n in history):
        raise ValueError("Expected finite nonnegative sales and at least one day")


def naive(history: History) -> float:
    return float(history[-1] * HORIZON)


def average(history: History, *, days: int | None = None) -> float:
    if days is not None and days < 1:
        raise ValueError("Window must be positive")
    window = history[-days:] if days else history
    return sum(window) * HORIZON / len(window)


def seasonal(history: History) -> float:
    """Summing the seven daily seasonal-naive forecasts equals MA7."""
    return (
        float(sum(history[-HORIZON:])) if len(history) >= HORIZON else average(history)
    )


def smoothing(history: History, *, alpha: float = ALPHA) -> float:
    if not 0 < alpha <= 1:
        raise ValueError("Alpha must be in (0, 1]")
    level = float(history[0])
    for n in history[1:]:
        level += alpha * (n - level)
    return level * HORIZON


def croston(history: History, *, alpha: float = ALPHA, sba: bool = False) -> float:
    if not 0 < alpha <= 1:
        raise ValueError("Alpha must be in (0, 1]")
    previous = -1
    size = interval = 0.0
    for i, n in enumerate(history):
        if not n:
            continue
        if previous == -1:
            size, interval = float(n), float(i + 1)
        else:
            size += alpha * (n - size)
            interval += alpha * (i - previous - interval)
        previous = i
    if previous == -1:
        return 0.0
    return HORIZON * size / interval * (1 - alpha / 2 if sba else 1.0)


MODELS: dict[str, Forecaster] = {
    "Naive": naive,
    "Seasonal": seasonal,
    "MA14": partial(average, days=14),
    "MA28": partial(average, days=28),
    "Mean": average,
    "SES": smoothing,
    "Croston": croston,
    "SBA": partial(croston, sba=True),
}


def predict(history: History, model: Forecaster) -> float:
    """Check inputs and outputs at the common model boundary."""
    check_history(history)
    return checked_value(model(history))


def checked_value(value: float) -> float:
    if value is None or not isfinite(value) or value < 0:
        raise ValueError("Missing or invalid forecast")
    return value
