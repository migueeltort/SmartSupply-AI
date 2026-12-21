"""Read-only resource routes and a stateless, bounded weekly calculation."""

from collections.abc import Iterator
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from smartsupply.database.port import Store, StoreUnavailable
from smartsupply.eda.protocol import BOUNDARY, START
from smartsupply.forecasting.series import DAY
from smartsupply.inventory.policy import Scenario
from smartsupply.inventory.signals import WEEK
from smartsupply.inventory.study import LOCK, advice

from . import schemas as s


def database(request: Request) -> Iterator[Store]:
    with request.app.state.factory() as db:
        yield db


DB = Annotated[Store, Depends(database, scope="function")]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=1_000_000)]
Name = Annotated[str, Query(pattern=r"^[a-zA-Z0-9_-]{1,40}$")]
api = APIRouter(prefix="/api/v1")
health = APIRouter(tags=["Health"])


def interval(start: date, end: date) -> None:
    if not START <= start <= end <= BOUNDARY:
        raise HTTPException(422, "Expected ordered dates within the UCI calendar")


def one(db: Store, resource: str, **filters: str) -> dict:
    records = db.page(resource, 1, 0, **filters)
    if not records:
        raise HTTPException(404, "Resource not found in this snapshot")
    return records[0]


def page(
    db: Store,
    resource: str,
    limit: int,
    offset: int,
    *,
    start: date | None = None,
    end: date | None = None,
    **filters: str | None,
) -> dict:
    items = db.page(resource, limit + 1, offset, start=start, end=end, **filters)
    return dict(
        snapshot=db.snapshot,
        limit=limit,
        offset=offset,
        has_more=len(items) > limit,
        items=items[:limit],
    )


@health.get("/health", response_model=s.Status)
def alive() -> dict:
    return {"status": "alive"}


@health.get("/ready", response_model=s.Status)
def ready(db: DB) -> dict:
    if not db.ready():
        raise StoreUnavailable
    return {"status": "ready"}


@api.get("/products", response_model=s.Page[s.Product], tags=["Catalog"])
def products(
    db: DB, abc: s.ABC | None = None, limit: Limit = 50, offset: Offset = 0
) -> dict:
    return page(db, "products", limit, offset, abc=abc)


@api.get("/products/{product_id}", response_model=s.Product, tags=["Catalog"])
def product(product_id: s.Sku, db: DB) -> dict:
    return one(db, "products", product_id=product_id)


@api.get("/products/{product_id}/sales", response_model=s.Page[s.Sale], tags=["Sales"])
def sales(
    product_id: s.Sku,
    db: DB,
    start: date = START,
    end: date = BOUNDARY - DAY,
    limit: Limit = 50,
    offset: Offset = 0,
) -> dict:
    """Observed rows only. Explicitly request 9 December to include the partial day."""
    interval(start, end)
    product(product_id, db)
    result = page(
        db, "daily_sales", limit, offset, start=start, end=end, product_id=product_id
    )
    for row in result["items"]:
        row["partial_day"] = row["day"] == BOUNDARY
    return result


@api.get(
    "/analytics/sales",
    response_model=s.Analytics,
    response_model_exclude_unset=True,
    tags=["Sales"],
)
def analytics(
    db: DB,
    start: date = START,
    end: date = BOUNDARY - DAY,
    product_id: s.Sku | None = None,
    bucket: Literal["daily", "weekly"] | None = None,
) -> dict:
    """Optional calendar buckets start on the requested date. Omit empty buckets."""
    interval(start, end)
    if product_id is not None:
        product(product_id, db)
    result = db.analytics(start, end, product_id)
    if bucket:
        width = 7 if bucket == "weekly" else 1
        buckets: dict[date, dict] = {}
        for day, units in db.daily(start, end, product_id).items():
            first = day - ((day - start).days % width) * DAY
            point = buckets.setdefault(
                first,
                dict(
                    start=first,
                    end=min(end, first + (width - 1) * DAY),
                    units=0,
                    observed_days=0,
                ),
            )
            point["units"] += units
            point["observed_days"] += 1
        result = {**result, "series": [buckets[k] for k in sorted(buckets)]}
    return dict(
        snapshot=db.snapshot,
        start=start,
        end=end,
        includes_partial_day=end == BOUNDARY,
        **result,
    )


@api.get(
    "/products/{product_id}/forecasts",
    response_model=s.Page[s.Forecast],
    response_model_exclude_unset=True,
    tags=["Forecasts"],
)
def forecasts(
    product_id: s.Sku,
    db: DB,
    model: Name | None = None,
    study: Name | None = None,
    include_actual: bool = False,
    start: date = START,
    end: date = BOUNDARY - DAY,
    limit: Limit = 50,
    offset: Offset = 0,
) -> dict:
    """Filter stored forecasts by inclusive issue dates. No fitting."""
    interval(start, end)
    product(product_id, db)
    result = page(
        db,
        "forecasts",
        limit,
        offset,
        start=start,
        end=end,
        product_id=product_id,
        study=study,
        model=model,
    )
    items = result["items"]
    for row in items:
        row.update(
            target_start=row["origin"] + DAY,
            target_end=row["origin"] + WEEK,
            horizon_days=7,
        )
    if include_actual and items:
        # Attach outcomes only to stored historical forecasts. Never feed advice.
        days = db.daily(
            min(r["target_start"] for r in items),
            max(r["target_end"] for r in items),
            product_id,
        )
        for row in items:
            row["actual_units"] = sum(
                days.get(row["target_start"] + i * DAY, 0)
                for i in range(row["horizon_days"])
            )
    return result


@api.get("/models", response_model=s.Models, tags=["Forecasts"])
def models(db: DB) -> dict:
    return dict(snapshot=db.snapshot, models=db.models())


@api.get("/models/runs", response_model=s.Page[s.Run], tags=["Forecasts"])
def runs(db: DB, limit: Limit = 10, offset: Offset = 0) -> dict:
    return page(db, "forecast_runs", limit, offset)


@api.get("/models/evaluations", response_model=s.Page[s.Evaluation], tags=["Forecasts"])
def evaluations(
    db: DB,
    model: Name | None = None,
    study: Name | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> dict:
    return page(db, "model_evaluations", limit, offset, model=model, study=study)


@api.get("/inventory/scenarios", response_model=s.Page[s.Scenario], tags=["Inventory"])
def scenarios(db: DB, limit: Limit = 50, offset: Offset = 0) -> dict:
    return page(db, "inventory_scenarios", limit, offset)


@api.get(
    "/inventory/simulations", response_model=s.Page[s.Simulation], tags=["Inventory"]
)
def simulations(
    db: DB,
    policy: s.Policy | None = None,
    scenario: Name | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> dict:
    return page(db, "simulations", limit, offset, policy=policy, scenario=scenario)


@api.get(
    "/inventory/simulations/{simulation_id}",
    response_model=s.Simulation,
    tags=["Inventory"],
)
def simulation(db: DB, simulation_id: s.Sku) -> dict:
    return one(db, "simulations", simulation_id=simulation_id)


@api.post(
    "/inventory/recommendations", response_model=s.Recommendation, tags=["Inventory"]
)
def recommendation(data: s.RequestData, db: DB) -> dict:
    """Illustrative inputs. Compute advice without placing an order."""
    x = db.signal(data.product_id, data.observation_date)
    if x is None:
        raise HTTPException(404, "No known product at the requested close")
    scenario = Scenario(
        **data.model_dump(
            include={
                "lead_time",
                "service_level",
                "pack",
                "holding_cost",
                "ordering_cost",
                "shortage_cost",
                "unit_purchase_cost",
            }
        )
    )
    details = advice(
        data.product_id,
        data.observation_date,
        x,
        scenario,
        data.policy,
        data.inventory_on_hand,
        data.inventory_on_order,
    )
    return dict(
        **details,
        snapshot=db.snapshot,
        protocol=LOCK,
        model="MA28",
        simulated=True,
        purchase_order=False,
        weekly_order_basis={"LastWeek": x.previous, "Fixed": x.fixed}.get(
            data.policy, x.forecast
        ),
        assumptions=[
            "Gross bookings proxy, after receipts. Unmet units are lost.",
            "Flat MA28 extension. Fixed and LastWeek use their own order rates.",
            "Reorder point is diagnostic only. No purchase.",
        ],
    )
