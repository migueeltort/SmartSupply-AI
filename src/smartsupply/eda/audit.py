"""Reconcile training lines with v2 decisions and isolate the boundary check."""

import csv
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from statistics import median

from smartsupply.data.pipeline import SKU, parse_line
from smartsupply.data.readers import Row, read_rows
from smartsupply.data.snapshots import write_json

from .protocol import BOUNDARY, SNAPSHOT, partition


def audit(rows: Iterable[Row], excluded: dict[int, str]) -> dict:
    counts = Counter()
    amounts: dict[str, Decimal] = defaultdict(Decimal)
    last = {}
    totals = Counter()
    largest = []
    boundary = []
    big_orders = {}
    matched = []
    price_by_key = {}
    # Ephemeral linkage only. Never persist customer identifiers.
    review_threshold = 3000
    for i, raw in enumerate(rows, 1):
        instant = datetime.fromisoformat(raw["invoicedate"])
        day = instant.date()
        scope = partition(day)
        if scope not in ("train", "boundary"):
            continue
        row = {key: value.strip() for key, value in raw.items()}
        sku = row["stockcode"]
        units = int(row["quantity"])
        reason = excluded.get(i)
        if day.weekday() == 4:
            last[day] = max(last.get(day, instant), instant)
        if scope == "boundary":
            if sku == "23843" and abs(units) == 80995:
                boundary.append([instant.strftime("%H:%M"), units, row["unitprice"]])
            continue
        counts["lines"] += 1
        if abs(units) >= review_threshold and row.get("customerid"):
            key = (sku, abs(units), row["unitprice"], row["customerid"])
            if reason is None:
                big_orders[key] = instant
            elif (
                reason == "cancellation_or_negative"
                and row["invoiceno"].startswith("C")
                and key in big_orders
                and big_orders[key] <= instant
            ):
                matched.append(
                    [
                        sku,
                        -units,
                        big_orders.pop(key).isoformat(timespec="minutes"),
                        instant.isoformat(timespec="minutes"),
                    ]
                )
        if reason == "duplicate":
            counts["duplicates"] += 1
            try:
                parse_line(row)
            except ValueError:
                continue
            counts["eligible_repeats"] += 1
            counts["repeat_units"] += units
        elif reason == "cancellation_or_negative" and SKU.fullmatch(sku):
            group = (
                "cancel"
                if row["invoiceno"].upper().startswith("C")
                else "other_negative"
            )
            counts[group + "_lines"] += 1
            counts[group + "_units"] += units
        elif reason is None:
            counts["accepted"] += 1
            counts["units"] += units
            totals[day.isoformat()] += units
            price = Decimal(row["unitprice"])
            amounts[sku] += units * price
            product_day = (sku, day)
            if price_by_key.setdefault(product_day, price) != price:
                price_by_key[product_day] = None
            if len(largest) < 10 or units > largest[0][0]:
                largest.append((units, sku, day.isoformat(), row["unitprice"]))
                largest.sort()
                largest = largest[-10:]
    friday = [t.hour * 60 + t.minute for d, t in last.items() if d < BOUNDARY]
    counts["multiple_price_days"] = sum(v is None for v in price_by_key.values())
    counts["product_days"] = len(price_by_key)
    counts["zero_price_days"] = sum(v == 0 for v in price_by_key.values())
    return {
        "large_reversals": matched,
        "snapshot": SNAPSHOT,
        "counts": dict(counts),
        "daily": dict(totals),
        "gbp": {k: str(v) for k, v in amounts.items()},
        "largest_lines": [[d, s, u] for u, s, d, _ in reversed(largest)],
        "boundary_audit": {
            "pair": boundary,
            "last_time": last[BOUNDARY].strftime("%H:%M") if BOUNDARY in last else None,
            "train_fridays": len(friday),
            "median_last_minute": median(friday) if friday else None,
            "earliest_last_minute": min(friday, default=None),
        },
    }


def replay(folder: Path, archive: Path, target: Path) -> None:
    with (folder / "quarantine.csv").open(encoding="utf-8") as stream:
        excluded = {int(row["record"]): row["reason"] for row in csv.DictReader(stream)}
    result = audit(read_rows(archive), excluded)
    target.parent.mkdir(parents=True, exist_ok=True)
    write_json(target, result)
