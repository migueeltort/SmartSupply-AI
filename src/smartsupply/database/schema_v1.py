"""Immutable schema for revision 0001. Add future revisions in separate files."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Snapshot(Base):
    __tablename__ = "snapshots"
    snapshot: Mapped[str] = mapped_column(String(32), primary_key=True)
    source: Mapped[str]
    sales_hash: Mapped[str] = mapped_column(String(64))
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True)
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    manifest: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (
        CheckConstraint("length(sales_hash)=64 AND length(fingerprint)=64"),
    )


class Scoped:
    snapshot: Mapped[str] = mapped_column(
        ForeignKey("snapshots.snapshot"), primary_key=True, sort_order=-100
    )


class Product(Scoped, Base):
    __tablename__ = "products"
    product_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    first_seen: Mapped[date]
    abc: Mapped[str | None]
    __table_args__ = (
        CheckConstraint("length(product_id)>0 AND abc IN ('A','B','C','entrant')"),
        Index("ix_product_class", "snapshot", "abc", "product_id"),
    )


def product_key() -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["snapshot", "product_id"], ["products.snapshot", "products.product_id"]
    )


class Sale(Scoped, Base):
    __tablename__ = "daily_sales"
    product_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    day: Mapped[date] = mapped_column(primary_key=True)
    units: Mapped[int] = mapped_column(BigInteger)
    price: Mapped[Decimal | None] = mapped_column(Numeric(22, 12))
    __table_args__ = (
        product_key(),
        CheckConstraint(
            "units>=0 AND (price IS NULL OR (price>=0 AND price<'NaN'::numeric))"
        ),
        Index("ix_sales_period", "snapshot", "day", "product_id"),
    )


class Run(Scoped, Base):
    """One historical batch can issue several models and origins."""

    __tablename__ = "forecast_runs"
    study: Mapped[str] = mapped_column(primary_key=True)
    horizon: Mapped[int]
    config: Mapped[dict] = mapped_column(JSONB)
    revision: Mapped[str | None]
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    artifact_hash: Mapped[str] = mapped_column(String(64))
    __table_args__ = (CheckConstraint("horizon=7 AND length(artifact_hash)=64"),)


class Evaluation(Scoped, Base):
    __tablename__ = "model_evaluations"
    study: Mapped[str] = mapped_column(primary_key=True)
    model: Mapped[str] = mapped_column(primary_key=True)
    n: Mapped[int]
    volume: Mapped[int] = mapped_column(BigInteger)
    mae: Mapped[float]
    rmse: Mapped[float]
    wape: Mapped[float | None]
    bias: Mapped[float]
    __table_args__ = (
        ForeignKeyConstraint(
            ["snapshot", "study"], ["forecast_runs.snapshot", "forecast_runs.study"]
        ),
        CheckConstraint(
            "n>0 AND volume>=0 AND mae>=0 AND mae<'Infinity'::float8 "
            "AND rmse>=0 AND rmse<'Infinity'::float8 AND abs(bias)<'Infinity'::float8 "
            "AND ((volume=0 AND wape IS NULL) OR "
            "(volume>0 AND wape IS NOT NULL AND wape>=0 AND wape<'Infinity'::float8))"
        ),
    )


class Forecast(Scoped, Base):
    __tablename__ = "forecasts"
    study: Mapped[str] = mapped_column(primary_key=True)
    model: Mapped[str] = mapped_column(primary_key=True)
    product_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    origin: Mapped[date] = mapped_column(primary_key=True)
    predicted: Mapped[float]
    __table_args__ = (
        product_key(),
        ForeignKeyConstraint(
            ["snapshot", "study", "model"],
            [
                "model_evaluations.snapshot",
                "model_evaluations.study",
                "model_evaluations.model",
            ],
        ),
        CheckConstraint("predicted>=0 AND predicted<'Infinity'::float8"),
        Index(
            "ix_forecast_history", "snapshot", "product_id", "origin", "study", "model"
        ),
    )


class ScenarioRow(Scoped, Base):
    __tablename__ = "inventory_scenarios"
    scenario: Mapped[str] = mapped_column(primary_key=True)
    version: Mapped[str]
    parameters: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (
        CheckConstraint(
            "jsonb_typeof(parameters)='object' AND parameters ? 'lead_time' AND "
            "jsonb_typeof(parameters->'lead_time')='number' "
            "AND (parameters->>'lead_time')::int BETWEEN 1 AND 3"
        ),
    )


class Simulation(Scoped, Base):
    """One row per fixed policy and scenario, including its aggregate outcome."""

    __tablename__ = "simulations"
    simulation_id: Mapped[str] = mapped_column(primary_key=True)
    scenario: Mapped[str]
    forecast_study: Mapped[str]
    forecast_model: Mapped[str]
    policy: Mapped[str]
    weeks: Mapped[int]
    metrics: Mapped[dict] = mapped_column(JSONB)
    efficient: Mapped[bool]
    __table_args__ = (
        ForeignKeyConstraint(
            ["snapshot", "scenario"],
            ["inventory_scenarios.snapshot", "inventory_scenarios.scenario"],
        ),
        ForeignKeyConstraint(
            ["snapshot", "forecast_study", "forecast_model"],
            [
                "model_evaluations.snapshot",
                "model_evaluations.study",
                "model_evaluations.model",
            ],
        ),
        UniqueConstraint("snapshot", "scenario", "policy"),
        CheckConstraint(
            "weeks>0 AND policy IN ('Fixed','LastWeek','MA28','Buffered','CostRatio')"
        ),
        CheckConstraint(
            "jsonb_typeof(metrics)='object' AND metrics ? 'total_cost' "
            "AND jsonb_typeof(metrics->'total_cost')='number' "
            "AND (metrics->>'total_cost')::numeric>=0"
        ),
    )


class Review(Scoped, Base):
    """Base positions and simulated decisions. No purchase orders."""

    __tablename__ = "inventory_reviews"
    simulation_id: Mapped[str] = mapped_column(primary_key=True)
    product_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    origin: Mapped[date] = mapped_column(primary_key=True)
    on_hand: Mapped[int]
    on_order: Mapped[int]
    safety_stock: Mapped[int]
    quantity: Mapped[int]
    fallback: Mapped[bool]
    __table_args__ = (
        product_key(),
        ForeignKeyConstraint(
            ["snapshot", "simulation_id"],
            ["simulations.snapshot", "simulations.simulation_id"],
        ),
        CheckConstraint(
            "on_hand>=0 AND on_order>=0 AND quantity>=0 AND safety_stock>=0"
        ),
    )


TABLES = {
    m.__tablename__: m
    for m in (
        Snapshot,
        Product,
        Sale,
        Run,
        Evaluation,
        Forecast,
        ScenarioRow,
        Simulation,
        Review,
    )
}
