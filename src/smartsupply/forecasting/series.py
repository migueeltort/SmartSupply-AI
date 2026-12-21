"""Load a pinned chronological prefix and regularize only information known at close."""

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from smartsupply.data.pipeline import output_dir
from smartsupply.data.snapshots import digest
from smartsupply.eda.analysis import Series, abc, profile
from smartsupply.eda.protocol import FINAL, SALES, SNAPSHOT, START, VALIDATION

from .baselines import HORIZON, History

DAY = timedelta(days=1)
ORIGINS = tuple(VALIDATION - DAY + i * HORIZON * DAY for i in range(8))
type Panel = dict[date, dict[str, int]]


def training_prefix(path: Path, stop: date = FINAL) -> Panel:
    panel: Panel = {}
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            day = date.fromisoformat(row["date"])
            if day >= min(FINAL, stop):
                break
            sku = row["product_id"]
            units = int(row["units_sold"])
            if day < START or units < 0 or sku in panel.setdefault(day, {}):
                raise ValueError("Invalid daily key or units")
            panel[day][sku] = units
    return panel


def load(root: Path, stop: date = FINAL) -> Panel:
    path = output_dir(root, SNAPSHOT) / "sales.csv"
    # The digest verifies the whole artifact. Only parse units before FINAL.
    if digest(path) != SALES:
        raise ValueError("Expected the audited daily-v2 sales.csv")
    return training_prefix(path, stop)


def known(panel: Panel, origin: date) -> dict[str, Series]:
    if origin not in ORIGINS:
        raise ValueError("Only the eight approved validation origins are allowed")
    return history_through(panel, origin)


def history_through(panel: Panel, origin: date) -> dict[str, Series]:
    """Include only observations available by the specified close."""
    if not START <= origin <= ORIGINS[-1]:
        raise ValueError("Origin outside development history")
    return _closed_history(panel, origin)


def _closed_history(panel: Panel, origin: date) -> dict[str, Series]:
    series: dict[str, Series] = defaultdict(list)
    for i in range((origin - START).days + 1):
        day = START + i * DAY
        for sku, n in panel.get(day, {}).items():
            series[sku].append((day, n))
    return dict(series)


def segments(panel: Panel) -> dict[str, dict[str, str]]:
    initial = known(panel, ORIGINS[0])
    if not initial:
        return {}
    profiles = {sku: profile(s) for sku, s in initial.items()}
    volumes = {k: v["units"] for k, v in profiles.items()}
    tags = abc(volumes) if sum(volumes.values()) else {}
    return {
        sku: {
            "abc": tags.get(sku, "unclassified"),
            "pattern": v["segment"],
            "frequency": "unknown"
            if v["cv2"] is None
            else ("frequent" if v["adi"] <= 7 else "sparse"),
            "variation": "unknown"
            if v["cv2"] is None
            else ("stable" if v["cv2"] <= 1 else "variable"),
            "history": "short" if v["short"] else "established",
        }
        for sku, v in profiles.items()
    }


def silent_days(panel: Panel, start: date, end: date) -> list[date]:
    return [
        day
        for i in range((end - start).days + 1)
        if (day := start + i * DAY).weekday() != 5 and not panel.get(day)
    ]


@dataclass(frozen=True)
class Regular:
    values: History
    gaps: History
    adjusted: History


def regularize(series: Series, origin: date, gaps: list[date], sku: str) -> Regular:
    """Only call with the origin's observed prefix. Do not pad before first activity."""
    if not series or series[-1][0] > origin or origin not in ORIGINS:
        raise ValueError("Invalid history for this origin")
    start = series[0][0]
    values = calendar_values(series, origin)
    imputed = values.copy()
    for day in gaps:
        offset = (day - start).days
        if offset >= HORIZON:
            imputed[offset] = values[offset - HORIZON]
    adjusted = values.copy()
    # Known training reversal, available before every validation origin.
    event = date(2011, 1, 18)
    if sku == "23166" and start <= event <= origin:
        offset = (event - start).days
        if adjusted[offset] >= 74215:
            adjusted[offset] -= 74215
    return Regular(tuple(values), tuple(imputed), tuple(adjusted))


def calendar_values(series: Series, origin: date) -> list[int]:
    """Phase 4 calendar convention, shared with historical supervised rows."""
    if not series or series[-1][0] > origin:
        raise ValueError("Expected a nonempty closed history")
    start = series[0][0]
    values = [0] * ((origin - start).days + 1)
    for day, n in series:
        values[(day - start).days] = n
    return values
