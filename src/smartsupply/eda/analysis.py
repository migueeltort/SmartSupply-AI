"""Sparse calendar and product statistics from observed training days only."""

import csv
from collections import Counter, defaultdict
from datetime import date, timedelta
from itertools import pairwise
from math import ceil
from pathlib import Path
from statistics import correlation, mean, median, quantiles, stdev

from .protocol import START, VALIDATION, partition

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
type Series = list[tuple[date, int]]
type Calendar = dict[date, int]


def describe(values: list) -> dict:
    if not values:
        return {"n": 0}
    q = quantiles(values, method="inclusive") if len(values) > 1 else values * 3
    return dict(
        n=len(values),
        mean=mean(values),
        sd=stdev(values) if len(values) > 1 else None,
        min=min(values),
        q1=q[0],
        median=median(values),
        q3=q[2],
        max=max(values),
    )


def profile(series: Series) -> dict:
    """Intervals use only positive dates inside the observed product span."""
    positive = [(day, n) for day, n in series if n > 0]
    span = (series[-1][0] - series[0][0]).days + 1
    sizes = [n for _, n in positive]
    adi = span / len(sizes) if sizes else None
    cv2 = (stdev(sizes) / mean(sizes)) ** 2 if len(sizes) > 1 else None
    segment = "unclassified"
    if cv2 is not None and adi is not None:
        segment = ("frequent" if adi <= 7 else "sparse") + (
            " stable" if cv2 <= 1 else " variable"
        )
    return {
        "span": span,
        "observed": len(series),
        "positive": len(sizes),
        "units": sum(sizes),
        "gaps": span - len(series),
        "adi": adi,
        "cv2": cv2,
        "segment": segment,
        "short": span < 84 or len(sizes) < 12,
    }


def abc(weights: dict[str, int]) -> dict[str, str]:
    if any(n < 0 for n in weights.values()) or not sum(weights.values()):
        raise ValueError("ABC requires nonnegative weights and a positive total")
    total = sum(weights.values())
    tags = {}
    running = 0
    for sku in sorted(weights, key=lambda k: (-weights[k], k)):
        tags[sku] = (
            "A"
            if running * 100 < 80 * total
            else "B"
            if running * 100 < 95 * total
            else "C"
        )
        running += weights[sku]
    return tags


def concentration(weights: dict[str, int], tags: dict[str, str]) -> dict:
    total = sum(weights.values())
    return {
        tag: {
            "skus": sum(v == tag for v in tags.values()),
            "share": sum(weights[k] for k, v in tags.items() if v == tag) / total,
        }
        for tag in "ABC"
    }


def calendars(days: Calendar) -> dict:
    """Sum observed bookings. Provide the reporting day count alongside each total."""
    weeks = Counter()
    months = Counter()
    frequency = Counter()
    active = Counter()
    weekday = defaultdict(list)
    for day, n in sorted(days.items()):
        monday = day - timedelta(days=day.weekday())
        month = day.isoformat()[:7]
        weeks[monday.isoformat()] += n
        months[month] += n
        active[month] += 1
        frequency[monday.isoformat()] += 1
        weekday[WEEKDAYS[day.weekday()]].append(n)
    return {
        "daily": {k.isoformat(): v for k, v in sorted(days.items())},
        "weeks": dict(weeks),
        "week_days": dict(frequency),
        "months": dict(months),
        "month_days": dict(active),
        "weekday": {k: describe(weekday[k]) for k in WEEKDAYS},
    }


def histogram(values: list, edges: list) -> list[int]:
    from bisect import bisect_right

    bins = [0] * (len(edges) + 1)
    for v in values:
        bins[bisect_right(edges, v)] += 1
    return bins


def summarize(path: Path) -> tuple[dict, dict]:
    products: dict[str, Series] = defaultdict(list)
    days = Counter()
    prices = []
    priced_units = []
    unpriced = 0
    previous = None
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            day = date.fromisoformat(row["date"])
            if partition(day) != "train":
                continue
            sku = row["product_id"]
            if previous is not None and (day, sku) <= previous:
                raise ValueError("Expected strictly ordered unique daily keys")
            previous = (day, sku)
            n = int(row["units_sold"])
            products[sku].append((day, n))
            days[day] += n
            if row["price"]:
                prices.append(float(row["price"]))
                priced_units.append(n)
            else:
                unpriced += n
    if not days:
        raise ValueError("No training rows")
    profiles = {sku: profile(series) for sku, series in products.items()}
    volumes = {k: v["units"] for k, v in profiles.items()}
    total = sum(volumes.values())
    tags = abc(volumes)
    for k, v in profiles.items():
        v["abc"] = tags[k]
    pairs = sorted((n, k, d.isoformat()) for k, s in products.items() for d, n in s)
    sizes = [n for n, _, _ in pairs]
    gaps = []
    for s in products.values():
        gaps.extend(
            (b[0] - a[0]).days - 1 for a, b in pairwise(s) if (b[0] - a[0]).days > 1
        )
    inactive = (
        set(START + timedelta(days=i) for i in range((VALIDATION - START).days))
        - days.keys()
    )
    no_catalog = sum(
        sum(series[0][0] < d < series[-1][0] for d in inactive)
        for series in products.values()
    )
    ordered = sorted(volumes, key=lambda k: (-volumes[k], k))
    stats = describe(sizes)
    fence = stats["q3"] + 1.5 * (stats["q3"] - stats["q1"])
    extremes = [n for n in sizes if n > fence]
    calendar = calendars(days)
    complete = [
        n
        for d, n in calendar["weeks"].items()
        if START <= date.fromisoformat(d)
        and date.fromisoformat(d) + timedelta(days=7) <= VALIDATION
    ]
    result = {
        "start": min(days).isoformat(),
        "end": max(days).isoformat(),
        "units": total,
        "observed_days": len(days),
        "window_days": (VALIDATION - START).days,
        "product_days": stats,
        "day_totals": describe(list(days.values())),
        "product_totals": describe(list(volumes.values())),
        "calendar": calendar,
        "first_four_weeks": complete[:4],
        "last_four_weeks": complete[-4:],
        "abc": concentration(volumes, tags),
        "top": [(k, volumes[k]) for k in ordered[:10]],
        "top_decile_share": sum(volumes[k] for k in ordered[: ceil(len(ordered) / 10)])
        / total,
        "segments": dict(Counter(p["segment"] for p in profiles.values())),
        "short": sum(p["short"] for p in profiles.values()),
        "availability": {
            "gaps": sum(gaps),
            "no_catalog_records": no_catalog,
            "gap_lengths": describe(gaps),
            "zero": sizes.count(0),
            "singletons": sum(p["positive"] == 1 for p in profiles.values()),
            "observations": describe([p["observed"] for p in profiles.values()]),
            "span": describe([p["span"] for p in profiles.values()]),
            "adi": describe(
                [p["adi"] for p in profiles.values() if p["adi"] is not None]
            ),
            "cv2": describe(
                [p["cv2"] for p in profiles.values() if p["cv2"] is not None]
            ),
        },
        "outliers": {
            "fence": fence,
            "count": len(extremes),
            "units": sum(extremes),
            "top": pairs[-10:][::-1],
        },
        "price": describe(prices),
        "unpriced_days": len(sizes) - len(prices),
        "unpriced_units": unpriced,
        "price_correlation": correlation(prices, priced_units)
        if len(set(prices)) > 1 and len(set(priced_units)) > 1
        else None,
        "quantity_bins": histogram(sizes, [2, 5, 10, 20, 50, 100, 500, 1000]),
        "price_bins": histogram(prices, [0.5, 1, 2, 3, 5, 10, 20, 50]),
        "coverage_bins": histogram(
            [p["span"] for p in profiles.values()], [7, 28, 56, 84, 168, 252]
        ),
    }
    return result, profiles


def reconcile_gaps(path: Path) -> dict:
    """Audit the published full-file count using only dates and identifiers."""
    previous = {}
    observed = set()
    by_date = Counter()
    with path.open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            day = date.fromisoformat(row["date"])
            sku = row["product_id"]
            observed.add(day)
            if sku in previous:
                elapsed = (day - previous[sku]).days
                for offset in range(1, elapsed):
                    by_date[previous[sku] + timedelta(days=offset)] += 1
            previous[sku] = day
    return {
        "internal": sum(by_date.values()),
        "no_catalog_records": sum(n for d, n in by_date.items() if d not in observed),
    }
