"""Pinned inputs and half-open analysis windows."""

from datetime import date
from pathlib import Path

from smartsupply.data.pipeline import load_report, output_dir
from smartsupply.data.snapshots import raw_path

SNAPSHOT = "f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b"
SALES = "dc9eb327208cf5d2d7711c75361e6bd76b55478723053d6920ce4386d7965899"
START = date(2010, 12, 1)
VALIDATION = date(2011, 9, 16)
FINAL = date(2011, 11, 11)
BOUNDARY = date(2011, 12, 9)


def partition(day: date) -> str:
    if START <= day < VALIDATION:
        return "train"
    if VALIDATION <= day < FINAL:
        return "validation"
    if FINAL <= day < BOUNDARY:
        return "final"
    if day == BOUNDARY:
        return "boundary"
    raise ValueError("Date outside the approved UCI snapshot")


def inputs(root: Path) -> tuple[Path, Path]:
    report = load_report(root, SNAPSHOT)
    if (
        report["schema"] != "daily-v2"
        or report["sales_sha256"] != SALES
        or report["quarantine_sha256"]
        != "bff4aefec1a5372e9af87df76ef6cbc4df919361b911235f4c34318e687a3d3e"
    ):
        raise ValueError("Expected the audited daily-v2 snapshot")
    return output_dir(root, SNAPSHOT), raw_path(root, SNAPSHOT)
