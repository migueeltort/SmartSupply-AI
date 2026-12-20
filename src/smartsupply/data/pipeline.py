"""Audit invoice lines and aggregate observed product days on disk."""

import csv
import hashlib
import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from .readers import REQUIRED, Row, read_rows
from .snapshots import digest, raw_path, write_json

SCHEMA = "daily-v2"
FIELDS = (
    "date",
    "product_id",
    "store_id",
    "category",
    "units_sold",
    "price",
    "promotion",
    "stock_available",
)
SKU = re.compile(r"[0-9]{5}[a-zA-Z]*")
INPUT_FIELDS = REQUIRED | {"unitprice", "description", "country", "customerid"}
ABSENT = ("store_id", "category", "promotion", "stock_available")


def parse_date(value: str) -> str:
    if re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
        r"(?:[ T][0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,6})?)?)?",
        value,
    ):
        return datetime.fromisoformat(value).date().isoformat()
    return datetime.strptime(value, "%m/%d/%Y %H:%M").date().isoformat()


def parse_line(row: Row) -> tuple[str, str, int, str | None]:
    if any(not row[key] for key in REQUIRED):
        raise ValueError("missing_required")
    try:
        day = parse_date(row["invoicedate"])
    except ValueError as exc:
        raise ValueError("invalid_date") from exc
    if not re.fullmatch(r"-?\d{1,9}", row["quantity"], re.ASCII):
        raise ValueError("invalid_quantity")
    units = int(row["quantity"])
    if row["invoiceno"].upper().startswith("C") or units < 0:
        raise ValueError("cancellation_or_negative")
    if not re.fullmatch(r"[0-9]{6}", row["invoiceno"]):
        raise ValueError("unsupported_invoice")
    product = row["stockcode"]
    if not SKU.fullmatch(product):
        raise ValueError("unsupported_stock_code")
    amount = row.get("unitprice", "")
    if amount and not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,12})?", amount):
        raise ValueError("invalid_price")
    price = format(Decimal(amount).normalize(), "f") if amount else None
    return day, product, units, price


def stage_lines(
    db: sqlite3.Connection, path: Path, rejected: Path, product: str | None
) -> dict[str, object]:
    db.executescript("""
        PRAGMA temp_store=FILE;
        PRAGMA cache_size=-16384;
        CREATE TABLE seen (fingerprint BLOB PRIMARY KEY) WITHOUT ROWID;
        CREATE TABLE sales (day TEXT, product TEXT, units INTEGER, price TEXT);
    """)
    missing: Counter[str] = Counter(dict.fromkeys((*sorted(REQUIRED), "unitprice"), 0))
    reasons: Counter[str] = Counter()
    trimmed: Counter[str] = Counter()
    price_column = False
    accepted = corrected = total = skipped = 0
    with rejected.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["record", "reason"])
        for total, original in enumerate(read_rows(path), 1):
            if total == 1:
                price_column = "unitprice" in original
            row = {k: v.strip() for k, v in original.items()}
            if product is not None and row["stockcode"] != product:
                skipped += 1
                continue
            for field in missing:
                missing[field] += not row.get(field)
            fingerprint = hashlib.sha256(
                json.dumps(row, sort_keys=True).encode()
            ).digest()
            inserted = db.execute(
                "INSERT OR IGNORE INTO seen VALUES (?)", (fingerprint,)
            )
            if not inserted.rowcount:
                reason = "duplicate"
            else:
                try:
                    line = parse_line(row)
                except ValueError as exc:
                    reason = str(exc)
                else:
                    db.execute("INSERT INTO sales VALUES (?,?,?,?)", line)
                    accepted += 1
                    if row != original:
                        corrected += 1
                        trimmed.update(
                            k for k in INPUT_FIELDS if row.get(k) != original.get(k)
                        )
                    continue
            reasons[reason] += 1
            writer.writerow([total, reason])
    if not total:
        raise ValueError("Source contains no data rows")
    selected = total - skipped
    if not selected:
        raise ValueError("Selected product does not occur in this snapshot")
    excluded = sum(
        reasons[k]
        for k in (
            "cancellation_or_negative",
            "unsupported_invoice",
            "unsupported_stock_code",
        )
    )
    return {
        "original_rows": total,
        "product_filter": product,
        "out_of_scope_rows": skipped,
        "selected_rows": selected,
        "accepted_rows": accepted,
        "rejected_rows": selected - accepted,
        "duplicates": reasons["duplicate"],
        "invalid_rows": selected - accepted - reasons["duplicate"] - excluded,
        "excluded_rows": excluded,
        "trimmed_accepted_rows": corrected,
        "trimmed_accepted_fields": dict(trimmed),
        "rejection_reasons": dict(reasons),
        "missing_input": dict(missing),
        "unit_price_column_present": price_column,
    }


def aggregate(db: sqlite3.Connection, target: Path) -> dict[str, object]:
    db.execute("""CREATE TABLE daily AS
        SELECT day, product, SUM(units) AS units,
               CASE WHEN COUNT(price)=COUNT(*) AND MIN(price)=MAX(price)
                    THEN MIN(price) END AS price
        FROM sales GROUP BY day, product""")
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(FIELDS)
        for day, product, units, price in db.execute(
            "SELECT * FROM daily ORDER BY day, product"
        ):
            writer.writerow((day, product, None, None, units, price, None, None))
    count, products, start, end, total, low, high, mean, zeros, missing_price = (
        db.execute("""
        SELECT COUNT(*),COUNT(DISTINCT product),MIN(day),MAX(day),SUM(units),
               MIN(units),MAX(units),AVG(units),COUNT(*) FILTER(WHERE units=0),
               COUNT(*)-COUNT(price) FROM daily
    """).fetchone()
    )
    gaps = db.execute("""
        SELECT COALESCE(SUM(span)-COUNT(*),0) FROM (
            SELECT CAST(julianday(day) - julianday(LAG(day) OVER
                   (PARTITION BY product ORDER BY day)) AS INTEGER) AS span FROM daily
        ) WHERE span IS NOT NULL
    """).fetchone()[0]
    return {
        "processed_rows": count,
        "products": products,
        "stores": None,
        "unavailable_fields": list(ABSENT),
        "start": start,
        "end": end,
        "missing_daily_prices": missing_price,
        "internal_missing_product_days": gaps,
        "zero_sales_days": zeros,
        "units_sold": {"total": total, "min": low, "max": high, "mean": mean},
    }


def output_dir(root: Path, snapshot: str, product: str | None = None) -> Path:
    base = root / "processed" / SCHEMA / snapshot
    if product is None:
        return base
    if not SKU.fullmatch(product):
        raise ValueError("Product must have five digits and an optional letter suffix")
    # Keep case-sensitive product variants distinct on macOS filesystems.
    return root / "samples" / SCHEMA / snapshot / product.encode("ascii").hex()


def run(
    root: Path, snapshot: str, *, save: bool, product: str | None = None
) -> dict[str, object]:
    source = raw_path(root, snapshot)
    target = output_dir(root, snapshot, product)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp)
        sales = stage / "sales.csv"
        rejects = stage / "quarantine.csv"
        database = stage / "work.sqlite"
        with closing(sqlite3.connect(database)) as db:
            report = stage_lines(db, source, rejects, product)
            report.update(aggregate(db, sales))
        database.unlink()
        report.update(
            schema=SCHEMA,
            sha256=snapshot,
            sales_sha256=digest(sales),
            quarantine_sha256=digest(rejects),
        )
        write_json(stage / "quality.json", report)
        if save:
            if target.exists():
                for name in ("sales.csv", "quality.json", "quarantine.csv"):
                    if digest(stage / name) != digest(target / name):
                        raise ValueError(
                            "Output conflict. Review saved files before retrying."
                        )
            else:
                stage.rename(target)
        return report


def load_report(
    root: Path, snapshot: str, product: str | None = None
) -> dict[str, object]:
    raw_path(root, snapshot)
    target = output_dir(root, snapshot, product)
    report = json.loads((target / "quality.json").read_text(encoding="utf-8"))
    if (
        not isinstance(report, dict)
        or report.get("sha256") != snapshot
        or report.get("schema") != SCHEMA
        or report.get("product_filter") != product
    ):
        raise ValueError("Invalid quality report")
    for name in ("sales", "quarantine"):
        if report.get(name + "_sha256") != digest(target / (name + ".csv")):
            raise ValueError(f"Checksum mismatch for {name}.csv")
    return report
