"""Generate compact public aggregates and keep SKU-level tables local."""

import csv
import json
from decimal import Decimal
from pathlib import Path

from smartsupply.data.snapshots import write_json

from .analysis import abc, concentration, reconcile_gaps, summarize
from .audit import replay
from .charts import render
from .protocol import SALES, SNAPSHOT, inputs
from .tables import write_tables


def build(sales: Path, lines: dict, folder: Path, local: Path) -> dict:
    summary, profiles = summarize(sales)
    counts = lines["counts"]
    if (
        lines["daily"] != summary["calendar"]["daily"]
        or set(lines["gbp"]) != set(profiles)
        or counts["product_days"] != summary["product_days"]["n"]
        or counts["multiple_price_days"] != summary["unpriced_days"]
    ):
        raise ValueError("Training lines and daily-v2 aggregates disagree")
    amounts = {sku: Decimal(v) for sku, v in lines["gbp"].items()}
    # Exact fixed-point weights preserve the full price scale in the contract.
    weights = {k: int(n * 10**12) for k, n in amounts.items()}
    tags = abc(weights)
    summary.update(
        value_abc=concentration(weights, tags),
        gross_gbp=str(sum(amounts.values())),
        changed_class=sum(tags[k] != p["abc"] for k, p in profiles.items()),
        lines=counts,
        largest_order_sizes=[r[2] for r in lines["largest_lines"]],
        matched_large_sizes=[r[1] for r in lines["large_reversals"]],
    )
    local.mkdir(exist_ok=True, parents=True)
    with (local / "products.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            ["product_id", *next(iter(profiles.values())), "gross_gbp", "value_abc"]
        )
        for sku, p in sorted(profiles.items()):
            writer.writerow([sku, *p.values(), amounts[sku], tags[sku]])
    render(folder, summary, profiles)
    write_tables(folder, summary)
    write_json(folder / "training.json", summary)
    return summary


def generate(root: Path, folder: Path) -> dict:
    source, archive = inputs(root)
    local = root / "analysis"
    target = local / "lines.json"
    replay(source, archive, target)
    lines = json.loads(target.read_text(encoding="utf-8"))
    sales = source / "sales.csv"
    summary = build(sales, lines, folder, local)
    write_json(
        folder / "integrity.json",
        {
            "snapshot": SNAPSHOT,
            "sales": SALES,
            "full_gap_audit": reconcile_gaps(sales),
            "boundary_audit": lines["boundary_audit"],
        },
    )
    return summary
