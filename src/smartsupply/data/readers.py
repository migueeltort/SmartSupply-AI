"""Stream the UCI workbook or a UTF-8 export without opening Excel."""

import csv
import re
from collections.abc import Iterator
from datetime import datetime, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.parsers.expat import ParserCreate
from zipfile import ZipFile

REQUIRED = {"invoiceno", "stockcode", "quantity", "invoicedate"}
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
MAX_BOOK = 64 * 1024**2
type Row = dict[str, str]


def headers(names: list[str]) -> list[str]:
    keys = [re.sub(r"[ _-]", "", key.strip().lower()) for key in names]
    if "" in keys or len(keys) != len(set(keys)):
        raise ValueError("Blank or duplicate column name")
    if missing := REQUIRED.difference(keys):
        raise ValueError(f"Missing columns: {', '.join(sorted(missing))}")
    return keys


def csv_rows(path: Path) -> Iterator[Row]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        keys = headers(next(reader, []))
        for index, values in enumerate(reader, 2):
            if len(values) != len(keys):
                raise ValueError(f"Incorrect column count in CSV record {index}")
            yield dict(zip(keys, values, strict=True))


def elements(book: ZipFile, name: str, tag: str) -> Iterator[ET.Element]:
    """Build only one chunk of matching records. Reject DTDs before expansion."""
    parser = ParserCreate(namespace_separator="}")
    ready: list[ET.Element] = []
    builder: ET.TreeBuilder | None = None
    depth = 0
    nodes = size = 0

    def reject_dtd(*args: object) -> None:
        raise ValueError("DTD declarations are not allowed in workbooks")

    def start(key: str, attrs: dict[str, str]) -> None:
        nonlocal builder, depth, nodes, size
        depth += 1
        if depth > 64:
            raise ValueError("Unexpected XML depth")
        key = "{" + key if "}" in key else key
        if key == NS + tag:
            if builder is not None:
                raise ValueError("Unexpected nested record")
            builder = ET.TreeBuilder()
            nodes = size = 0
        if builder is not None:
            nodes += 1
            if nodes > 4096:
                raise ValueError("Oversized XML record")
            builder.start(key, attrs)

    def end(key: str) -> None:
        nonlocal builder, depth
        key = "{" + key if "}" in key else key
        depth -= 1
        if builder is not None:
            builder.end(key)
            if key == NS + tag:
                ready.append(builder.close())
                builder = None

    def data(text: str) -> None:
        nonlocal size
        if builder is not None:
            size += len(text)
            if size > 1024**2:
                raise ValueError("Oversized XML text")
            builder.data(text)

    parser.StartDoctypeDeclHandler = reject_dtd
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = data
    with book.open(name) as stream:
        while chunk := stream.read(65536):
            parser.Parse(chunk, False)
            yield from ready
            ready.clear()
    parser.Parse(b"", True)
    yield from ready


def text_value(node: ET.Element) -> str:
    return "".join(x.text or "" for x in node.iter(NS + "t"))


def cell_value(cell: ET.Element, strings: list[str]) -> str:
    kind = cell.get("t", "n")
    value = cell.findtext(NS + "v", "")
    if cell.find(NS + "f") is not None or kind == "e":
        raise ValueError("Unexpected formula or error cell in workbook")
    if kind not in {"inlineStr", "s", "n", "str", "d"}:
        raise ValueError("Unsupported Excel cell type")
    if kind == "inlineStr":
        return text_value(cell)
    if kind == "s":
        if not value.isdecimal() or int(value) >= len(strings):
            raise ValueError("Invalid shared string reference")
        return strings[int(value)]
    return value


def excel_price(value: str) -> str:
    """Recover the shortest round-trip decimal of an Excel numeric cell."""
    if not re.fullmatch(
        r"[0-9]{1,32}(?:\.[0-9]{1,32})?(?:[eE][+-]?[0-9]{1,3})?", value
    ):
        return value
    amount = Decimal(value)
    if amount.is_zero():
        return "0"
    if not -12 <= amount.adjusted() <= 9:
        return value
    return format(Decimal(str(float(value))), "f")


def workbook_rows(book: ZipFile) -> Iterator[Row]:
    names = book.namelist()
    sheet = "xl/worksheets/sheet1.xml"
    shared = "xl/sharedStrings.xml"
    if sheet not in names or "xl/workbook.xml" not in names:
        raise ValueError("Missing UCI workbook or worksheet")
    if (
        len(set(names)) != len(names)
        or sum(i.file_size for i in book.infolist()) > 800 * 1024**2
    ):
        raise ValueError("Unexpected workbook size or repeated member")
    if any(
        re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n) and n != sheet for n in names
    ):
        raise ValueError("Expected a single UCI worksheet")
    if any(
        node.get("date1904") in ("1", "true")
        for node in elements(book, "xl/workbook.xml", "workbookPr")
    ):
        raise ValueError("Unsupported Excel 1904 date system")
    if shared in names and book.getinfo(shared).file_size > 32 * 1024**2:
        raise ValueError("Shared string table exceeds the UCI adapter limit")
    strings = (
        [text_value(node) for node in elements(book, shared, "si")]
        if shared in names
        else []
    )
    columns: dict[str, str] = {}
    for row in elements(book, sheet, "row"):
        cells = {}
        for cell in row.iter(NS + "c"):
            address = cell.get("r", "")
            if not re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]{0,6}", address):
                raise ValueError("Invalid workbook cell address")
            ref = address.rstrip("0123456789")
            if not ref or ref in cells:
                raise ValueError("Invalid workbook column reference")
            cells[ref] = cell
        if not columns:
            keys = headers([cell_value(c, strings) for c in cells.values()])
            columns = dict(zip(cells, keys, strict=True))
            continue
        result = dict.fromkeys(columns.values(), "")
        for ref, cell in cells.items():
            if ref not in columns:
                raise ValueError("Unexpected column in worksheet")
            key = columns[ref]
            value = cell_value(cell, strings)
            if key == "unitprice" and cell.get("t", "n") == "n":
                value = excel_price(value)
            if key == "invoicedate" and cell.get("t", "n") == "n" and value:
                try:
                    serial = float(value)
                    if serial < 61:
                        raise ValueError("Unsupported early Excel date")
                    value = (
                        datetime(1899, 12, 30) + timedelta(days=serial)
                    ).isoformat()
                except (ValueError, OverflowError):
                    value = "invalid"
            result[key] = value
        yield result


def read_rows(path: Path) -> Iterator[Row]:
    if path.suffix == ".csv":
        yield from csv_rows(path)
    elif path.suffix == ".xlsx":
        with ZipFile(path) as book:
            yield from workbook_rows(book)
    elif path.suffix == ".zip":
        with ZipFile(path) as archive:
            members = [
                i for i in archive.infolist() if i.filename == "Online Retail.xlsx"
            ]
            if len(members) != 1 or members[0].file_size > MAX_BOOK:
                raise ValueError("Expected Online Retail.xlsx in the UCI ZIP")
            with ZipFile(BytesIO(archive.read(members[0]))) as book:
                yield from workbook_rows(book)
    else:
        raise ValueError("Expected a .zip, .xlsx or .csv file")
