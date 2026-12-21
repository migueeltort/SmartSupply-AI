"""Private full-size release check for scripts/postgres-local check. Never run in CI."""

import asyncio
import os
from pathlib import Path
from statistics import median
from time import perf_counter

import httpx
from sqlalchemy import text

from smartsupply.api.app import create_app
from smartsupply.database.__main__ import store
from smartsupply.database.evidence import historical
from smartsupply.database.repository import reader
from smartsupply.database.settings import Settings, connect

EXPECTED = {
    "snapshots": 1,
    "products": 3919,
    "daily_sales": 275982,
    "forecast_runs": 4,
    "model_evaluations": 23,
    "forecasts": 622738,
    "inventory_scenarios": 10,
    "simulations": 50,
    "inventory_reviews": 151330,
}


def verify_import(cfg: Settings) -> None:
    engine = connect(cfg)
    try:
        with reader(engine, cfg.snapshot) as repo:
            if repo.db.scalar(text("SELECT count(*) FROM snapshots")):
                raise RuntimeError("Expected a fresh database")
        for field in ("inserted", "unchanged"):
            start = perf_counter()
            result = store(historical(Path("data")))
            print(result, f"{perf_counter() - start:.2f} seconds")
            assert result[field] == EXPECTED
            assert not result["rejected"] and not result["updated"]
        with reader(engine, cfg.snapshot) as repo:
            for stmt in (
                "SELECT day, units FROM daily_sales WHERE snapshot=:snapshot "
                "AND product_id=:sku ORDER BY day LIMIT 50",
                "SELECT origin, predicted FROM forecasts WHERE snapshot=:snapshot "
                "AND product_id=:sku ORDER BY origin, study, model LIMIT 50",
            ):
                rows = repo.db.scalars(
                    text("EXPLAIN (ANALYZE, BUFFERS) " + stmt),
                    {"snapshot": cfg.snapshot, "sku": "85123A"},
                )
                print(*rows, sep="\n")
    finally:
        engine.dispose()


async def verify_api() -> None:
    app = create_app()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1"
        ) as client,
    ):
        assert "SwaggerUIBundle" in (await client.get("/docs")).text
        spec = (await client.get("/openapi.json")).json()
        for path, methods in spec["paths"].items():
            if "get" in methods:
                url = path.format(product_id="85123A", simulation_id="base-Buffered")
                response = await client.get(url)
                assert response.status_code == 200, path
        api = "/api/v1"
        sales = (await client.get(api + "/analytics/sales?end=2011-12-09")).json()
        assert sales["units"] == 5629298 and sales["observations"] == 275982
        assert sales["products"] == 3919 and sales["includes_partial_day"]
        weekly = (await client.get(api + "/analytics/sales?bucket=weekly")).json()
        assert len(weekly["series"]) == 54
        assert sum(b["units"] for b in weekly["series"]) == weekly["units"] == 5535360
        all_scores = (await client.get(api + "/models/evaluations?limit=100")).json()
        assert not all_scores["has_more"]
        assert sum(r["n"] for r in all_scores["items"]) == EXPECTED["forecasts"]
        points = (
            await client.get(
                api + "/products/85123A/forecasts?study=final&include_actual=true"
            )
        ).json()["items"]
        assert len(points) == 20
        for model in ("MA28", "Seasonal", "Ridge", "XGBoost", "Hybrid"):
            actuals = [r["actual_units"] for r in points if r["model"] == model]
            assert actuals == [1295, 893, 830, 770]
        scores = await client.get(api + "/models/evaluations?study=final&model=MA28")
        assert scores.json()["items"][0]["mae"] == 27.27118314628105
        sim = await client.get(api + "/inventory/simulations/base-Buffered")
        assert sim.json()["metrics"]["total_cost"] == 1034350.2
        times = []
        for _ in range(21):
            start = perf_counter()
            response = await client.post(
                api + "/inventory/recommendations",
                json=dict(
                    product_id="85123A",
                    observation_date="2011-09-15",
                    inventory_on_hand=1090,
                ),
            )
            times.append((perf_counter() - start) * 1000)
            item = response.json()
            assert response.status_code == 200 and not item["purchase_order"]
            assert item["forecast_units"] == 526.25 and item["safety_stock"] == 2152
            assert item["recommended_order_quantity"] == 2115
            assert item["arrival_date"] == "2011-09-23"
        print(
            "ASGI + PostgreSQL, 20 sequential warm recommendations, ms",
            {"median": median(times[1:]), "p95": sorted(times[1:])[18]},
        )


if __name__ == "__main__":
    settings = Settings(_env_file=None)
    if (
        not __debug__
        or os.getenv("SS_DISPOSABLE") != "phase8"
        or settings.db_name != "smartsupply_check"
        or settings.snapshot != "uci-v2"
    ):
        raise SystemExit("Use scripts/postgres-local check")
    verify_import(settings)
    asyncio.run(verify_api())
