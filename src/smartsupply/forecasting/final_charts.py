"""Generate the final study from aggregate evidence, without model imports or fits."""

from __future__ import annotations

import hashlib
import json
from html import escape
from pathlib import Path

from .freeze_id import LOCK

TEAL, BLUE, ORANGE, INK = "#00796f", "#315889", "#b74721", "#183349"
MODELS = ("MA28", "Seasonal", "Ridge", "XGBoost", "Hybrid")
FINAL = "FINAL   /   11 NOV – 08 DEC 2011"


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def text(
    x: int,
    y: int,
    value: str,
    size: int = 16,
    color: str = INK,
    anchor: str = "start",
    weight: int = 400,
) -> str:
    return (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
        f'fill="{color}" font-weight="{weight}">{escape(value)}</text>'
    )


def comparison(
    path: Path,
    title: str,
    subtitle: str,
    axis: str,
    legends: tuple[str, str],
    rows: dict[str, tuple[float, float]],
    period: str = FINAL,
) -> None:
    """Two bars per category on a common scale with an explicit zero line."""
    height = 198 + len(rows) * 62
    peak = max(1, max(abs(v) for pair in rows.values() for v in pair))
    negative = any(min(pair) < 0 for pair in rows.values())
    zero = 460 if negative else 195
    scale = (260 if negative else 525) / peak
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 {height}" '
        f'font-family="Arial, Helvetica, sans-serif" width="960" height="{height}">',
        f"<title>{escape(title)}</title><desc>{escape(subtitle)}</desc>",
        '<rect width="100%" height="100%" fill="#fff"/>',
        '<rect width="8" height="78" fill="#00796f"/>',
        text(28, 36, title, 25, weight=700),
        text(28, 65, subtitle, 16),
        text(28, 104, axis, 15, weight=600),
        text(816, 104, legends[0], 15, BLUE, "end", 700),
        text(934, 104, legends[1], 15, TEAL, "end", 700),
    ]
    for i, (category, pair) in enumerate(rows.items()):
        y = 140 + i * 62
        parts.extend(
            [
                f'<path d="M25 {y - 26}H935" stroke="#dce6ec"/>',
                text(28, y + 6, category, 16, weight=600),
            ]
        )
        for j, value in enumerate(pair):
            width = abs(value) * scale
            start = zero - width if value < 0 else zero
            color = (BLUE, TEAL)[j]
            parts.append(
                f'<rect x="{start:.3f}" y="{y - 15 + 17 * j}" width="{width:.3f}" '
                f'height="13" rx="2" fill="{color}"/>'
            )
            parts.append(
                text(816 + j * 118, y + 6, f"{value:,.2f}", 16, color, "end", 600)
            )
    parts.extend(
        [
            f'<path d="M{zero} 114 V{height - 90}" stroke="#8ba1af"/>',
            text(zero, height - 72, "0", 13, INK, "middle"),
            text(28, height - 29, "UCI ONLINE RETAIL    /    " + period, 13, BLUE),
            text(930, height - 29, "SMARTSUPPLY AI", 13, TEAL, "end", 700),
            "</svg>",
        ]
    )
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def routes(path: Path, groups: dict) -> None:
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="330" '
        'viewBox="0 0 960 330" font-family="Arial, Helvetica, sans-serif">',
        "<title>Hybrid forecast sources</title>",
        '<rect width="100%" height="100%" fill="white"/>',
        text(30, 40, "Which forecasts did Hybrid use?", 26, weight=700),
        text(
            30, 71, "Each strip represents the full eligible panel. Fallback uses MA28."
        ),
    ]
    categories = [
        ("MA28", BLUE, ["other"]),
        ("XGBoost", TEAL, ["frequent_A", "recent"]),
        ("Fallback", ORANGE, ["short"]),
    ]
    for i, (key, name) in enumerate(
        [("n", "Product-weeks"), ("volume", "Recorded units")]
    ):
        y = 120 + i * 87
        parts.append(text(30, y, name, 16, weight=600))
        counts = [
            sum(groups[k]["Hybrid"][key] for k in keys) for _, _, keys in categories
        ]
        x = 30.0
        for j, (label, color, _) in enumerate(categories):
            n = counts[j]
            share = n / sum(counts)
            parts.append(
                text(
                    210 + 247 * j,
                    y,
                    f"{label}  {n:,}  ({share:.2%})",
                    15,
                    color,
                    weight=600,
                )
            )
            parts.append(
                f'<rect x="{x:.3f}" y="{y + 12}" width="{900 * share:.3f}" '
                f'height="25" fill="{color}"/>'
            )
            x += 900 * share
    parts.extend(
        [text(30, 302, "UCI ONLINE RETAIL   /   " + FINAL, 13, BLUE), "</svg>"]
    )
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def render(folder: Path) -> None:
    """Render the checked-in aggregates alone, including the validation comparison."""
    s = read_json(folder / "results.json")
    v = read_json(folder / "validation.json")
    if s["manifest"] != LOCK or checksum(folder / "frozen.json") != LOCK:
        raise ValueError("Unexpected frozen procedure")
    hashes = read_json(folder / "frozen.json")["validation_hashes"]
    if checksum(folder / "validation.json") != hashes["results.json"]:
        raise ValueError("Unexpected validation evidence")
    if checksum(folder / "fits.json") != hashes["fits.json"]:
        raise ValueError("Unexpected fit ledger")
    if checksum(folder / "search.json") != hashes["search.json"]:
        raise ValueError("Unexpected search evidence")
    if (
        checksum(folder / "results.json")
        != read_json(folder / "timing.json")["results_sha256"]
    ):
        raise ValueError("Unexpected final evidence")
    validation = {**v["scores"], "Seasonal": v["reference"]["Seasonal"]}
    for metric, title, unit in (
        ("mae", "Mean absolute error", "Units per product-week"),
        ("rmse", "Root mean squared error", "Units per product-week"),
        ("wape", "Volume-weighted absolute error", "WAPE (%)"),
        ("bias", "Signed bias", "Forecast minus recorded units per product-week"),
    ):
        comparison(
            folder / f"{metric}.svg",
            title,
            "Eight validation weeks and four final weeks • Different calendar periods",
            unit,
            ("Validation", "Final"),
            {m: (validation[m][metric], s["scores"][m][metric]) for m in MODELS},
            "VALIDATION   /   FINAL",
        )
    for group, title in (
        ("weeks", "Weekly error by Thursday close"),
        ("abc", "Error by initial ABC class"),
        ("history", "Error by training history"),
        ("pattern", "Error by frequency and variability"),
        ("volume_band", "Error by cumulative units at forecast origin"),
    ):
        data = s["weeks"] if group == "weeks" else s["segments"][group]
        aliases = {
            "1000_plus": "1,000 or more",
            "100_to_999": "100–999",
            "under_100": "Below 100",
        }
        comparison(
            folder / f"{group}.svg",
            title,
            "All eligible cases • Cohorts fixed before each forecast",
            "MAE (units per product-week)",
            ("MA28", "Hybrid"),
            {
                aliases.get(k, k): (a["MA28"]["mae"], a["Hybrid"]["mae"])
                for k, a in data.items()
            },
        )
    comparison(
        folder / "totals.svg",
        "Weekly gross bookings by forecast origin",
        "Eligible product totals • Positive and negative errors can offset each other",
        "Units per week",
        ("Recorded", "Hybrid"),
        {
            k: (
                g["Hybrid"]["volume"],
                g["Hybrid"]["volume"] + g["Hybrid"]["bias"] * g["Hybrid"]["n"],
            )
            for k, g in s["weeks"].items()
        },
    )
    comparison(
        folder / "tails.svg",
        "Absolute error distribution",
        "Product-week quantiles • See report for errors of 500 units or more",
        "Absolute error (units)",
        ("MA28", "Hybrid"),
        {
            q: tuple(
                s["paired"][m]["abs_error_quantiles"][i] for m in ("MA28", "Hybrid")
            )
            for i, q in enumerate(
                ("Median", "90th percentile", "95th percentile", "99th percentile")
            )
        },
    )
    routes(folder / "routes.svg", s["segments"]["reason"])
    p4 = read_json(folder.parent / "baselines/metrics.json")["scores"]
    p5 = read_json(folder.parent / "ml/metrics.json")["scores"]
    comparison(
        folder / "progression.svg",
        "Validation benchmarks across phases",
        "Same eight weeks and eligibility • Each row compares a reference with MA28",
        "MAE (units per product-week)",
        ("MA28", "Reference"),
        {
            k: (p4["MA28"]["mae"], a["mae"])
            for k, a in [
                ("4 · Seasonal", p4["Seasonal"]),
                ("5 · Ridge", p5["Ridge"]),
                ("5 · XGBoost", p5["XGBoost"]),
                ("6 · Ridge", validation["Ridge"]),
                ("6 · XGBoost", validation["XGBoost"]),
                ("6 · Hybrid", validation["Hybrid"]),
            ]
        },
        "VALIDATION ONLY   /   16 SEP – 10 NOV 2011",
    )


def publish(folder: Path, out: Path, result: dict) -> None:
    """Copy only aggregate JSON. Leave rows, model files and inputs local."""
    if (
        result != read_json(folder / "results.json")
        or checksum(folder / "predictions.csv") != result["predictions_sha256"]
    ):
        raise ValueError("Final output mismatch")
    sources = {
        "results.json": folder / "results.json",
        "timing.json": folder / "timing.json",
        "validation.json": folder.parent / "evaluation/results.json",
        "fits.json": folder.parent / "evaluation/fits.json",
        "search.json": folder.parent / "evaluation/search.json",
    }
    frozen = read_json(out / "frozen.json")
    if checksum(out / "frozen.json") != LOCK or result["manifest"] != LOCK:
        raise ValueError("Manifest mismatch")
    for name, value in frozen["validation_hashes"].items():
        if checksum(folder.parent / "evaluation" / name) != value:
            raise ValueError("Development evidence mismatch")
    if (
        checksum(sources["results.json"])
        != read_json(sources["timing.json"])["results_sha256"]
    ):
        raise ValueError("Final results mismatch")
    for name, path in sources.items():
        dest = out / name
        if dest.exists() and checksum(dest) != checksum(path):
            raise ValueError(f"Refusing to replace different evidence in {name}")
    for name, path in sources.items():
        (out / name).write_bytes(path.read_bytes())
    render(out)


if __name__ == "__main__":
    render(Path("docs/evaluation"))
