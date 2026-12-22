"""Run only on the fresh, private server made by scripts/postgres-local test."""

import asyncio
import os
from collections.abc import Iterator
from dataclasses import replace
from datetime import date

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from smartsupply.api.app import create_app
from smartsupply.database.evidence import demo
from smartsupply.database.ingest import persist
from smartsupply.database.port import StoreUnavailable
from smartsupply.database.repository import Repository, reader
from smartsupply.database.schema_v1 import TABLES, Product, Sale, Snapshot
from smartsupply.database.settings import Settings, connect
from smartsupply.forecasting.series import ORIGINS
from smartsupply.inventory.policy import BASE
from smartsupply.inventory.study import advice


@pytest.fixture(scope="module")
def server() -> Iterator[Engine]:
    settings = Settings(_env_file=None)
    if os.getenv("SS_DISPOSABLE") != "phase8" or settings.db_name != "smartsupply_test":
        pytest.fail("Use scripts/postgres-local test with an isolated server")
    engine = connect(settings)
    if inspect(engine).get_table_names():
        pytest.fail("Refusing to modify existing tables")
    try:
        # Keep migration checks independent of the order of the tests below.
        config = Config("alembic.ini")
        with engine.connect() as conn:
            config.attributes["connection"] = conn
            command.upgrade(config, "head")
            assert set(TABLES) <= set(inspect(conn).get_table_names())
            conn.commit()
            command.downgrade(config, "base")
            assert not set(TABLES).intersection(inspect(conn).get_table_names())
            conn.commit()
            command.upgrade(config, "head")
        with Session(engine) as session, session.begin():
            result = persist(session, demo())
            assert result["inserted"]["daily_sales"] == 294
        yield engine
    finally:
        engine.dispose()


def test_migration_and_reimport(server: Engine) -> None:
    with Session(server) as session, session.begin():
        assert session.scalar(text("SELECT version_num FROM alembic_version")) == "0001"
        result = persist(session, demo())
        assert not result["inserted"] and result["unchanged"]["products"] == 2
        with pytest.raises(ValueError):
            persist(session, replace(demo(), manifest={"changed": True}))


def test_referential_integrity_checks_and_rollback(server: Engine) -> None:
    for sku, n in [("missing", 1), ("10001", -1), ("10001", 1)]:
        with pytest.raises(IntegrityError), Session(server) as session, session.begin():
            session.add(
                Sale(
                    snapshot="demo",
                    product_id=sku,
                    day=ORIGINS[0] if n == 1 and sku == "10001" else date(2010, 12, 1),
                    units=n,
                    price=None,
                )
            )
    broken = replace(
        demo(),
        key="broken",
        manifest={"fixture": "broken"},
        groups=iter(
            [("products", [{"product_id": "", "first_seen": ORIGINS[0], "abc": "A"}])]
        ),
    )
    with pytest.raises(IntegrityError), Session(server) as session, session.begin():
        persist(session, broken)
    with Session(server) as session:
        assert session.get(Snapshot, "broken") is None


def test_access_and_immutability(server: Engine) -> None:
    with pytest.raises(DBAPIError), Session(server) as session, session.begin():
        session.execute(update(Product).values(abc="B"))
    with (
        pytest.raises((DBAPIError, StoreUnavailable)) as error,
        reader(server, "demo") as repo,
    ):
        repo.db.execute(text("CREATE TABLE forbidden (x int)"))
    exc = error.value
    if isinstance(exc, StoreUnavailable):
        exc = exc.__cause__
    assert isinstance(exc, DBAPIError) and exc.orig.sqlstate == "25006"
    with reader(server, "unknown") as repo:
        assert not repo.ready() and not repo.models()
    with reader(server, "demo") as repo:
        assert repo.ready() and repo.models() == ["MA28"]
        assert repo.page("products", 1, 1)[0]["product_id"] == "10002"


def test_recommendation_prefix(server: Engine) -> None:
    with Session(server) as session:
        repo = Repository(session, "demo")
        before = repo.signal("10001", ORIGINS[0])
        assert before is not None
        session.add(
            Sale(snapshot="demo", product_id="10001", day=ORIGINS[2], units=10000)
        )
        session.flush()
        assert repo.signal("10001", ORIGINS[0]) == before
        assert repo.signal("10001", ORIGINS[2]).forecast != before.forecast
        assert repo.signal("unknown", ORIGINS[0]) is None


def test_api_on_postgres(server: Engine) -> None:
    app = create_app()

    async def probe() -> None:
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1"
            ) as c,
        ):
            assert (await c.get("/ready")).status_code == 200
            for path in app.openapi()["paths"]:
                if "get" in app.openapi()["paths"][path]:
                    url = path.format(product_id="10001", simulation_id="base-Buffered")
                    assert (await c.get(url)).status_code == 200, path
            prefix = "/api/v1/products/10001"
            r = await c.get(prefix + "/sales?start=2011-09-10&end=2011-09-11")
            assert len(r.json()["items"]) == 2
            r = await c.get(prefix + "/forecasts?model=MA28")
            assert r.json()["items"][0]["predicted"] == 7
            assert (await c.get("/api/v1/products/absent")).status_code == 404
            r = await c.post(
                "/api/v1/inventory/recommendations",
                json={
                    "product_id": "10001",
                    "observation_date": "2011-09-15",
                    "inventory_on_hand": 3,
                },
            )
            with reader(server, "demo") as repo:
                x = repo.signal("10001", ORIGINS[0])
                expected = advice("10001", ORIGINS[0], x, BASE, "Buffered", 3, 0)
            assert (
                r.json()["recommended_order_quantity"]
                == expected["recommended_order_quantity"]
            )

    asyncio.run(probe())


def test_query_plan(server: Engine) -> None:
    with reader(server, "demo") as repo:
        plan = repo.db.scalar(
            text("""
            EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
            SELECT day, units FROM daily_sales
            WHERE snapshot=:snapshot AND product_id=:sku AND day<=:origin
            ORDER BY day LIMIT 50
        """),
            dict(snapshot="demo", sku="10001", origin=ORIGINS[0]),
        )
        assert plan[0]["Plan"]["Actual Rows"] == 50
        print(plan)
        assert (
            repo.db.scalar(select(Product.product_id).order_by(Product.product_id))
            == "10001"
        )


def test_downgrade_refuses_nonempty_database(server: Engine) -> None:
    config = Config("alembic.ini")
    with server.connect() as conn:
        config.attributes["connection"] = conn
        with pytest.raises(RuntimeError, match="populated"):
            command.downgrade(config, "base")
        assert conn.scalar(text("SELECT count(*) FROM products")) == 2


def test_observed_series_by_product_and_catalog(server: Engine) -> None:
    start, end = date(2011, 9, 16), date(2011, 9, 22)
    with reader(server, "demo") as repo:
        catalog = repo.daily(start, end, None)
        assert len(catalog) == 7 and sum(catalog.values()) == 21
        assert sum(repo.daily(start, end, "10001").values()) == 7
        assert repo.daily(start, end, "absent") == {}


@pytest.mark.parametrize("sku", [None, "10001", "absent"])
def test_period_aggregation_matches_distinct(server: Engine, sku: str | None) -> None:
    start, end = date(2011, 9, 16), date(2011, 9, 22)
    with reader(server, "demo") as repo:
        reference = (
            repo.db.execute(
                text(
                    "SELECT count(*) observations, "
                    "count(DISTINCT product_id) products, "
                    "sum(units) units FROM daily_sales WHERE snapshot='demo' "
                    "AND day BETWEEN :start AND :end "
                    "AND (CAST(:sku AS text) IS NULL OR product_id=:sku)"
                ),
                dict(start=start, end=end, sku=sku),
            )
            .mappings()
            .one()
        )
        assert repo.analytics(start, end, sku) == dict(reference)
