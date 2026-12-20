"""Descriptive paired comparisons with a single prespecified primary policy."""

import pandas as pd

from .metrics import score

METHODS = ("MA28", "Seasonal", "Ridge", "XGBoost", "Hybrid")


def scores(rows: pd.DataFrame) -> dict:
    return {m: score(rows.actual.tolist(), rows[m].tolist()) for m in METHODS}


def decision(pooled: dict, weeks: dict, groups: dict, limits: dict) -> dict:
    base = pooled["MA28"]
    h = pooled["Hybrid"]
    if len(weeks) != 4 or not {"C", "sparse"} <= groups.keys():
        return {"outcome": "inconclusive"}
    wins = sum(w["Hybrid"]["mae"] < w["MA28"]["mae"] for w in weeks.values())
    checks = {
        "gain": h["mae"] < base["mae"]
        and h["mae"] <= limits["mae_ratio"] * base["mae"],
        "weekly": wins >= limits["wins"],
        "rmse": h["rmse"] <= limits["rmse_ratio"] * base["rmse"],
        "bias": abs(h["bias"]) <= abs(base["bias"]),
        **{
            g: groups[g]["Hybrid"]["mae"]
            <= limits["segment_ratio"] * groups[g]["MA28"]["mae"]
            for g in ("C", "sparse")
        },
    }
    return {
        "outcome": "favorable" if all(checks.values()) else "criteria not met",
        "checks": checks,
        "wins": wins,
    }


def summarize(rows: pd.DataFrame, limits: dict) -> dict:
    if rows.duplicated(["product_id", "forecast_origin"]).any() or rows.empty:
        raise ValueError("Invalid final keys")
    all_scores = scores(rows)
    valid = rows[rows.complete]
    pooled = scores(valid)
    weeks = {k: scores(g) for k, g in valid.groupby("forecast_origin")}
    groups = {
        col: {key: scores(group) for key, group in valid.groupby(col)}
        for col in (
            "abc",
            "frequency",
            "variation",
            "pattern",
            "history",
            "age_band",
            "reason",
            "volume_band",
        )
    }
    result = decision(pooled, weeks, {**groups["abc"], **groups["frequency"]}, limits)
    errors = valid[list(METHODS)].sub(valid.actual, axis=0).abs()
    stats = {}
    for m in METHODS:
        err = errors[m]
        diff = err - errors.MA28
        base = pooled["MA28"]["mae"]
        stats[m] = {
            "mae_saved": float(-diff.mean()) if len(valid) else None,
            "relative_pct": float(-100 * diff.mean() / base) if base else None,
            "wins": int((diff < -1e-9).sum()),
            "ties": int((diff.abs() <= 1e-9).sum()),
            "losses": int((diff > 1e-9).sum()),
            "abs_error_quantiles": [
                float(err.quantile(q)) for q in (0.5, 0.9, 0.95, 0.99, 1)
            ]
            if len(valid)
            else [],
            "at_least_500": int((err >= 500).sum()),
            "leave_week_out_delta": {
                k: float(diff[valid.forecast_origin != k].mean()) for k in weeks
            }
            if len(weeks) > 1
            else {},
        }
    return {
        **result,
        "scores": pooled,
        "recorded_scores": all_scores,
        "weeks": weeks,
        "segments": groups,
        "paired": stats,
        "issued": len(rows),
        "scored": len(valid),
        "coverage": {m: float(rows[m].notna().mean()) for m in METHODS},
    }
