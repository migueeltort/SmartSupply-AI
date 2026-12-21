"""Read reviewed artifacts in batches without executing any historical experiment."""

import csv
import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from math import isfinite
from pathlib import Path

from smartsupply.data.pipeline import output_dir
from smartsupply.data.snapshots import digest
from smartsupply.eda.protocol import BOUNDARY, FINAL, SALES, SNAPSHOT, START
from smartsupply.forecasting.freeze_id import LOCK as FREEZE
from smartsupply.forecasting.metrics import score
from smartsupply.forecasting.series import DAY, ORIGINS
from smartsupply.inventory.policy import BASE, POLICIES, SCENARIOS
from smartsupply.inventory.signals import WEEK, signal
from smartsupply.inventory.simulation import Ledger, Totals
from smartsupply.inventory.study import LOCK, verify

REPORTS = {
    "baselines": (
        "baselines/metrics",
        "05bdc749b46c8fd6804a198d3cdff1d3c89ce08097e89ef60e99ded6d7c862f7",
    ),
    "ml": (
        "ml/metrics",
        "347f9d9054d4c4c291c48d5f0e405be560349c6a61eb9b63876711149fc596e8",
    ),
    "evaluation": (
        "evaluation/validation",
        "a236a46f9a7ea1558eb763a1fd54bde61c5576d41e958c2dff510cc412efc6d2",
    ),
    "final": (
        "evaluation/results",
        "4b808bd4618c21b6a788bad02da2e0abb0f1208281af5376af6c822ec5ecb494",
    ),
    "inventory": (
        "inventory/results",
        "117165e2f76a634524fa645c2e52a633914225572bfe21b26e6c3faa2597ae6a",
    ),
}

type Rows = Iterable[dict]
type Stream = Iterator[tuple[str, Rows]]


def fingerprint(info: dict) -> str:
    return hashlib.sha256(
        json.dumps(info, sort_keys=True, default=str, allow_nan=False).encode()
    ).hexdigest()


@dataclass(frozen=True)
class Release:
    key: str
    source: str
    sales_hash: str
    manifest: dict
    groups: Stream

    def snapshot(self) -> dict:
        return {
            "source": self.source,
            "sales_hash": self.sales_hash,
            "manifest": self.manifest,
            "fingerprint": fingerprint(self.manifest),
        }


def checked(path: Path, expected: str) -> Path:
    if digest(path) != expected:
        raise ValueError(f"Unrecognized artifact {path.name}")
    return path


def rows(path: Path) -> Iterator[dict]:
    with path.open(encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def forecasts(
    path: Path, study: str, scores: dict, first: dict[str, date]
) -> Iterator[dict]:
    counts: Counter[str] = Counter()
    for r in rows(path):
        origin = date.fromisoformat(r["forecast_origin"])
        sku = r["product_id"]
        valid = (
            origin in ORIGINS
            if study != "final"
            else FINAL - DAY <= origin <= BOUNDARY - WEEK - DAY
            and origin.weekday() == 3
        )
        if (
            not valid
            or first[sku] > origin
            or str(origin + DAY) != r["target_start"]
            or str(origin + WEEK) != r["target_end"]
        ):
            raise ValueError("Invalid origin or horizon")
        values = (
            {r["model"]: r["predicted_units"]}
            if "model" in r
            else {m: r[m] for m in scores}
        )
        for m, v in values.items():
            n = float(v)
            if not isfinite(n) or n < 0 or m not in scores:
                raise ValueError("Invalid model or prediction")
            counts[m] += 1
            yield dict(product_id=sku, origin=origin, study=study, model=m, predicted=n)
    if counts != {k: v["n"] for k, v in scores.items()}:
        raise ValueError("Panel mismatch")


def daily(path: Path) -> Iterator[dict]:
    previous = None
    for r in rows(path):
        sku = r["product_id"]
        day = date.fromisoformat(r["date"])
        units = int(r["units_sold"])
        price = Decimal(r["price"]) if r["price"] else None
        if (
            not START <= day <= BOUNDARY
            or units < 0
            or not sku
            or (previous and previous >= (day, sku))
            or (price is not None and (not price.is_finite() or price < 0))
        ):
            raise ValueError("Invalid observed sale or key order")
        previous = day, sku
        yield dict(product_id=sku, day=day, units=units, price=price)


def reviews(path: Path) -> Iterator[dict]:
    for r in rows(path):
        if r["fallback"] not in ("True", "False") or r["policy"] not in POLICIES:
            raise ValueError("Invalid inventory review")
        yield dict(
            simulation_id="base-" + r["policy"],
            product_id=r["product_id"],
            origin=date.fromisoformat(r["origin"]),
            on_hand=int(r["opening"]) + int(r["receipt"]),
            on_order=int(r["outstanding"]),
            safety_stock=int(r["buffer"]),
            quantity=int(r["order"]),
            fallback=r["fallback"] == "True",
        )


def historical(root: Path) -> Release:
    verify()
    sales = checked(output_dir(root, SNAPSHOT) / "sales.csv", SALES)
    docs = Path("docs")
    reports = {
        k: json.loads(checked(docs / (name + ".json"), h).read_text())
        for k, (name, h) in REPORTS.items()
    }
    frozen = json.loads(checked(docs / "evaluation/frozen.json", FREEZE).read_text())
    hashes = {
        "baselines": reports["baselines"]["protocol"]["predictions_sha256"],
        "ml": reports["ml"]["predictions_sha256"],
        "evaluation": frozen["validation_hashes"]["predictions.csv"],
        "final": reports["final"]["predictions_sha256"],
    }
    paths = {k: checked(root / k / "predictions.csv", h) for k, h in hashes.items()}
    inv = reports["inventory"]
    ledger = checked(root / "inventory/ledger.csv", inv["ledger_sha256"])
    first = {}
    for r in rows(sales):
        first.setdefault(r["product_id"], date.fromisoformat(r["date"]))
    classes = {r["product_id"]: r["abc"] for r in rows(paths["evaluation"])}

    def groups() -> Stream:
        yield (
            "products",
            (
                dict(product_id=k, first_seen=d, abc=classes.get(k))
                for k, d in first.items()
            ),
        )
        yield "daily_sales", daily(sales)
        for study, file in paths.items():
            report = reports[study]
            revision = {
                "ml": "6a28eea6d0dea46e26b45c790560cf6576bfe4c6",
                "evaluation": frozen["validation_revision"],
                "final": "fc07ff3caca2e5b0eb961e27599ed834995e0612",
            }.get(study)
            config = (
                report["protocol"]
                if study in ("baselines", "ml")
                else {
                    k: frozen[k]
                    for k in ("models", "routing", "training", "baselines", "seed")
                }
            )
            yield (
                "forecast_runs",
                [
                    dict(
                        study=study,
                        horizon=7,
                        config=config,
                        artifact_hash=hashes[study],
                        revision=revision,
                        executed_at=None,
                    )
                ],
            )
            yield (
                "model_evaluations",
                [dict(study=study, model=m, **v) for m, v in report["scores"].items()],
            )
            yield "forecasts", forecasts(file, study, report["scores"], first)
        yield (
            "inventory_scenarios",
            [
                dict(scenario=k, version=LOCK, parameters=asdict(s))
                for k, s in SCENARIOS.items()
            ],
        )
        yield (
            "simulations",
            [
                dict(
                    simulation_id=f"{k}-{p}",
                    scenario=k,
                    policy=p,
                    forecast_study="baselines",
                    forecast_model="MA28",
                    weeks=len(ORIGINS),
                    metrics=a,
                    efficient=p in v["frontier"],
                )
                for k, v in inv["scenarios"].items()
                for p, a in v["scores"].items()
            ],
        )
        yield "inventory_reviews", reviews(ledger)

    return Release(
        "uci-v2",
        "UCI Online Retail daily-v2",
        SALES,
        dict(
            raw=SNAPSHOT,
            sales=SALES,
            reports={k: h for k, (_, h) in REPORTS.items()},
            predictions=hashes,
            ledger=inv["ledger_sha256"],
            inventory_protocol=LOCK,
            frozen=FREEZE,
            format=1,
            simulation_origins=[str(d) for d in ORIGINS],
            simulation_revision="b5264c362a38424c9585e0b2a590dd9d67c9f6e1",
        ),
        groups(),
    )


def demo() -> Release:
    """Two synthetic constant-rate products for a local walkthrough only."""
    origin = ORIGINS[0]
    start = origin - 139 * DAY
    products = []
    sales = []
    points = []
    decisions = []
    total = Totals()
    for rate in (1, 2):
        sku = str(10000 + rate)
        products.append(dict(product_id=sku, first_seen=start, abc=None))
        sales.extend(
            dict(product_id=sku, day=start + i * DAY, units=rate, price=None)
            for i in range(147)
        )
        x = signal((rate,) * 140, origin, set())
        points.append(
            dict(
                study="example",
                product_id=sku,
                origin=origin,
                model="MA28",
                predicted=x.forecast,
            )
        )
        step = Ledger.start(x, BASE).advance(x, rate * 7, "Buffered", BASE)
        total.add(step, True, True)
        decisions.append(
            dict(
                simulation_id="base-Buffered",
                product_id=sku,
                origin=origin,
                on_hand=step.opening,
                on_order=0,
                safety_stock=step.decision.safety,
                quantity=step.decision.quantity,
                fallback=step.decision.fallback,
            )
        )
    data = {
        "products": products,
        "daily_sales": sales,
        "forecast_runs": [
            dict(
                study="example",
                horizon=7,
                config={"window": 28},
                revision=None,
                executed_at=None,
                artifact_hash=fingerprint({"points": points}),
            )
        ],
        "model_evaluations": [
            dict(
                study="example",
                model="MA28",
                **score([7, 14], [p["predicted"] for p in points]),
            )
        ],
        "forecasts": points,
        "inventory_scenarios": [
            dict(scenario="base", version=LOCK, parameters=asdict(BASE))
        ],
        "simulations": [
            dict(
                scenario="base",
                simulation_id="base-Buffered",
                policy="Buffered",
                forecast_study="example",
                forecast_model="MA28",
                weeks=1,
                metrics=total.metrics(BASE),
                efficient=True,
            )
        ],
        "inventory_reviews": decisions,
    }
    return Release(
        "demo",
        "Synthetic fixture",
        fingerprint({"sales": sales}),
        {"synthetic": True, "hash": fingerprint(data)},
        iter(data.items()),
    )


def audit(release: Release) -> dict:
    counts = Counter(snapshots=1)
    for name, group in release.groups:
        counts[name] += sum(1 for _ in group)
    return {
        "snapshot": release.key,
        "fingerprint": release.snapshot()["fingerprint"],
        "validated": dict(counts),
    }
