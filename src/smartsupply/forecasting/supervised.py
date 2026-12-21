"""Advance by seven closed days. Release outcomes only after their horizon."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date

import pandas as pd

from smartsupply.eda.protocol import BOUNDARY, FINAL, START

from .backtesting import _totals, weekly_labels
from .baselines import HORIZON
from .features import _from_history, features
from .series import DAY, ORIGINS, Panel, _closed_history

INNER = (date(2011, 8, 11), date(2011, 8, 18), date(2011, 9, 8))
WEEK = HORIZON * DAY
FINAL_ORIGINS = tuple(FINAL - DAY + i * WEEK for i in range(4))
FIRST = START + ((ORIGINS[0] - START).days % HORIZON) * DAY


@dataclass(frozen=True)
class Fold:
    origin: date
    train: pd.DataFrame
    current: pd.DataFrame
    excluded_weeks: tuple[str, ...]

    final: bool = False

    def validate(self) -> None:
        if (
            self.origin not in (FINAL_ORIGINS if self.final else INNER + ORIGINS)
            or self.current.empty
            or self.train.empty
        ):
            raise ValueError("Missing or invalid forecast panel")
        for frame in (self.train, self.current):
            if frame.duplicated(["forecast_origin", "product_id"]).any() or any(
                t.weekday() != 3 or t < START or start != t + DAY or end != t + WEEK
                for t, start, end in frame[
                    ["forecast_origin", "target_start", "target_end"]
                ]
                .drop_duplicates()
                .itertuples(index=False, name=None)
            ):
                raise ValueError("Invalid origin or horizon keys")
        if (
            self.train.target_end.max() > self.origin
            or (self.train.age < HORIZON).any()
            or not self.current.forecast_origin.eq(self.origin).all()
            or "actual_units" in self.current
        ):
            raise ValueError("Incomplete label or invalid as-of split")


def folds(
    panel: Panel, until: date = ORIGINS[-1], *, single: bool = False
) -> Iterator[Fold]:
    if until not in ORIGINS:
        raise ValueError("Origin outside validation")
    yield from scheduled_folds(
        panel, (until,) if single else tuple(t for t in ORIGINS if t <= until)
    )


def scheduled_folds(panel: Panel, schedule: tuple[date, ...]) -> Iterator[Fold]:
    if (
        not schedule
        or tuple(sorted(set(schedule))) != schedule
        or any(t not in INNER + ORIGINS for t in schedule)
    ):
        raise ValueError("Invalid development schedule")
    yield from _expand(panel, schedule)


def _expand(
    panel: Panel, schedule: tuple[date, ...], *, final: bool = False
) -> Iterator[Fold]:
    if final and (schedule != FINAL_ORIGINS or schedule[-1] + WEEK >= BOUNDARY):
        raise ValueError("Invalid locked dates")
    until = schedule[-1]
    history: list[pd.DataFrame] = []
    excluded: list[str] = []
    origin = FIRST
    while origin <= until:
        current = (
            _from_history(_closed_history(panel, origin), origin)
            if final and origin in FINAL_ORIGINS
            else features(panel, origin)
        )
        if origin in schedule:
            if not history:
                raise ValueError("No complete training weeks")
            yield Fold(
                origin,
                pd.concat(history, ignore_index=True),
                current,
                tuple(excluded),
                final,
            )
        if origin == until:
            break
        # The next fit is at least one full week later.
        actual, missing = (
            _totals(panel, origin + DAY, origin + WEEK)
            if final
            else weekly_labels(panel, origin)
        )
        if missing:
            excluded.append(origin.isoformat())
        elif not current.empty:
            labeled = current.loc[current.age >= HORIZON].copy()
            if not labeled.empty:
                labeled["actual_units"] = [actual[k] for k in labeled.product_id]
                history.append(labeled)
        origin += WEEK
