"""Small vector figures for GitHub and offline notebooks."""

from datetime import date, timedelta
from html import escape
from itertools import accumulate
from pathlib import Path

from .analysis import WEEKDAYS
from .protocol import START, VALIDATION

TEAL = "#00796f"
BLUE = "#315889"
INK = "#183349"
ACCENT = "#c34e24"
MUTED = "#4d657b"
GRID = "#dce6ec"


def label(
    x: float,
    y: float,
    value: str,
    size: int = 16,
    align: str = "start",
    color: str = INK,
    weight: int = 400,
) -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{align}" fill="{color}" '
        f'font-size="{size}" font-weight="{weight}">{escape(value)}</text>'
    )


def figure(
    path: Path,
    title: str,
    subtitle: str,
    content: list[str],
    axis: str,
    height: int = 480,
    footer: str = "UCI ONLINE RETAIL  /  TRAINING ONLY  •  01 DEC 2010 – 15 SEP 2011",
) -> None:
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="920" '
        f'height="{height}" '
        f'viewBox="0 0 920 {height}" font-family="Arial, Helvetica, sans-serif">',
        f"<title>{escape(title)}</title>",
        f"<desc>{escape(subtitle)}</desc>",
        '<rect width="100%" height="100%" fill="white"/>',
        '<rect width="8" height="83" fill="#00796f"/>',
        label(32, 38, title, 26, weight=700),
        label(32, 68, subtitle, 16, color=MUTED),
        *content,
        label(460, height - 39, axis, 16, "middle", INK, 600),
        label(
            32,
            height - 12,
            footer,
            12,
            color=MUTED,
        ),
        label(890, height - 12, "SMARTSUPPLY AI", 12, "end", TEAL, 700),
        "</svg>",
    ]
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def bars(
    path: Path, title: str, note: str, axis: str, rows: list[tuple[str, float | None]]
) -> None:
    maximum = max([v or 0 for _, v in rows] + [1])
    parts = []
    for i, (name, value) in enumerate(rows):
        y = 105 + i * 36
        width = 590 * (value or 0) / maximum
        color = TEAL if value != maximum else BLUE
        parts.extend(
            [
                label(180, y + 5, name, 16, "end"),
                f'<rect x="198" y="{y - 10}" width="590" '
                f'height="20" rx="3" fill="#f2f6f8"/>',
                f'<rect x="198" y="{y - 10}" width="{width:.2f}" '
                f'height="20" rx="3" fill="{color}"/>',
                label(
                    880,
                    y + 5,
                    f"{value:,.0f}" if value is not None else "No data",
                    16,
                    "end",
                    color,
                    600,
                ),
            ]
        )
    figure(path, title, note, parts, axis, 168 + 36 * len(rows))


def timeline(path: Path, calendar: dict, *, daily: bool = False) -> None:
    series = calendar["daily" if daily else "weeks"]
    points = [(date.fromisoformat(d), n) for d, n in sorted(series.items())]
    span = (VALIDATION - START).days

    def x(day: date) -> float:
        return 95 + 785 * (day - START).days / span

    parts = []
    peak = max(n for _, n in points)
    step = max(1, (peak + 39999) // 40000) * 10000
    for i in range(5):
        y = 370 - 65 * i
        parts.extend(
            [
                f'<path d="M95 {y}H880" stroke="{GRID}"/>',
                label(82, y + 6, f"{step * i:,}", 15, "end"),
            ]
        )
    for day, n in points:
        if daily:
            y = 370 - 260 * n / (step * 4)
            parts.append(
                f'<circle cx="{x(day):.2f}" cy="{y:.2f}" r="3.3" '
                f'fill="{TEAL}" opacity="0.8"/>'
            )
        elif START <= day and day + timedelta(days=7) <= VALIDATION:
            h = 260 * n / (step * 4)
            parts.append(
                f'<rect x="{x(day):.2f}" y="{370 - h:.2f}" width="16" '
                f'height="{h:.2f}" rx="2" fill="{TEAL}"/>'
            )
    for offset in range(span):
        day = START + timedelta(days=offset)
        if day.day == 1:
            parts.append(label(x(day), 397, day.isoformat()[:7], 13, "middle"))
    figure(
        path,
        "Daily gross sales" if daily else "Weekly gross sales",
        "Gross units per observed date • Missing dates have no marker"
        if daily
        else "Gross units per full week • Empty space means no records",
        parts,
        "Calendar month" if daily else "Monday of each week • Calendar month",
    )


def curve(path: Path, profiles: dict) -> None:
    values = sorted([p["units"] for p in profiles.values()], reverse=True)
    total = sum(values)
    parts = []
    for i in range(0, 101, 20):
        y = 370 - 2.6 * i
        parts.extend(
            [
                f'<path d="M95 {y}H875" stroke="{GRID}"/>',
                label(80, y + 5, f"{i}%", 15, "end"),
                label(95 + i * 7.8, 397, f"{i}%", 15, "middle"),
            ]
        )
    points = ["95,370"]
    for i, n in enumerate(accumulate(values), 1):
        if i % max(len(values) // 300, 1) == 0 or i == len(values):
            points.append(
                f"{95 + 780 * i / len(values):.2f},{370 - 260 * n / total:.2f}"
            )
    parts.append(
        f'<polyline points="{" ".join(points)}" fill="none" '
        f'stroke="{TEAL}" stroke-width="4"/>'
    )
    for idx, tag in enumerate(["A", "B"]):
        rank = sum(p["abc"] <= tag for p in profiles.values())
        x = 95 + 780 * rank / len(values)
        y = 370 - 260 * sum(values[:rank]) / total
        parts.extend(
            [
                f'<path d="M{x:.1f} {y:.1f}V370" stroke="{ACCENT}" '
                f'stroke-dasharray="5 4"/>',
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{ACCENT}"/>',
                label(
                    min(x + 12, 680),
                    215 + idx * 35,
                    f"Through {tag} · {rank:,} SKUs",
                    16,
                    color=INK,
                    weight=600,
                ),
            ]
        )
    figure(
        path,
        "ABC concentration by gross units",
        "Cumulative share of booked units (%) • Ranked by descending volume",
        parts,
        "Cumulative share of products (%)",
    )


def render(folder: Path, s: dict, profiles: dict) -> None:
    folder.mkdir(exist_ok=True, parents=True)
    cal = s["calendar"]
    timeline(folder / "weekly.svg", cal)
    timeline(folder / "daily.svg", cal, daily=True)
    curve(folder / "abc.svg", profiles)
    bars(
        folder / "monthly.svg",
        "Monthly gross sales",
        "All observed dates • September ends on the 15th",
        "Gross units",
        sorted(cal["months"].items()),
    )
    bars(
        folder / "weekday.svg",
        "Typical sales by weekday",
        "Medians over observed dates only • Missing weekdays remain unknown",
        "Gross units per observed day",
        [(d, cal["weekday"][d].get("median")) for d in WEEKDAYS],
    )
    bars(
        folder / "products.svg",
        "Highest-volume products",
        "Product codes ranked by total gross units • Cancellations excluded",
        "Gross units",
        s["top"],
    )
    bars(
        folder / "extremes.svg",
        "Largest product days",
        "Month-day and SKU • Each total can include multiple orders",
        "Gross units per product day",
        [(f"{d[5:]}  /  {k}", n) for n, k, d in s["outliers"]["top"][:7]],
    )
    bars(
        folder / "intermittency.svg",
        "Frequency and size variability",
        "Frequent if ADI ≤ 7 days • Stable if CV² ≤ 1 • Singletons unclassified",
        "Number of products",
        sorted(s["segments"].items()),
    )
    for key, title, note, axis, labels in [
        (
            "quantity",
            "Distribution of recorded sales",
            "Gross units per product day • Unequal bins, displayed as counts",
            "Observed product days",
            [
                "0–1",
                "2–4",
                "5–9",
                "10–19",
                "20–49",
                "50–99",
                "100–499",
                "500–999",
                "1,000+",
            ],
        ),
        (
            "price",
            "Distribution of unit prices",
            "GBP per unit • Single-price product days only • Upper limits excluded",
            "Observed single-price product days",
            [
                "Below £0.50",
                "£0.50–1",
                "£1–2",
                "£2–3",
                "£3–5",
                "£5–10",
                "£10–20",
                "£20–50",
                "£50+",
            ],
        ),
        (
            "coverage",
            "Observed product lifespan",
            "Inclusive calendar days from first to last observation",
            "Number of products",
            ["1–6 days", "7–27", "28–55", "56–83", "84–167", "168–251", "252+"],
        ),
    ]:
        bars(
            folder / f"{key}.svg",
            title,
            note,
            axis,
            list(zip(labels, s[key + "_bins"], strict=True)),
        )
