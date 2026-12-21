"""Weekly periodic review, with separate continuous-review diagnostics."""

from dataclasses import dataclass, replace
from math import ceil, isfinite, sqrt

POLICIES = ("Fixed", "LastWeek", "MA28", "Buffered", "CostRatio")


def count(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("Expected whole nonnegative units")
    return n


def position(on_hand: int, on_order: int, backorders: int = 0) -> int:
    return count(on_hand) + count(on_order) - count(backorders)


def eoq(annual_units: float, order_cost: float, annual_holding: float) -> float:
    if annual_holding <= 0 or any(
        not isfinite(x) or x < 0 for x in (annual_units, order_cost, annual_holding)
    ):
        raise ValueError("Invalid EOQ inputs")
    return sqrt(2 * annual_units * order_cost / annual_holding)


@dataclass(frozen=True, slots=True)
class Scenario:
    """Weeks, units and simulated currency per unit-week, lost unit or order."""

    lead_time: int = 1
    initial_weeks: int = 2
    pack: int = 1
    service_level: float = 0.90
    holding_cost: float = 0.20
    shortage_cost: float = 2.0
    ordering_cost: float = 5.0
    unit_purchase_cost: float = 0.0

    def __post_init__(self) -> None:
        count(self.initial_weeks)
        if not 1 <= count(self.lead_time) <= 3 or not count(self.pack):
            raise ValueError("Lead must be 1–3 weeks and pack must be positive")
        if not 0 < self.service_level < 1:
            raise ValueError("Service quantile must be between zero and one")
        costs = (
            self.holding_cost,
            self.shortage_cost,
            self.ordering_cost,
            self.unit_purchase_cost,
        )
        if any(not isfinite(c) or c < 0 for c in costs) or min(costs[:2]) <= 0:
            raise ValueError("Use finite costs and positive holding and shortage rates")


BASE = Scenario()
SCENARIOS = {
    "base": BASE,
    "empty": replace(BASE, initial_weeks=0),
    "deep": replace(BASE, initial_weeks=4),
    "lead2": replace(BASE, lead_time=2),
    "lead3": replace(BASE, lead_time=3),
    "storage": replace(BASE, holding_cost=0.50),
    "low_penalty": replace(BASE, shortage_cost=0.50),
    "setup": replace(BASE, ordering_cost=25.0),
    "service95": replace(BASE, service_level=0.95),
    "pack6": replace(BASE, pack=6),
}


@dataclass(frozen=True, slots=True)
class Signal:
    """Everything a policy may see at issue time. Index zero is unused."""

    forecast: float
    previous: float
    fixed: float
    errors: tuple[tuple[float, ...], ...]
    peak_week: float

    def __post_init__(self) -> None:
        if any(
            not isfinite(x) or x < 0
            for x in (self.forecast, self.previous, self.fixed, self.peak_week)
        ):
            raise ValueError("Invalid forecast or historical quantity")


@dataclass(frozen=True, slots=True)
class Decision:
    quantity: int
    target: int | None
    safety: int
    fallback: bool


def buffer(errors: tuple[float, ...], level: float, peak: float) -> tuple[int, bool]:
    """Upper empirical order statistic over sorted, closed block errors."""
    if not 0 < level < 1 or not isfinite(peak) or peak < 0:
        raise ValueError("Invalid buffer inputs")
    n = len(errors)
    rank = ceil((n + 1) * level)
    if n < 12 or rank > n:
        return ceil(max(0, peak, max(errors, default=0))), True
    return ceil(max(0, errors[rank - 1])), False


def quantile(policy: str, scenario: Scenario) -> float:
    if policy == "CostRatio":
        return scenario.shortage_cost / (scenario.shortage_cost + scenario.holding_cost)
    return scenario.service_level


def recommend(policy: str, x: Signal, ip: int, s: Scenario) -> Decision:
    """Order toward a protection-period level, never gated by continuous ROP."""
    count(ip)
    if policy not in POLICIES:
        raise ValueError("Unknown policy")
    k = s.lead_time + 1
    safety, fallback = 0, False
    if policy in ("Buffered", "CostRatio"):
        safety, fallback = buffer(x.errors[k], quantile(policy, s), x.peak_week)
    if policy == "Fixed":
        target = None
        raw = ceil(x.fixed)
    else:
        weekly = x.previous if policy == "LastWeek" else x.forecast
        target = ceil(k * weekly) + safety
        raw = max(0, target - ip)
    return Decision(((raw + s.pack - 1) // s.pack) * s.pack, target, safety, fallback)


def reorder_point(x: Signal, s: Scenario, level: float) -> int:
    """Continuous-review diagnostic only, never a periodic trigger."""
    safety, _ = buffer(x.errors[s.lead_time], level, x.peak_week)
    return ceil(s.lead_time * x.forecast) + safety
