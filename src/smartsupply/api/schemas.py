"""Public contracts. Counts use units, lead and review times use whole weeks."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smartsupply.forecasting.series import ORIGINS

Sku = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,32}$")]
Policy = Literal["Fixed", "LastWeek", "MA28", "Buffered", "CostRatio"]
ABC = Literal["A", "B", "C", "entrant"]
Quantity = Annotated[int, Field(strict=True, ge=0, le=100_000_000)]
Money = Annotated[float, Field(strict=True, ge=0, le=1_000_000, allow_inf_nan=False)]


class Error(BaseModel):
    code: str
    message: str
    request_id: str


class Status(BaseModel):
    status: Literal["alive", "ready"]


class Page[T](BaseModel):
    snapshot: str
    limit: int
    offset: int
    has_more: bool
    items: list[T]


class Product(BaseModel):
    snapshot: str
    product_id: Sku
    first_seen: date
    abc: ABC | None = Field(
        description="15 September 2011 reporting cohort or later entrant"
    )


class Sale(BaseModel):
    day: date
    units: int = Field(ge=0, description="Gross booked units")
    price: Decimal | None = Field(description="GBP per unit when unambiguous")
    partial_day: bool


class SalesBucket(BaseModel):
    start: date
    end: date
    units: int = Field(ge=0, description="Recorded gross units")
    observed_days: int = Field(ge=1, le=7)


class Analytics(BaseModel):
    series: list[SalesBucket] | None = None
    snapshot: str
    start: date
    end: date
    observations: int
    products: int
    units: int | None
    includes_partial_day: bool


class Forecast(BaseModel):
    actual_units: int | None = Field(
        default=None,
        ge=0,
        description="Recorded target-week total for retrospective display",
    )
    study: str
    origin: date
    model: str
    predicted: float = Field(ge=0, description="Gross units over the next seven dates")
    target_start: date
    target_end: date
    horizon_days: Literal[7] = 7


class Models(BaseModel):
    snapshot: str
    models: list[str]
    reference: Literal["MA28"] = "MA28"


class Run(BaseModel):
    study: str
    revision: str | None
    executed_at: datetime | None
    artifact_hash: str
    horizon: int
    config: dict


class Evaluation(BaseModel):
    study: str
    model: str
    n: int
    volume: int
    mae: float
    rmse: float
    bias: float
    wape: float | None = Field(description="Percent, null for zero volume")


class Scenario(BaseModel):
    scenario: str
    version: str
    parameters: dict[str, float | int]


class Metrics(BaseModel):
    model_config = ConfigDict(extra="allow")
    orders: int | None = None
    received: int | None = None
    shortage_weeks: int | None = None
    cases: int
    requested: int
    served: int
    lost: int
    fill_rate: float | None
    cycle_service: float | None
    mean_stock: float
    total_cost: float = Field(ge=0, description="Simulated currency units")


class Simulation(BaseModel):
    snapshot: str
    simulation_id: str
    scenario: str
    policy: Policy
    forecast_study: str
    forecast_model: str
    weeks: int
    efficient: bool
    metrics: Metrics
    simulated: Literal[True] = True


class RequestData(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
        json_schema_extra={
            "examples": [
                {
                    "product_id": "10001",
                    "observation_date": "2011-09-15",
                    "inventory_on_hand": 3,
                    "policy": "Buffered",
                    "pack": 4,
                }
            ]
        },
    )
    product_id: Sku
    observation_date: date = Field(description="Eligible Thursday close in 2011")
    inventory_on_hand: Quantity
    inventory_on_order: Quantity = 0
    policy: Policy = "Buffered"
    forecast_horizon: int = Field(default=7, strict=True, ge=7, le=7)
    lead_time: int = Field(default=1, strict=True, ge=1, le=3)
    review_period: int = Field(default=1, strict=True, ge=1, le=1)
    service_level: float = Field(default=0.90, strict=True, gt=0, lt=1)
    holding_cost: Money = 0.20
    shortage_cost: Money = 2.0
    ordering_cost: Money = 5.0
    unit_purchase_cost: Money = 0
    pack: int = Field(default=1, strict=True, ge=1, le=10000)

    @field_validator("observation_date", mode="before")
    @classmethod
    def calendar_day(cls, value: object) -> object:
        if not isinstance(value, str) or len(value) != 10:
            raise ValueError("Use ISO dates")
        return value

    @model_validator(mode="after")
    def compatible(self) -> Self:
        if self.observation_date not in ORIGINS:
            raise ValueError("Unsupported review date")
        if self.lead_time == 1 and self.inventory_on_order:
            raise ValueError("Outstanding stock must exclude receipts already due")
        if min(self.holding_cost, self.shortage_cost) < 0.000001:
            raise ValueError("Holding and shortage costs must be positive")
        return self


class Recommendation(BaseModel):
    snapshot: str
    product_id: str
    observation_date: date
    policy: Policy
    model: Literal["MA28"]
    protocol: str
    simulated: Literal[True]
    purchase_order: Literal[False]
    assumptions: list[str]
    weekly_order_basis: float
    inventory_on_hand: int
    inventory_on_order: int
    backorders: int
    inventory_position: int
    forecast_units: float
    forecast_horizon: int
    lead_time: int
    review_period: int
    pack: int
    service_level: float
    holding_cost: float
    shortage_cost: float
    ordering_cost: float
    unit_purchase_cost: float
    lead_forecast: float
    protection_forecast: float
    safety_stock: int
    error_blocks: int
    fallback: bool
    buffer_quantile: float | None
    reorder_point: int
    order_up_to: int | None
    recommended_order_quantity: int
    arrival_date: date | None
