"""One weekly lost-sales ledger per SKU, scenario and policy."""

from dataclasses import dataclass
from math import ceil

from .policy import Decision, Scenario, Signal, count, position, recommend


@dataclass(frozen=True, slots=True)
class Step:
    opening: int
    receipt: int
    outstanding: int
    decision: Decision
    requested: int
    served: int
    lost: int
    closing: int
    cycle_complete: bool
    cycle_success: bool

    @property
    def pending(self) -> int:
        return self.outstanding + self.decision.quantity


@dataclass(slots=True)
class Ledger:
    on_hand: int
    pipeline: list[int]
    cycle_ok: bool | None = None

    @classmethod
    def start(cls, x: Signal, s: Scenario) -> "Ledger":
        return cls(ceil(x.fixed * s.initial_weeks), [0] * s.lead_time)

    def advance(self, x: Signal, requested: int, policy: str, s: Scenario) -> Step:
        """Only the settlement step can use the current target."""
        count(requested)
        if len(self.pipeline) != s.lead_time:
            raise ValueError("Receipt schedule must match lead time")
        receipt = count(self.pipeline[0])
        before = position(self.on_hand, sum(count(n) for n in self.pipeline))
        outstanding = sum(self.pipeline[1:])
        action = recommend(policy, x, before, s)
        completed = receipt > 0 and self.cycle_ok is not None
        success = completed and bool(self.cycle_ok)
        if receipt:
            self.cycle_ok = True
        available = self.on_hand + receipt
        served = min(available, requested)
        lost = requested - served
        if lost and self.cycle_ok is not None:
            self.cycle_ok = False
        step = Step(
            self.on_hand,
            receipt,
            outstanding,
            action,
            requested,
            served,
            lost,
            available - served,
            completed,
            success,
        )
        self.on_hand = step.closing
        self.pipeline = self.pipeline[1:] + [action.quantity]
        if self.on_hand + sum(self.pipeline) != before + action.quantity - served:
            raise RuntimeError("Inventory balance failed")
        return step


@dataclass(slots=True)
class Totals:
    cases: int = 0
    requested: int = 0
    served: int = 0
    lost: int = 0
    shortage_weeks: int = 0
    zero_closes: int = 0
    closing_sum: int = 0
    max_available: int = 0
    orders: int = 0
    ordered: int = 0
    received: int = 0
    initial: int = 0
    terminal: int = 0
    outstanding: int = 0
    cycles: int = 0
    successful: int = 0
    fallbacks: int = 0
    buffer_sum: int = 0

    def add(self, r: Step, first: bool, last: bool) -> None:
        self.cases += 1
        self.requested += r.requested
        self.served += r.served
        self.lost += r.lost
        self.shortage_weeks += r.lost > 0
        self.zero_closes += r.closing == 0
        self.closing_sum += r.closing
        self.max_available = max(self.max_available, r.opening + r.receipt)
        self.orders += r.decision.quantity > 0
        self.ordered += r.decision.quantity
        self.received += r.receipt
        self.initial += r.opening if first else 0
        self.terminal += r.closing if last else 0
        self.outstanding += r.pending if last else 0
        self.cycles += r.cycle_complete
        self.successful += r.cycle_success
        self.fallbacks += r.decision.fallback
        self.buffer_sum += r.decision.safety

    def metrics(self, s: Scenario) -> dict:
        if (
            self.requested != self.served + self.lost
            or self.initial + self.received != self.served + self.terminal
            or self.ordered != self.received + self.outstanding
        ):
            raise RuntimeError("Panel stock or flow mismatch")
        costs = {
            "holding": round(self.closing_sum * s.holding_cost, 6),
            "shortage": round(self.lost * s.shortage_cost, 6),
            "ordering": round(self.orders * s.ordering_cost, 6),
            "purchase": round(self.ordered * s.unit_purchase_cost, 6),
        }
        return {
            **{k: getattr(self, k) for k in self.__slots__},
            "fill_rate": self.served / self.requested if self.requested else None,
            "cycle_service": self.successful / self.cycles if self.cycles else None,
            "mean_stock": self.closing_sum / self.cases if self.cases else None,
            **costs,
            "total_cost": round(sum(costs.values()), 6),
        }


def frontier(scores: dict) -> list[str]:
    """Minimize simulated cost and maximize pooled unit fill within one scenario."""

    def dominates(a: dict, b: dict) -> bool:
        return (
            a["fill_rate"] is not None
            and a["total_cost"] <= b["total_cost"]
            and a["fill_rate"] >= b["fill_rate"]
            and (a["total_cost"] < b["total_cost"] or a["fill_rate"] > b["fill_rate"])
        )

    return sorted(
        k
        for k, b in scores.items()
        if b["fill_rate"] is not None
        and not any(dominates(a, b) for a in scores.values())
    )
