"""Small synthetic invoice lines exercise the public pipeline offline."""

import csv
import hashlib
import json
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import pytest

from smartsupply.data import snapshots
from smartsupply.data.pipeline import FIELDS, load_report, output_dir, run
from smartsupply.data.snapshots import acquire, raw_path

HEADER = "Invoice No,Stock_Code,Quantity,InvoiceDate,UnitPrice\n"
ROW = "100001,00123A,2,2011-01-01 09:00,1.50\n"


@pytest.fixture
def invoices(tmp_path: Path) -> Path:
    source = tmp_path / "input.csv"
    source.write_text(
        HEADER
        + "100003,00123A,0,2011-01-03,1.50\n"
        + ROW
        + ROW
        + "100002,00123A, 3 ,2011-01-01,1.5\n"
        "100004,99999,2,01/01/2011 10:10,\n"
        "100005,00123A,,2011-01-01,1\n"
        "C100001,00123A,-2,2011-01-03,1.50\n"
        "100006,00123A,2,2011-02-29,1\n"
        "100007,POST,2,2011-01-01,1\n",
        encoding="utf-8",
    )
    return source


def test_reproduction_and_reconciliation(tmp_path: Path, invoices: Path) -> None:
    sha = hashlib.sha256(invoices.read_bytes()).hexdigest()
    assert acquire(tmp_path, invoices, sha) == sha
    first = run(tmp_path, sha, save=False)
    assert not output_dir(tmp_path, sha).exists()
    assert first["original_rows"] == 9
    assert first["accepted_rows"] == 4
    assert first["rejected_rows"] == 5
    assert first["duplicates"] == 1
    assert first["excluded_rows"] == 2
    assert first["invalid_rows"] == 2
    assert first["missing_input"]["quantity"] == 1
    assert first["missing_input"]["unitprice"] == 1
    assert first["trimmed_accepted_rows"] == 1
    assert first["stores"] is None
    assert first["products"] == 2
    assert first["zero_sales_days"] == first["internal_missing_product_days"] == 1
    assert first["units_sold"]["total"] == 7
    assert first["processed_rows"] == 3
    for root in (tmp_path, tmp_path, tmp_path / "copy"):
        assert acquire(root, invoices) == sha
        assert run(root, sha, save=True) == first == load_report(root, sha)
        folder = output_dir(root, sha)
        assert (folder / "quality.json").read_bytes() == (
            output_dir(tmp_path, sha) / "quality.json"
        ).read_bytes()
        with (folder / "sales.csv").open() as stream:
            assert list(csv.reader(stream)) == [
                list(FIELDS),
                ["2011-01-01", "00123A", "", "", "5", "1.5", "", ""],
                ["2011-01-01", "99999", "", "", "2", "", "", ""],
                ["2011-01-03", "00123A", "", "", "0", "1.5", "", ""],
            ]
        quarantine = (folder / "quarantine.csv").read_text().splitlines()
        assert len(quarantine) == 6
        assert quarantine[1] == "3,duplicate"
        assert raw_path(root, sha).read_bytes() == invoices.read_bytes()


@pytest.mark.parametrize(
    ("field", "bad", "reason"),
    [
        ("2,", "2.5,", "invalid_quantity"),
        ("2,", "abc,", "invalid_quantity"),
        ("2,", "-1,", "cancellation_or_negative"),
        ("2011-01-01", "2011-13-01", "invalid_date"),
        ("1.50", "NaN", "invalid_price"),
        ("1.50", "-1", "invalid_price"),
        ("100001", "X12345", "unsupported_invoice"),
        ("00123A", "", "missing_required"),
    ],
)
def test_bad_row(tmp_path: Path, field: str, bad: str, reason: str) -> None:
    path = tmp_path / "test.csv"
    path.write_text(HEADER + ROW.replace(field, bad))
    result = run(tmp_path, acquire(tmp_path, path), save=True)
    assert result["rejection_reasons"] == {reason: 1}
    assert result["processed_rows"] == 0 and result["units_sold"]["mean"] is None


def test_variable_price_and_missing_column(tmp_path: Path) -> None:
    path = tmp_path / "test.csv"
    path.write_text(HEADER + ROW + ROW.replace("1.50", "1.90"))
    report = run(tmp_path, acquire(tmp_path, path), save=False)
    assert report["missing_daily_prices"] == 1 and report["accepted_rows"] == 2
    path.write_text(HEADER.replace(",UnitPrice", "") + ROW.replace(",1.50", ""))
    assert (
        run(tmp_path, acquire(tmp_path, path), save=False)["missing_daily_prices"] == 1
    )


@pytest.mark.parametrize(
    ("payload", "error"),
    [
        (b"invoiceNo,quantity\n1,2", "Missing columns"),
        (b"InvoiceNo,Invoice No\n1,2", "duplicate column"),
        (HEADER.encode(), "no data"),
        (b"\xff", "decode"),
        ((HEADER + "a,b\n").encode(), "column count"),
    ],
)
def test_invalid_csv(tmp_path: Path, payload: bytes, error: str) -> None:
    path = tmp_path / "bad.csv"
    path.write_bytes(payload)
    with pytest.raises(ValueError, match=error):
        acquire(tmp_path, path)
    assert not list((tmp_path / "raw").iterdir())


def test_no_partial_output(tmp_path: Path, invoices: Path) -> None:
    with invoices.open("a") as source:
        source.write('100009,"unterminated')
    sha = acquire(tmp_path, invoices)
    with pytest.raises(csv.Error):
        run(tmp_path, sha, save=True)
    assert not output_dir(tmp_path, sha).exists()


def test_integrity(tmp_path: Path, invoices: Path) -> None:
    with pytest.raises(FileNotFoundError):
        acquire(tmp_path, tmp_path / "absent.csv")
    with pytest.raises(ValueError, match="checksum"):
        acquire(tmp_path, invoices, "0" * 64)
    with pytest.raises(ValueError, match="snapshot ID"):
        raw_path(tmp_path, "../outside")
    sha = acquire(tmp_path, invoices)
    run(tmp_path, sha, save=True)
    (output_dir(tmp_path, sha) / "sales.csv").write_text("modified")
    with pytest.raises(ValueError, match="Checksum"):
        load_report(tmp_path, sha)
    with pytest.raises(ValueError, match="conflict"):
        run(tmp_path, sha, save=True)
    raw_path(tmp_path, sha).write_bytes(b"corrupted")
    with pytest.raises(ValueError, match="checksum"):
        run(tmp_path, sha, save=True)


def workbook(prefix: str = "", price: str = "1.5") -> bytes:
    buf = BytesIO()
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    with ZipFile(buf, "w") as book:
        book.writestr("xl/workbook.xml", f"<workbook {ns}><workbookPr/></workbook>")
        book.writestr("xl/sharedStrings.xml", f"<sst {ns}><si><t>00123A</t></si></sst>")
        columns = "".join(
            f'<c r="{letter}1" t="inlineStr"><is><t>{field}</t></is></c>'
            for letter, field in zip("ABCDE", HEADER.strip().split(","), strict=True)
        )
        book.writestr(
            "xl/worksheets/sheet1.xml",
            prefix
            + f"""
        <worksheet {ns}><sheetData>
        <row>{columns}</row>
        <row><c r="A2"><v>100001</v></c><c r="B2" t="s"><v>0</v></c>
        <c r="C2"><v>2</v></c><c r="D2"><v>40544.375</v></c>
        <c r="E2"><v>{price}</v></c></row></sheetData></worksheet>""",
        )
    return buf.getvalue()


def test_download_and_formats(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    excel = tmp_path / "input.xlsx"
    excel.write_bytes(workbook())
    source = tmp_path / "input.csv"
    source.write_text(HEADER + ROW)
    archive = BytesIO()
    with ZipFile(archive, "w") as z:
        z.writestr("Online Retail.xlsx", excel.read_bytes())

    def download(url: str, timeout: int) -> BytesIO:
        assert url == snapshots.URL and timeout > 0
        return BytesIO(archive.getvalue())

    monkeypatch.setattr(snapshots, "urlopen", download)
    results = [
        run(tmp_path, acquire(tmp_path, path), save=True)
        for path in (excel, source, None)
    ]
    assert results[0]["accepted_rows"] == 1
    assert len({result["sales_sha256"] for result in results}) == 1
    metadata = tmp_path / "raw" / str(results[-1]["sha256"]) / "manifest.json"
    assert json.loads(metadata.read_text())["source"] == snapshots.URL


def test_bad_archive_and_dtd(tmp_path: Path) -> None:
    broken = tmp_path / "bad.xlsx"
    broken.write_bytes(b"not an archive")
    with pytest.raises(BadZipFile):
        acquire(tmp_path, broken)
    broken.write_bytes(workbook("<!DOCTYPE worksheet>"))
    with pytest.raises(ValueError, match="DTD"):
        acquire(tmp_path, broken)


def test_product_scope_preserves_dates(tmp_path: Path, invoices: Path) -> None:
    sha = acquire(tmp_path, invoices)
    result = run(tmp_path, sha, save=True, product="00123A")
    assert result == load_report(tmp_path, sha, "00123A")
    assert result["original_rows"] == 9
    assert result["selected_rows"] == 7
    assert result["out_of_scope_rows"] == 2
    assert result["products"] == 1
    assert result["processed_rows"] == 2
    assert result["start"] == "2011-01-01" and result["end"] == "2011-01-03"
    assert result["internal_missing_product_days"] == 1
    assert not output_dir(tmp_path, sha).exists()
    with pytest.raises(ValueError, match="does not occur"):
        run(tmp_path, sha, save=True, product="99998")
    with pytest.raises(ValueError, match="five digits"):
        run(tmp_path, sha, save=True, product="../outside")


def test_future_sales_do_not_change_earlier_days(tmp_path: Path) -> None:
    source = tmp_path / "history.csv"
    source.write_text(HEADER + ROW)
    first = acquire(tmp_path, source)
    run(tmp_path, first, save=True)
    source.write_text(HEADER + "123456,00123A,999,2011-06-02,7\n" + ROW)
    extended = acquire(tmp_path, source)
    run(tmp_path, extended, save=True)
    assert first != extended
    earlier = (output_dir(tmp_path, first) / "sales.csv").read_bytes()
    assert (
        (output_dir(tmp_path, extended) / "sales.csv").read_bytes().startswith(earlier)
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2.5499999999999998", "2.55"),
        ("0.55000000000000004", "0.55"),
        ("7.0000000000000007E-2", "0.07"),
        ("1.234567890123", "1.234567890123"),
        ("0", "0"),
    ],
)
def test_excel_numeric_price(tmp_path: Path, raw: str, expected: str) -> None:
    xlsx = tmp_path / "sales.xlsx"
    xlsx.write_bytes(workbook(price=raw))
    sha = acquire(tmp_path, xlsx)
    report = run(tmp_path, sha, save=True)
    assert report["accepted_rows"] == 1
    with (output_dir(tmp_path, sha) / "sales.csv").open() as stream:
        assert next(csv.DictReader(stream))["price"] == expected


@pytest.mark.parametrize("price", ["1e-999", "1e999", "-1", "NaN", "0.0000000000001"])
def test_excel_price_outside_contract(tmp_path: Path, price: str) -> None:
    path = tmp_path / "bad.xlsx"
    path.write_bytes(workbook(price=price))
    report = run(tmp_path, acquire(tmp_path, path), save=False)
    assert report["rejection_reasons"] == {"invalid_price": 1}


def test_trim_and_invoice_identity(tmp_path: Path) -> None:
    path = tmp_path / "lines.csv"
    header = HEADER.strip() + ",Description\n"
    line = ROW.strip() + ",item  \n"
    path.write_text(header + line + line + line.replace("100001", "100002"))
    report = run(tmp_path, acquire(tmp_path, path), save=False)
    assert report["trimmed_accepted_fields"] == {"description": 2}
    assert report["duplicates"] == 1
    assert report["units_sold"]["total"] == 4


def test_cancellation_keeps_gross_units(tmp_path: Path) -> None:
    path = tmp_path / "sale.csv"
    path.write_text(HEADER + ROW + "C100002,00123A,-2,2011-01-01 09:12,1.50\n")
    report = run(tmp_path, acquire(tmp_path, path), save=False)
    assert report["units_sold"]["total"] == 2
    assert report["rejection_reasons"] == {"cancellation_or_negative": 1}


def test_workbook_rejects_oversized_record(tmp_path: Path) -> None:
    path = tmp_path / "oversized.xlsx"
    path.write_bytes(workbook(price="1" * 1_048_577))
    with pytest.raises(ValueError, match="Oversized XML text"):
        acquire(tmp_path, path)
