"""One global product cross-section as of a historical Thursday close."""

from datetime import date
from math import cos, sin, sqrt, tau

import pandas as pd

from smartsupply.eda.analysis import Series, abc, profile

from .baselines import HORIZON
from .series import DAY, Panel, calendar_values, history_through

LAGS = (1, 7, 14, 28)
WINDOWS = (7, 14, 28, 56)
FEATURES = (
    *(f"lag_{k}" for k in LAGS),
    *(f"mean_{k}" for k in WINDOWS),
    "std_28",
    "max_28",
    "active_28",
    "since_sale",
    "age",
    "adi",
    "cv2",
    "cv2_missing",
    "abc_a",
    "abc_b",
    "month_sin",
    "month_cos",
)
KEYS = ("product_id", "forecast_origin", "target_start", "target_end")


def product_features(series: Series, origin: date) -> tuple[float, ...]:
    values = calendar_values(series, origin)
    age = len(values)
    recent = values[-28:]
    avg = sum(recent) / len(recent)
    stats = profile(series)
    last = next(((origin - d).days for d, n in reversed(series) if n), age)
    return (
        *(values[-k] if age >= k else 0 for k in LAGS),
        *(sum(values[-k:]) / min(age, k) for k in WINDOWS),
        sqrt(sum((x - avg) ** 2 for x in recent) / len(recent)),
        max(recent),
        sum(x > 0 for x in recent) / len(recent),
        last,
        age,
        stats["adi"] or 0,
        stats["cv2"] or 0,
        int(stats["cv2"] is None),
    )


def features(panel: Panel, origin: date) -> pd.DataFrame:
    if origin.weekday() != 3:
        raise ValueError("Expected a Thursday origin")
    history = history_through(panel, origin)
    return _from_history(history, origin)


def _from_history(history: dict[str, Series], origin: date) -> pd.DataFrame:
    volumes = {sku: sum(n for _, n in events) for sku, events in history.items()}
    tags = abc(volumes) if sum(volumes.values()) else {}
    first = origin + DAY
    angle = tau * (first.month - 1) / 12
    rows = [
        (
            sku,
            origin,
            first,
            origin + HORIZON * DAY,
            *product_features(history[sku], origin),
            int(tags.get(sku) == "A"),
            int(tags.get(sku) == "B"),
            sin(angle),
            cos(angle),
        )
        for sku in sorted(history)
    ]
    return pd.DataFrame(rows, columns=KEYS + FEATURES)
