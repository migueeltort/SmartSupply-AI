"""Small SVG comparisons with an explicit validation-only footer."""

from math import ceil
from pathlib import Path

from smartsupply.eda.charts import ACCENT, BLUE, GRID, INK, MUTED, TEAL, figure, label

from .baselines import MODELS

FOOTER = "UCI ONLINE RETAIL  /  VALIDATION ONLY  •  16 SEP – 10 NOV 2011"
HIGHLIGHTS = ["MA28", "Seasonal", "SBA"]


def matrix(
    path: Path,
    title: str,
    subtitle: str,
    columns: list[str],
    rows: dict[str, list[float | None]],
    axis: str,
) -> None:
    """Blue intensity scales from zero to the maximum of each column."""
    step = 748 / len(columns)
    maxima = [
        max([v or 0 for v in column] + [1])
        for column in zip(*rows.values(), strict=True)
    ]
    parts = []
    for j, col in enumerate(columns):
        parts.append(label(143 + step * (j + 0.5), 110, col, 15, "middle", INK, 600))
    for i, (name, values) in enumerate(rows.items()):
        y = 124 + i * 38
        parts.append(label(128, y + 23, name, 16, "end", INK, 600))
        for j, value in enumerate(values):
            x = 143 + j * step
            opacity = 0 if value is None else 0.06 + 0.86 * value / maxima[j]
            parts.append(
                f'<rect x="{x:.2f}" y="{y}" width="{step - 3:.2f}" height="35" '
                f'rx="4" fill="{BLUE}" opacity="{opacity:.3f}"/>'
            )
            parts.append(
                label(
                    x + step / 2,
                    y + 23,
                    "–" if value is None else f"{value:.2f}",
                    16,
                    "middle",
                    "white" if opacity > 0.58 else INK,
                )
            )
    figure(path, title, subtitle, parts, axis, 196 + 38 * len(rows), FOOTER)


def biases(path: Path, scores: dict) -> None:
    parts = []
    scale = 300 / max(1, max(abs(m["bias"]) for m in scores.values()))
    for i, name in enumerate(MODELS):
        y = 125 + 40 * i
        value = scores[name]["bias"]
        x = 500 + value * scale
        parts.append(label(130, y + 4, name, 16, "end"))
        color = ACCENT if value > 0 else TEAL
        parts.append(
            f'<rect x="{min(500, x):.1f}" y="{y - 11}" width="{abs(500 - x):.1f}" '
            f'height="21" fill="{color}" rx="3"/>'
        )
        parts.append(
            label(
                x + 10 if value > 0 else x - 10,
                y + 5,
                f"{value:+.2f}",
                16,
                "start" if value > 0 else "end",
                color,
                600,
            )
        )
    parts.extend(
        [
            label(420, 95, "Underforecast", 15, "end", TEAL),
            label(580, 95, "Overforecast", 15, color=ACCENT),
            f'<path d="M500 105V427" stroke="{MUTED}"/>',
        ]
    )
    figure(
        path,
        "Signed forecast bias",
        "Predicted minus recorded units • Zero indicates no average offset",
        parts,
        "Mean error per product-week (units)",
        503,
        FOOTER,
    )


def lines(
    path: Path,
    title: str,
    subtitle: str,
    dates: list[str],
    series: dict[str, list[float]],
) -> None:
    peak = max(max(v) for v in series.values())
    step = max(1, ceil(peak / 4))
    parts = []
    for i in range(5):
        y = 373 - 59 * i
        parts.extend(
            [
                f'<path d="M104 {y}H872" stroke="{GRID}"/>',
                label(90, y + 5, f"{step * i:,}", 15, "end"),
            ]
        )
    for j, day in enumerate(dates):
        parts.append(label(112 + j * 107, 399, day[5:], 15, "middle"))
    for i, ((name, values), color) in enumerate(
        zip(series.items(), [INK, TEAL, ACCENT, "#8054ae"], strict=True)
    ):
        x = 130 + i * 190
        dash = 'stroke-dasharray="6 4"' if i >= 2 else ""
        parts.extend(
            [
                f'<path d="M{x} 102h35" stroke="{color}" stroke-width="3" {dash}/>',
                label(x + 42, 108, name, 16, color=color, weight=600),
            ]
        )
        points = [(112 + j * 107, 373 - 59 * n / step) for j, n in enumerate(values)]
        coords = " ".join(f"{a},{b:.2f}" for a, b in points)
        parts.append(
            f'<polyline points="{coords}" fill="none" stroke="{color}" '
            f'stroke-width="3" {dash}/>'
        )
        for a, b in points:
            parts.append(f'<circle cx="{a}" cy="{b:.2f}" r="4" fill="{color}"/>')
    figure(
        path,
        title,
        subtitle,
        parts,
        "Forecast origin at Thursday close (MM-DD)",
        480,
        FOOTER,
    )


def render(out: Path, summary: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    scores = summary["scores"]
    folds = summary["folds"]
    origins = [f["origin"] for f in folds]
    dates = [d[5:] for d in origins]
    matrix(
        out / "errors.svg",
        "Absolute and quadratic errors",
        "Lower is better • Each column has its own intensity scale",
        ["MAE", "RMSE", "Median SKU MAE"],
        {
            name: [
                scores[name]["mae"],
                scores[name]["rmse"],
                summary["median_product_mae"][name],
            ]
            for name in MODELS
        },
        "Seven-day error (units) • Darker cells indicate larger values",
    )
    abc = summary["segments"]["abc"]
    groups = [g for g in ("A", "B", "C", "entrant") if g in abc]
    matrix(
        out / "abc.svg",
        "Volume-weighted error by product class",
        "Initial unit-volume ABC • Entrants first appear after the training cutoff",
        groups,
        {m: [abc[k][m]["wape"] for k in groups] for m in MODELS},
        "WAPE (%) • Darker means higher within each column",
    )
    matrix(
        out / "windows.svg",
        "Validation error by forecast origin",
        "Thursday close (MM-DD) • Missing scores indicate uncertain catalog coverage",
        dates,
        {
            m: [
                None if f["unexpected_silence"] else f["recorded_scores"][m]["wape"]
                for f in folds
            ]
            for m in MODELS
        },
        "WAPE (%) • Darker means higher within each week",
    )
    matrix(
        out / "distribution.svg",
        "Distribution of absolute errors",
        "Percent of scored product-weeks • Unit bins include the lower bound",
        ["<1", "1–5", "5–10", "10–25", "25–50", "50–100", "100–500", "≥500"],
        {
            m: [
                100 * n / summary["score_count"]
                for n in summary["absolute_error_bins"][m]
            ]
            for m in MODELS
        },
        "Absolute error (units) • Darker means a larger share within each bin",
    )
    biases(out / "bias.svg", scores)
    lines(
        out / "weekly.svg",
        "Portfolio totals by validation week",
        "Gross units for eligible SKUs only • Aggregation can hide offsetting errors",
        origins,
        {
            "Recorded": [f["all_units"] - f["new_units"] for f in folds],
            **{m: [f["sums"][m] for f in folds] for m in HIGHLIGHTS},
        },
    )
    for sku, rows in summary["examples"].items():
        lines(
            out / f"sku-{sku}.svg",
            f"Intermittent product {sku}",
            "Seven-day gross units • First code in the training segment",
            [r["origin"] for r in rows],
            {
                "Recorded": [r["actual"] for r in rows],
                **{m: [r[m] for r in rows] for m in HIGHLIGHTS},
            },
        )
