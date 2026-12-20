"""Generate calendar tables next to the machine-readable EDA results."""

from datetime import timedelta
from pathlib import Path

from .analysis import WEEKDAYS
from .protocol import START, VALIDATION


def write_tables(folder: Path, summary: dict) -> None:
    calendar = summary["calendar"]
    lines = [
        "# Training calendar",
        "",
        "Gross units on observed dates. A dash means there are no observations.",
        "Weeks start on Monday. The first and last weeks are partial.",
        "",
        "## Weekdays",
        "",
        "| Day | Observed dates | Mean units | Median units |",
        "| --- | ---: | ---: | ---: |",
    ]
    for day in WEEKDAYS:
        stats = calendar["weekday"][day]
        if stats["n"]:
            lines.append(
                f"| {day} | {stats['n']} | {stats['mean']:,.2f} | {stats['median']:,} |"
            )
        else:
            lines.append(f"| {day} | 0 | – | – |")
    monday = START - timedelta(days=START.weekday())
    weeks = [
        (monday + timedelta(days=i)).isoformat()
        for i in range(0, (VALIDATION - monday).days, 7)
    ]
    for title, keys, period in (
        ("Months", sorted(calendar["months"]), "month"),
        ("Weeks", weeks, "week"),
    ):
        lines.extend(
            [
                "",
                f"## {title}",
                "",
                "| Period | Observed dates | Gross units |",
                "| --- | ---: | ---: |",
            ]
        )
        for key in keys:
            count = calendar[f"{period}_days"].get(key, 0)
            amount = calendar[f"{period}s"].get(key)
            total = f"{amount:,}" if amount is not None else "–"
            lines.append(f"| {key} | {count} | {total} |")
    lines.extend(["", "[Daily totals and training statistics](training.json)", ""])
    (folder / "tables.md").write_text("\n".join(lines), encoding="utf-8")
