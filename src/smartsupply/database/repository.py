"""Snapshot-scoped read queries. Resource names and filters come from the routers."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date

from sqlalchemy import Engine, func, select, text
from sqlalchemy.exc import DBAPIError, OperationalError, TimeoutError
from sqlalchemy.orm import Session

from smartsupply.eda.protocol import START
from smartsupply.forecasting.series import DAY, calendar_values
from smartsupply.inventory.policy import Signal
from smartsupply.inventory.signals import signal

from .port import StoreUnavailable
from .schema_v1 import TABLES, Evaluation, Sale, Snapshot


@contextmanager
def reader(engine: Engine, snapshot: str) -> Iterator["Repository"]:
    try:
        with Session(engine) as session, session.begin():
            session.execute(text("SET TRANSACTION READ ONLY"))
            yield Repository(session, snapshot)
    except (OperationalError, TimeoutError) as exc:
        raise StoreUnavailable from exc
    except DBAPIError as exc:
        if exc.connection_invalidated:
            raise StoreUnavailable from exc
        raise


class Repository:
    def __init__(self, session: Session, snapshot: str) -> None:
        self.db = session
        self.snapshot = snapshot

    def ready(self) -> bool:
        try:
            return (
                self.db.scalar(text("SELECT version_num FROM alembic_version"))
                == "0001"
                and self.db.get(Snapshot, self.snapshot) is not None
            )
        except DBAPIError:
            return False

    def page(
        self,
        resource: str,
        limit: int,
        offset: int,
        *,
        start: date | None = None,
        end: date | None = None,
        **filters: str | None,
    ) -> list[dict]:
        cls = TABLES[resource]
        table = cls.__table__
        query = select(*table.c).where(cls.snapshot == self.snapshot)
        for k, v in filters.items():
            if v is not None:
                query = query.where(table.c[k] == v)
        time = (
            table.c.get("day") if resource == "daily_sales" else table.c.get("origin")
        )
        order = [c for c in table.primary_key if c.name != "snapshot"]
        if time is not None:
            if start is not None:
                query = query.where(time >= start)
            if end is not None:
                query = query.where(time <= end)
            order = [time, *[c for c in order if c.name != time.name]]
        query = query.order_by(*order).limit(limit).offset(offset)
        return [dict(row) for row in self.db.execute(query).mappings()]

    def models(self) -> list[str]:
        return list(
            self.db.scalars(
                select(Evaluation.model)
                .where(Evaluation.snapshot == self.snapshot)
                .distinct()
                .order_by(Evaluation.model)
            )
        )

    def analytics(self, start: date, end: date, sku: str | None) -> dict:
        # Collapse repeated product keys before counting the catalog. Keep
        # empty-set SUM null and COUNT zero, including absent SKU periods.
        per_product = select(
            func.count().label("n"), func.sum(Sale.units).label("units")
        ).where(Sale.snapshot == self.snapshot, Sale.day.between(start, end))
        if sku is not None:
            per_product = per_product.where(Sale.product_id == sku)
        groups = per_product.group_by(Sale.product_id).subquery()
        observations, products, units = self.db.execute(
            select(
                func.coalesce(func.sum(groups.c.n), 0),
                func.count(),
                func.sum(groups.c.units),
            )
        ).one()
        return dict(
            observations=int(observations),
            products=products,
            units=int(units) if units is not None else None,
        )

    def daily(self, start: date, end: date, sku: str | None) -> dict[date, int]:
        """One bounded read of observed dates for a series or a forecast page."""
        stmt = select(Sale.day, func.sum(Sale.units)).where(
            Sale.snapshot == self.snapshot, Sale.day.between(start, end)
        )
        if sku is not None:
            stmt = stmt.where(Sale.product_id == sku)
        rows = self.db.execute(stmt.group_by(Sale.day).order_by(Sale.day))
        return {day: int(units) for day, units in rows}

    def signal(self, sku: str, origin: date) -> Signal | None:
        # Never pass another SKU's quantities or dates beyond the review.
        bounded = (Sale.snapshot == self.snapshot, Sale.day.between(START, origin))
        history = [
            (d, n)
            for d, n in self.db.execute(
                select(Sale.day, Sale.units)
                .where(*bounded, Sale.product_id == sku)
                .order_by(Sale.day)
            )
        ]
        if not history:
            return None
        active = set(self.db.scalars(select(Sale.day).where(*bounded).distinct()))
        gaps = {
            d
            for i in range((origin - START).days + 1)
            if (d := START + i * DAY).weekday() != 5 and d not in active
        }
        return signal(tuple(calendar_values(history, origin)), origin, gaps)
