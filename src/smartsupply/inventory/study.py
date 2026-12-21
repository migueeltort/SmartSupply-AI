"""Compare policies over identical historical product-weeks and keep rows local."""

import csv
import json
from collections import defaultdict
from dataclasses import asdict
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TextIO

from smartsupply.data.snapshots import digest, write_json
from smartsupply.eda.protocol import START
from smartsupply.forecasting.backtesting import weekly_labels
from smartsupply.forecasting.series import (
    DAY,
    ORIGINS,
    Panel,
    calendar_values,
    known,
    load,
    segments,
    silent_days,
)

from .policy import (
    BASE,
    POLICIES,
    SCENARIOS,
    Scenario,
    Signal,
    position,
    quantile,
    recommend,
    reorder_point,
)
from .protocol import protocol
from .signals import WEEK, signal
from .simulation import Ledger, Totals, frontier

SPEC = Path("docs/inventory/protocol.json")
LOCK = "9cec88f00ca3f6a11fdf6bf727a5f4881d460bed38429ddb6baae80b42196f97"


def verify() -> None:
    if digest(SPEC) != LOCK or json.loads(SPEC.read_text()) != json.loads(
        json.dumps(protocol())
    ):
        raise ValueError("Inventory design mismatch")


def advice(
    sku: str,
    origin: date,
    x: Signal,
    s: Scenario,
    policy: str,
    on_hand: int,
    on_order: int,
) -> dict:
    ip = position(on_hand, on_order)
    if origin not in ORIGINS or not sku.strip() or (s.lead_time == 1 and on_order):
        raise ValueError("Expected known SKU and post-receipt state at a review")
    action = recommend(policy, x, ip, s)
    q = quantile(policy, s)
    return {
        "product_id": sku,
        "observation_date": str(origin),
        "policy": policy,
        "inventory_on_hand": on_hand,
        "inventory_on_order": on_order,
        "backorders": 0,
        "inventory_position": ip,
        "forecast_units": x.forecast,
        "forecast_horizon": 7,
        "review_period": 1,
        **asdict(s),
        "lead_forecast": s.lead_time * x.forecast,
        "protection_forecast": (s.lead_time + 1) * x.forecast,
        "safety_stock": action.safety,
        "fallback": action.fallback,
        "error_blocks": len(x.errors[s.lead_time + 1]),
        "buffer_quantile": q if policy in ("Buffered", "CostRatio") else None,
        "reorder_point": reorder_point(x, s, q),
        "order_up_to": action.target,
        "recommended_order_quantity": action.quantity,
        "arrival_date": str(origin + DAY + s.lead_time * WEEK)
        if action.quantity
        else None,
    }


def compare(
    panel: Panel, stream: TextIO, scenarios: dict[str, Scenario] = SCENARIOS
) -> dict:
    if scenarios.get("base") != BASE:
        raise ValueError("Shared reference scenario required")
    cohorts = segments(panel)
    totals = {(name, p): Totals() for name in scenarios for p in POLICIES}
    states: dict[tuple[str, str, str], Ledger] = {}
    groups: dict[str, dict[str, Totals]] = defaultdict(
        lambda: {p: Totals() for p in POLICIES}
    )
    weeks = []
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        (
            "origin",
            "product_id",
            "policy",
            "forecast",
            "opening",
            "receipt",
            "outstanding",
            "target",
            "buffer",
            "fallback",
            "order",
            "requested",
            "served",
            "lost",
            "close",
            "pending",
        )
    )
    for origin in ORIGINS:
        past = known(panel, origin)
        gaps = set(silent_days(panel, START, origin))
        issued = {
            sku: signal(tuple(calendar_values(past[sku], origin)), origin, gaps)
            for sku in sorted(past)
        }
        actual, missing = weekly_labels(panel, origin)
        if not issued or missing:
            raise ValueError(f"Incomplete catalog week or history at {origin}")
        new = actual.keys() - issued.keys()
        weekly = {p: Totals() for p in POLICIES}
        for sku, x in issued.items():
            tags = cohorts.get(sku)
            if tags is None:
                tags = dict.fromkeys(
                    ("abc", "history", "variation", "frequency", "pattern"), "entrant"
                )
            for name, s in scenarios.items():
                for p in POLICIES:
                    key = name, p, sku
                    first = key not in states
                    if first:
                        states[key] = Ledger.start(x, s)
                    step = states[key].advance(x, actual[sku], p, s)
                    last = origin == ORIGINS[-1]
                    totals[name, p].add(step, first, last)
                    if name != "base":
                        continue
                    weekly[p].add(step, first, last)
                    for axis, level in tags.items():
                        groups[f"{axis}/{level}"][p].add(step, first, last)
                    a = step.decision
                    writer.writerow(
                        (
                            origin,
                            sku,
                            p,
                            x.forecast,
                            step.opening,
                            step.receipt,
                            step.outstanding,
                            a.target,
                            a.safety,
                            a.fallback,
                            a.quantity,
                            step.requested,
                            step.served,
                            step.lost,
                            step.closing,
                            step.pending,
                        )
                    )
        weeks.append(
            {
                "origin": str(origin),
                "first_appearances": len(new),
                "lead_reorder_points": sum(
                    reorder_point(x, BASE, BASE.service_level) for x in issued.values()
                ),
                "protection_buffers": weekly["Buffered"].buffer_sum,
                "debut_units": sum(actual[k] for k in new),
                "base": {
                    p: {
                        "closing": w.closing_sum,
                        "orders": w.ordered,
                        "received": w.received,
                        "lost": w.lost,
                    }
                    for p, w in weekly.items()
                },
            }
        )
    results = {}
    for name, s in scenarios.items():
        scores = {p: totals[name, p].metrics(s) for p in POLICIES}
        results[name] = {"scores": scores, "frontier": frontier(scores)}
    return {
        "protocol": LOCK,
        "weeks": weeks,
        "scenarios": results,
        "segments": {
            k: {p: g.metrics(BASE) for p, g in policies.items()}
            for k, policies in groups.items()
        },
    }


def run(root: Path) -> dict:
    verify()
    panel = load(root)
    folder = root / "inventory"
    folder.mkdir(exist_ok=True)
    # Verify a rerun in isolation before touching any existing evidence.
    with TemporaryDirectory(dir=folder) as temp:
        stage = Path(temp)
        file = stage / "ledger.csv"
        with file.open("w", encoding="utf-8", newline="") as stream:
            result = compare(panel, stream)
        result["ledger_sha256"] = digest(file)
        write_json(stage / "results.json", result)
        write_json(
            stage / "checksums.json", {"results": digest(stage / "results.json")}
        )
        for path in stage.iterdir():
            dest = folder / path.name
            if dest.exists() and digest(dest) != digest(path):
                raise ValueError(f"Existing {dest} differs. Preserve and inspect it.")
        for path in list(stage.iterdir()):
            if not (folder / path.name).exists():
                path.rename(folder / path.name)
    return result


def read(root: Path) -> dict:
    verify()
    folder = root / "inventory"
    expected = json.loads((folder / "checksums.json").read_text())
    if expected["results"] != digest(folder / "results.json"):
        raise ValueError("Aggregate checksum mismatch")
    result = json.loads((folder / "results.json").read_text())
    if (
        result["protocol"] != LOCK
        or digest(folder / "ledger.csv") != result["ledger_sha256"]
    ):
        raise ValueError("Run integrity check failed")
    return result
