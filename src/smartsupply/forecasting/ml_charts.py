"""Validation-only comparisons using the same SVG primitives as Phase 4."""

from pathlib import Path

from smartsupply.data.snapshots import write_json
from smartsupply.eda.charts import ACCENT, INK, TEAL, figure, label

from .charts import FOOTER, lines, matrix
from .ml_backtesting import METHODS
from .ml_report import read


def importance(path: Path, summary: dict) -> None:
    parts = []
    units = {
        "Ridge": "units per SD",
        "Forest": "impurity share",
        "HistGB": "permuted MAE change (units)",
        "XGBoost": "normalized gain",
    }
    for i, (name, metric) in enumerate(units.items()):
        x = 32 + 450 * (i % 2)
        y = 114 + 215 * (i // 2)
        parts.append(label(x, y, f"{name}  /  {metric}", 16, color=INK, weight=600))
        scores = summary["importance"][name]
        top = sorted(scores, key=lambda k: -abs(scores[k]))[:6]
        peak = max([abs(scores[k]) for k in top] + [1e-12])
        for j, k in enumerate(top):
            value = scores[k]
            level = y + 27 + j * 26
            color = TEAL if value >= 0 else ACCENT
            parts.extend(
                [
                    label(x, level, k, 14),
                    f'<rect x="{x + 118}" y="{level - 12}" height="13" '
                    f'width="{203 * abs(value) / peak:.2f}" fill="{color}"/>',
                    label(x + 397, level, f"{value:.4f}", 14, "end", color),
                ]
            )
    figure(
        path,
        "Feature signals across eight weekly fits",
        "Six largest absolute mean values per estimator • Each panel has its own scale",
        parts,
        "Bar length shows magnitude • Orange marks negative values",
        574,
        FOOTER,
    )


def render(out: Path, s: dict, t: dict) -> None:
    out.mkdir(exist_ok=True, parents=True)
    scores = s["scores"]
    fs = s["folds"]
    origins = [f["origin"] for f in fs]
    matrix(
        out / "errors.svg",
        "Weekly forecast error",
        "Paired product-weeks • Lower is better",
        ["MAE (units)", "RMSE (units)", "WAPE (%)"],
        {k: [scores[k][metric] for metric in ("mae", "rmse", "wape")] for k in METHODS},
        "Darker cells indicate larger errors within each column",
    )
    matrix(
        out / "windows.svg",
        "Error by forecast origin",
        "Thursday close (MM-DD) • One seven-day target per origin",
        [d[5:] for d in origins],
        {k: [f["scores"][k]["wape"] for f in fs] for k in METHODS},
        "WAPE (%) • Darker cells indicate larger errors within each week",
    )
    for group in ("abc", "pattern", "history"):
        data = s["segments"][group]
        keys = list(data)
        aliases = {
            "sparse stable": "Sparse S",
            "sparse variable": "Sparse V",
            "frequent stable": "Freq. S",
            "frequent variable": "Freq. V",
            "unclassified": "Unknown",
        }
        matrix(
            out / f"{group}.svg",
            f"Error by {group.upper() if group == 'abc' else group}",
            "Initial cohorts • S = stable, V = variable • Dash = zero volume",
            [aliases.get(k, k) for k in keys],
            {m: [data[k][m]["wape"] for k in keys] for m in METHODS},
            "WAPE (%) • Darker cells indicate larger errors within each cohort",
        )
    matrix(
        out / "distribution.svg",
        "Distribution of absolute errors",
        "Percent of eligible product-weeks • Unit bins include their lower bound",
        ["<1", "1–5", "5–10", "10–25", "25–50", "50–100", "100–500", "≥500"],
        {
            k: [100 * v / s["cases"] for v in s["absolute_error_bins"][k]]
            for k in METHODS
        },
        "Absolute error (units) • Darker cells indicate larger shares per bin",
    )
    for file, title, group in (
        ("weekly", "Linear and bagged forecasts", ("MA28", "Ridge", "Forest")),
        ("boosting", "Boosted forecasts", ("Seasonal", "HistGB", "XGBoost")),
    ):
        lines(
            out / f"{file}.svg",
            title,
            "Seven-day gross units • Eligible products only",
            origins,
            {
                "Recorded": [f["scores"]["MA28"]["volume"] for f in fs],
                **{k: [f["totals"][k] for f in fs] for k in group},
            },
        )
    matrix(
        out / "timing.svg",
        "Training and inference time",
        "Eight origins combined • Shared data preparation and diagnostics excluded",
        ["Fit (seconds)", "Predict (milliseconds)"],
        {k: [t["fit"][k], 1000 * t["predict"][k]] for k in METHODS},
        "Local CPU timings • Independent scales per column",
    )
    importance(out / "importance.svg", s)


def report(root: Path, out: Path) -> dict:
    summary, timing = read(root)
    render(out, summary, timing)
    write_json(out / "metrics.json", summary)
    write_json(out / "timing.json", timing)
    return summary["scores"]
