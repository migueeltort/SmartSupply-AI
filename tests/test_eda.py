"""Small synthetic cases for the EDA protocol. No network or source archive."""

import csv
import json
from datetime import date, timedelta
from pathlib import Path
from xml.parsers.expat import ParserCreate

import pytest

from smartsupply.eda.analysis import (
    abc,
    calendars,
    describe,
    profile,
    reconcile_gaps,
    summarize,
)
from smartsupply.eda.audit import audit
from smartsupply.eda.protocol import BOUNDARY, FINAL, START, VALIDATION, partition
from smartsupply.eda.report import build


def test_window_boundaries() -> None:
    step = timedelta(days=1)
    assert partition(START) == partition(VALIDATION - step) == "train"
    assert partition(VALIDATION) == partition(FINAL - step) == "validation"
    assert partition(FINAL) == partition(BOUNDARY - step) == "final"
    assert partition(BOUNDARY) == "boundary"
    assert (FINAL - VALIDATION).days == 56
    assert (BOUNDARY - FINAL).days == 28
    with pytest.raises(ValueError):
        partition(BOUNDARY + step)


def test_statistics() -> None:
    stats = describe([1, 2, 3, 4])
    assert stats["median"] == stats["mean"] == 2.5
    assert stats["q1"] == 1.75 and stats["q3"] == 3.25
    assert stats["sd"] == pytest.approx((5 / 3) ** 0.5)
    assert describe([7])["sd"] is None
    assert describe([]) == {"n": 0}


def test_calendar_preserves_partial_weeks_and_missing_days() -> None:
    c = calendars({date(2011, 1, 30): 7, date(2011, 1, 31): 1, date(2011, 2, 1): 4})
    assert c["weeks"] == {"2011-01-24": 7, "2011-01-31": 5}
    assert c["months"] == {"2011-01": 8, "2011-02": 4}
    assert c["weekday"]["Sat"] == {"n": 0}


def test_threshold_crossing_and_deterministic_ties() -> None:
    assert abc({"X": 80, "B": 15, "Y": 5}) == {"X": "A", "B": "B", "Y": "C"}
    assert abc({"Z": 10, "D": 10, "P": 80}) == {"P": "A", "D": "B", "Z": "B"}
    assert abc({"Z": 90, "A": 10})["Z"] == "A"
    with pytest.raises(ValueError):
        abc({"Z": 0})


def test_sparse_product_has_no_filled_values() -> None:
    p = profile([(START, 1), (START + timedelta(days=19), 3)])
    assert p["adi"] == 10 and p["cv2"] == pytest.approx(0.5)
    assert p["gaps"] == 18 and p["segment"] == "sparse stable"
    assert p["short"]
    assert profile([(START, 0)])["adi"] is None
    assert profile([(START, 5)])["segment"] == "unclassified"


@pytest.fixture
def sales(tmp_path: Path) -> Path:
    path = tmp_path / "sales.csv"
    path.write_text(
        "date,product_id,units_sold,price\n"
        "2010-12-01,00001,1,2\n2010-12-02,00001,1,2\n"
        "2010-12-04,00002,0,0\n2010-12-06,00001,1,2\n"
        "2010-12-07,00001,1000,\n"
    )
    return path


def test_gaps_and_outliers(sales: Path) -> None:
    result, products = summarize(sales)
    assert result["availability"]["zero"] == 1
    assert result["availability"]["gaps"] == 3
    assert result["availability"]["no_catalog_records"] == 2
    assert reconcile_gaps(sales) == {"internal": 3, "no_catalog_records": 2}
    assert result["outliers"]["units"] == 1000
    assert result["price"]["min"] == 0 and result["unpriced_days"] == 1
    assert result["units"] == products["00001"]["units"] == 1003


def test_holdout_and_validation_cannot_change_training_results(sales: Path) -> None:
    before = summarize(sales)
    with sales.open("a") as out:
        for day in (VALIDATION, FINAL, BOUNDARY):
            out.write(f"{day},99999,999999,999\n{day},00001,9000,500\n")
    assert before == summarize(sales)


def test_quarantine_and_temporal_linkage() -> None:
    sale = dict(
        invoiceno="100001",
        invoicedate="2011-02-04T10:00",
        quantity="4000",
        stockcode="12345",
        unitprice="1",
        customerid="private-fixture",
    )
    cancel = dict(
        sale, invoiceno="C100002", invoicedate="2011-02-04T10:12", quantity="-4000"
    )
    result = audit(
        [sale, sale, cancel], {2: "duplicate", 3: "cancellation_or_negative"}
    )
    assert result["counts"]["repeat_units"] == 4000
    assert result["counts"]["cancel_units"] == -4000
    assert result["counts"]["units"] == 4000
    assert len(result["large_reversals"]) == 1
    assert "private-fixture" not in json.dumps(result)
    assert result == audit(
        [sale, sale, cancel, dict(sale, invoicedate=str(FINAL))],
        {2: "duplicate", 3: "cancellation_or_negative"},
    )
    assert not audit(
        [sale, dict(cancel, invoicedate=str(VALIDATION))],
        {2: "cancellation_or_negative"},
    )["large_reversals"]


def test_reports_are_deterministic_and_reconciled(tmp_path: Path, sales: Path) -> None:
    lines = {
        "counts": {"product_days": 5, "multiple_price_days": 1},
        "daily": {
            "2010-12-01": 1,
            "2010-12-02": 1,
            "2010-12-04": 0,
            "2010-12-06": 1,
            "2010-12-07": 1000,
        },
        "gbp": {"00001": "1100", "00002": "0"},
        "large_reversals": [],
        "largest_lines": [],
    }

    def report(folder: Path) -> dict[str, bytes]:
        build(sales, lines, folder, tmp_path / "local")
        return {p.name: p.read_bytes() for p in folder.iterdir()}

    first = report(tmp_path / "one")
    assert first == report(tmp_path / "two")
    assert json.loads(first["training.json"])["units"] == 1003
    assert len(first) == 13
    assert b"2010-12-27 | 0 |" in first["tables.md"]
    for name, payload in first.items():
        if name.endswith(".svg"):
            ParserCreate().Parse(payload, True)
            assert b"<title>" in payload and b"<desc>" in payload
    with (tmp_path / "local/products.csv").open() as stream:
        assert len(list(csv.DictReader(stream))) == 2
    lines["daily"] = {}
    with pytest.raises(ValueError, match="disagree"):
        report(tmp_path / "bad")
