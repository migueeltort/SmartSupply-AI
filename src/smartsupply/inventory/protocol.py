"""Predeclared retrospective experiment. No final-partition labels."""

from dataclasses import asdict

from smartsupply.eda.protocol import SALES
from smartsupply.forecasting.series import ORIGINS

from .policy import POLICIES, SCENARIOS


def protocol() -> dict:
    return {
        "version": 1,
        "study": "Retrospective weekly lost sales, simulated currency (SCU)",
        "dataset": "UCI Online Retail daily-v2",
        "sha256": SALES,
        "origins": [str(d) for d in ORIGINS],
        "forecast": "MA28 repeated flat over lead and protection",
        "forecast_horizon": 7,
        "review_period": 1,
        "policies": POLICIES,
        "scenarios": {k: asdict(s) for k, s in SCENARIOS.items()},
        "initial": (
            "First eligible close, opening weeks times trailing 56-day weekly "
            "rate, rounded up. Empty pipeline. No warm-up."
        ),
        "events": (
            "Receive due lots, review, order for t+L, consume next week's "
            "bookings, charge lost sales, closing stock and order fees. No "
            "salvage."
        ),
        "controls": (
            "Fixed opening 56-day rate, previous week, MA28, MA28 with service "
            "or shortage/(shortage+holding) quantile. Round lots up."
        ),
        "errors": (
            "Closed overlapping k-week actual minus k times contemporaneous "
            "forecast. Rank ceil((n+1)q), min 12. Otherwise max of zero, worst "
            "error and peak weekly sales."
        ),
        "metrics": (
            "Pooled fill, complete receipt cycles, lost units, shortage weeks, "
            "closing zeros, stock, orders, costs, terminal stock and pipeline."
        ),
        "comparison": "Cost vs pooled fill Pareto frontier by scenario. No tuning.",
        "cohorts": "15 Sep ABC, frequency, variability, history and later entrants",
        "example": "85123A",
    }
