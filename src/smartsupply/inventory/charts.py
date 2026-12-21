"""Small deterministic inventory figures from aggregate scenario results alone."""

from math import ceil
from pathlib import Path

from smartsupply.eda.charts import ACCENT, BLUE, GRID, MUTED, TEAL, figure, label
from smartsupply.forecasting.final_charts import comparison

from .policy import POLICIES
from .study import LOCK

PERIOD = "SIMULATION   /   16 SEP – 10 NOV 2011"
FOOTER = "UCI ONLINE RETAIL    /    " + PERIOD
COLORS = (BLUE, TEAL, ACCENT, "#805598", "#9b6b17")


def bars(
    path: Path,
    title: str,
    axis: str,
    values: dict[str, list[float]],
    keys: tuple[str, ...],
) -> None:
    parts = []
    peak = max(1, max(sum(a) for a in values.values()))
    for i, k in enumerate(keys):
        parts.append(label(170 + 175 * i, 111, k, 16, color=COLORS[i], weight=600))
    for j, (policy, amounts) in enumerate(values.items()):
        y = 137 + 46 * j
        parts.append(label(137, y + 17, policy, 16, "end", weight=600))
        x = 157.0
        for color, v in zip(COLORS[: len(amounts)], amounts, strict=True):
            width = 565 * v / peak
            parts.append(
                f'<rect x="{x:.2f}" y="{y}" width="{width:.2f}" height="23" '
                f'fill="{color}"/>'
            )
            x += width
        parts.append(label(881, y + 17, f"{sum(amounts):,.2f}", 16, "end", weight=600))
    figure(
        path,
        title,
        "Simulated base scenario • Same weekly bookings and eligibility",
        parts,
        axis,
        428,
        FOOTER,
    )


def timeline(
    path: Path, title: str, dates: list[str], lines: dict[str, list[int]]
) -> None:
    parts = []
    tick = max(1, ceil(max(max(v) for v in lines.values()) / 4000)) * 1000
    for i in range(5):
        y = 360 - 55 * i
        parts.extend(
            [
                label(107, y + 5, f"{tick * i:,}", 14, "end", MUTED),
                f'<path d="M119 {y}H884" stroke="{GRID}"/>',
            ]
        )
    for i, d in enumerate(dates):
        parts.append(label(132 + 104 * i, 390, d[5:], 15, "middle"))
    for j, (k, vals) in enumerate(lines.items()):
        c = COLORS[j]
        parts.append(label(130 + j * 335, 110, k, 16, color=c, weight=600))
        points = [(132 + i * 104, 360 - v * 55 / tick) for i, v in enumerate(vals)]
        coords = " ".join(f"{x},{y:.2f}" for x, y in points)
        parts.append(
            f'<polyline points="{coords}" stroke="{c}" fill="none" stroke-width="3"/>'
        )
        for x, y in points:
            parts.append(f'<circle cx="{x}" cy="{y:.2f}" r="4" fill="{c}"/>')
    figure(
        path,
        title,
        "Simulated base scenario • Catalog totals in units",
        parts,
        "Review origin (month-day) • Following week's activity",
        465,
        FOOTER,
    )


def tradeoff(path: Path, scores: dict, efficient: list[str]) -> None:
    parts = []
    ceiling = max(1, max(v["total_cost"] for v in scores.values()) * 1.12)
    for i in range(5):
        y = 365 - i * 55
        parts.append(label(95, y + 5, f"{i * 25}%", 14, "end"))
        parts.append(f'<path d="M105 {y}H795" stroke="{GRID}"/>')
        x = 105 + i * 172.5
        parts.append(label(x, 393, f"{i * ceiling / 4000:,.0f}", 14, "middle"))
    # Number points to keep the legend readable even for near-identical costs.
    for i, p in enumerate(POLICIES):
        row = scores[p]
        x = 105 + 690 * row["total_cost"] / ceiling
        if row["fill_rate"] is None:
            continue
        y = 365 - 220 * row["fill_rate"]
        color = TEAL if p in efficient else BLUE
        parts.extend(
            [
                label(52 + i * 172, 110, f"{i + 1}  {p}", 16, color=color, weight=600),
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="12" fill="{color}"/>',
                label(x, y + 5, str(i + 1), 14, "middle", "white", 700),
            ]
        )
    figure(
        path,
        "Simulated cost versus unit fill",
        "Fill rate (%) on vertical axis • Teal marks non-dominated base policies",
        parts,
        "Total cost (thousand simulated currency units)",
        465,
        FOOTER,
    )


def draw(folder: Path, r: dict) -> list[str]:
    if r["protocol"] != LOCK:
        raise ValueError("Unexpected inventory protocol")
    variants = r["scenarios"]
    scores = variants["base"]["scores"]
    dates = [w["origin"] for w in r["weeks"]]
    names = []

    def file(name: str) -> Path:
        names.append(name + ".svg")
        return folder / names[-1]

    for k, title, axis, scale in (
        ("total_cost", "Total cost by policy", "Simulated currency units (SCU)", 1),
        ("fill_rate", "Share of requested units served", "Fill rate (%)", 100),
        ("shortage_weeks", "Weeks with unmet requests", "SKU-weeks with lost sales", 1),
        ("mean_stock", "Average closing inventory", "Units per SKU-week", 1),
        ("orders", "Replenishment frequency", "Positive orders", 1),
    ):
        bars(
            file(k), title, axis, {p: [scores[p][k] * scale] for p in POLICIES}, (axis,)
        )
    bars(
        file("costs"),
        "Where did the simulated cost arise?",
        "Total cost (SCU)",
        {
            p: [scores[p][k] for k in ("holding", "shortage", "ordering")]
            for p in POLICIES
        },
        ("Holding", "Shortage", "Ordering"),
    )
    timeline(
        file("inventory"),
        "Closing inventory across weekly reviews",
        dates,
        {
            p: [w["base"][p]["closing"] for w in r["weeks"]]
            for p in ("MA28", "Buffered")
        },
    )
    timeline(
        file("receipts"),
        "Buffered orders arrive one week later",
        dates,
        {
            k.title(): [w["base"]["Buffered"][k] for w in r["weeks"]]
            for k in ("orders", "received")
        },
    )
    timeline(
        file("safety"),
        "Two separate stock calculations",
        dates,
        {
            "Protection buffer (2 weeks)": [
                w["protection_buffers"] for w in r["weeks"]
            ],
            "Diagnostic reorder point (1 week)": [
                w["lead_reorder_points"] for w in r["weeks"]
            ],
        },
    )
    for key, title, groups in (
        (
            "abc",
            "Unit fill by initial ABC class",
            {
                k.split("/")[1]: v
                for k, v in r["segments"].items()
                if k.startswith("abc/")
            },
        ),
        (
            "lead",
            "Sensitivity to replenishment lead time",
            {
                f"{i} week(s)": variants[k]["scores"]
                for i, k in enumerate(("base", "lead2", "lead3"), 1)
            },
        ),
    ):
        comparison(
            file(key),
            title,
            "Simulated scenarios • Common requests across policies",
            "Fill rate (%)",
            ("MA28", "Buffered"),
            {
                k: tuple(v[p]["fill_rate"] * 100 for p in ("MA28", "Buffered"))
                for k, v in groups.items()
                if v["MA28"]["requested"]
            },
            PERIOD,
        )
    tradeoff(file("tradeoff"), scores, variants["base"]["frontier"])
    return names
