"""HTTP contract tests use a small injected reader and never claim SQL coverage."""

import asyncio
import json
import logging
from contextlib import nullcontext
from datetime import date
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest
from fastapi import FastAPI

from smartsupply.api.app import application
from smartsupply.database.evidence import audit, checked, demo
from smartsupply.database.port import Store, StoreUnavailable
from smartsupply.forecasting.series import ORIGINS
from smartsupply.inventory.policy import BASE
from smartsupply.inventory.signals import signal
from smartsupply.inventory.study import advice

V1 = "/api/v1"
REC = V1 + "/inventory/recommendations"
EXAMPLE = {
    "product_id": "10001",
    "observation_date": "2011-09-15",
    "inventory_on_hand": 3,
}


def request(
    app: FastAPI, path: str, *, method: str = "GET", **kwargs: object
) -> httpx.Response:
    async def send() -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8000"
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


@pytest.fixture
def store() -> Mock:
    db = Mock(spec=Store)
    db.snapshot = "demo"
    db.ready.return_value = True
    db.signal.return_value = signal((1,) * 140, ORIGINS[0], set())
    db.models.return_value = ["MA28"]
    db.analytics.return_value = {"units": 441, "products": 2, "observations": 294}
    data = {name: list(rows) for name, rows in demo().groups}

    def page(
        name: str,
        limit: int,
        offset: int,
        *,
        start: date | None = None,
        end: date | None = None,
        **filters: str | None,
    ) -> list[dict]:
        return [
            dict(r, snapshot="demo")
            for r in data[name]
            if all(v is None or r[k] == v for k, v in filters.items())
        ][offset : offset + limit]

    db.page.side_effect = page
    return db


@pytest.fixture
def app(store: Mock) -> FastAPI:
    return application(lambda: nullcontext(store))


def test_demo_fingerprint_and_source_integrity(tmp_path: Path) -> None:
    first = audit(demo())
    assert first == audit(demo())
    assert first["validated"]["daily_sales"] == 294
    path = tmp_path / "broken"
    path.write_text("changed")
    with pytest.raises(ValueError):
        checked(path, "0" * 64)


def test_liveness_readiness_and_redaction(
    store: Mock, app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="uvicorn.error")
    assert request(app, "/health").json() == {"status": "alive"}
    assert request(app, "/ready").json() == {"status": "ready"}
    store.ready.return_value = False
    assert request(app, "/ready").status_code == 503
    store.ready.side_effect = StoreUnavailable("private_marker")
    assert request(app, "/ready").status_code == 503
    store.ready.side_effect = RuntimeError("private_marker")
    r = request(app, "/ready?ignore=private_marker")
    assert r.status_code == 500
    assert "private_marker" not in r.text + caplog.text
    assert r.json()["request_id"] == r.headers["x-request-id"]
    assert json.loads(caplog.records[-1].message)["route"] == "/ready"


def test_docs_and_all_reads(app: FastAPI) -> None:
    spec = request(app, "/openapi.json").json()
    assert len(spec["paths"]) == 14 and "SwaggerUIBundle" in request(app, "/docs").text
    for path in spec["paths"]:
        if "get" in spec["paths"][path]:
            url = path.format(product_id="10001", simulation_id="base-Buffered")
            response = request(app, url)
            assert response.status_code == 200, (path, response.text)
    forecast = request(app, V1 + "/products/10001/forecasts").json()["items"][0]
    assert forecast["target_end"] == "2011-09-22" and forecast["predicted"] == 7
    assert request(app, V1 + "/products/unknown").status_code == 404
    assert request(app, V1 + "/inventory/simulations/unknown").status_code == 404


def test_limits_filters_and_dates(app: FastAPI, store: Mock) -> None:
    assert request(app, V1 + "/products?limit=1").json()["has_more"]
    assert (
        request(app, V1 + "/products?limit=1&offset=1").json()["items"][0]["product_id"]
        == "10002"
    )
    for query in ("limit=0", "limit=101", "offset=-1", "abc=no"):
        assert request(app, V1 + "/products?" + query).status_code == 422
    assert (
        request(
            app, V1 + "/analytics/sales?start=2011-01-02&end=2011-01-01"
        ).status_code
        == 422
    )
    path = V1 + "/products/10001/sales?start=2011-09-01&end=2011-09-08"
    assert request(app, path).status_code == 200
    assert store.page.call_args.kwargs["end"] == date(2011, 9, 8)
    assert (
        request(app, V1 + "/inventory/simulations?policy=Fixed").json()["items"] == []
    )


def test_recommendation_matches_cli(store: Mock, app: FastAPI) -> None:
    result = request(app, REC, method="POST", json=EXAMPLE).json()
    store.signal.assert_called_once_with("10001", ORIGINS[0])
    expected = advice(
        "10001", ORIGINS[0], store.signal.return_value, BASE, "Buffered", 3, 0
    )
    for k in (
        "recommended_order_quantity",
        "forecast_units",
        "safety_stock",
        "arrival_date",
    ):
        assert result[k] == expected[k]
    assert result["simulated"] and not result["purchase_order"]
    result = request(app, REC, method="POST", json={**EXAMPLE, "pack": 4}).json()
    assert result["recommended_order_quantity"] == 12
    store.signal.return_value = None
    assert request(app, REC, method="POST", json=EXAMPLE).status_code == 404


@pytest.mark.parametrize(
    "bad",
    [
        {"inventory_on_hand": -1},
        {"inventory_on_order": 1},
        {"policy": "typo"},
        {"forecast_horizon": 14},
        {"review_period": 2},
        {"service_level": 1},
        {"lead_time": 0},
        {"pack": True},
        {"ordering_cost": -1},
        {"inventory_on_hand": 10**10},
        {"observation_date": "2011-11-10"},
        {"observation_date": "invalid"},
        {"unknown": "private_marker"},
        {"product_id": "invalid sku"},
    ],
)
def test_bad_request(app: FastAPI, bad: dict, store: Mock) -> None:
    r = request(app, REC, method="POST", json={**EXAMPLE, **bad})
    assert r.status_code == 422 and "private_marker" not in r.text
    store.signal.assert_not_called()


def test_limits_and_cors(app: FastAPI, store: Mock) -> None:
    assert request(app, REC, method="POST", content=b"a" * 8193).status_code == 413
    assert request(app, "/health?q=" + "x" * 2049).status_code == 414
    assert (
        request(app, "/health", headers={"host": "remote.example"}).status_code == 400
    )
    origin = "http://localhost:5173"
    assert request(app, "/health", headers={"origin": origin}).status_code == 403
    local = application(lambda: nullcontext(store), origin)
    r = request(local, "/health", headers={"origin": origin})
    assert r.headers["access-control-allow-origin"] == origin
    with pytest.raises(ValueError):
        application(lambda: nullcontext(store), "*")


@pytest.mark.parametrize(
    "policy", ["Fixed", "LastWeek", "MA28", "Buffered", "CostRatio"]
)
def test_policy_with_pipeline_stock(app: FastAPI, store: Mock, policy: str) -> None:
    from dataclasses import replace

    body = {
        **EXAMPLE,
        "lead_time": 3,
        "inventory_on_order": 5,
        "pack": 2,
        "policy": policy,
    }
    r = request(app, REC, method="POST", json=body)
    assert r.status_code == 200
    expected = advice(
        "10001",
        ORIGINS[0],
        store.signal.return_value,
        replace(BASE, lead_time=3, pack=2),
        policy,
        3,
        5,
    )
    for k in (
        "inventory_position",
        "recommended_order_quantity",
        "order_up_to",
        "arrival_date",
        "safety_stock",
        "fallback",
    ):
        assert r.json()[k] == expected[k]


def test_dashboard_series(app: FastAPI, store: Mock) -> None:
    store.daily.return_value = {
        date(2011, 9, 23): 4,
        date(2011, 9, 16): 2,
        date(2011, 9, 22): 9,
    }
    url = V1 + "/analytics/sales?start=2011-09-16&end=2011-09-24&product_id=10001"
    assert "series" not in request(app, url).json()
    assert request(app, url + "&bucket=weekly").json()["series"] == [
        dict(start="2011-09-16", end="2011-09-22", units=11, observed_days=2),
        dict(start="2011-09-23", end="2011-09-24", units=4, observed_days=1),
    ]
    store.daily.assert_called_once_with(date(2011, 9, 16), date(2011, 9, 24), "10001")
    assert len(request(app, url + "&bucket=daily").json()["series"]) == 3
    assert request(app, url + "&bucket=bad").status_code == 422


def test_historical_outcome_is_opt_in(app: FastAPI, store: Mock) -> None:
    url = V1 + "/products/10001/forecasts"
    assert "actual_units" not in request(app, url).json()["items"][0]
    store.daily.assert_not_called()
    store.daily.return_value = {date(2011, 9, 16): 2, date(2011, 9, 22): 9}
    row = request(app, url + "?include_actual=true").json()["items"][0]
    assert row["actual_units"] == 11 and row["predicted"] == 7
    store.daily.assert_called_once_with(date(2011, 9, 16), date(2011, 9, 22), "10001")
    store.daily.return_value = {}
    assert (
        request(app, url + "?include_actual=true").json()["items"][0]["actual_units"]
        == 0
    )


@pytest.mark.parametrize("path", ["/api/v1/models", "/api/v1/products?limit=101"])
def test_response_boundary(app: FastAPI, path: str) -> None:
    response = request(app, path)
    assert response.status_code == (422 if "?" in path else 200)
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in response.headers["content-security-policy"]


def test_rejects_ambiguous_origins_before_read(app: FastAPI, store: Mock) -> None:
    for name in ("origin", "host"):
        response = request(
            app, "/api/v1/models", headers=[(name, "localhost"), (name, "localhost")]
        )
        assert response.status_code == 400
    assert request(app, "/api/v1/models", headers={"origin": ""}).status_code == 403
    store.models.assert_not_called()


def test_concurrent_request_isolation(app: FastAPI) -> None:
    async def batch() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://localhost"
        ) as client:
            results = await asyncio.gather(
                *(
                    client.get("/api/v1/products", params={"offset": i % 2, "limit": 1})
                    for i in range(12)
                )
            )
        assert len({r.headers["x-request-id"] for r in results}) == 12
        for i, response in enumerate(results):
            assert response.status_code == 200 and response.json()["offset"] == i % 2

    asyncio.run(batch())


def test_reverse_proxy_preserves_same_origin(app: FastAPI) -> None:
    headers = {"host": "127.0.0.1:18080", "origin": "http://127.0.0.1:18080"}
    response = request(app, REC, method="POST", headers=headers, json=EXAMPLE)
    assert response.status_code == 200 and not response.json()["purchase_order"]
    headers["origin"] = "http://localhost:5173"
    assert (
        request(app, REC, method="POST", headers=headers, json=EXAMPLE).status_code
        == 403
    )
