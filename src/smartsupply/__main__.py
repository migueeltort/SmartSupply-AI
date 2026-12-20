"""SmartSupply AI command line interface."""

import csv
import json
import sqlite3
import zlib
from argparse import ArgumentParser
from http.client import HTTPException
from importlib.metadata import version
from pathlib import Path
from xml.parsers.expat import ExpatError
from zipfile import BadZipFile

from smartsupply.data.pipeline import load_report, run
from smartsupply.data.snapshots import acquire


def main() -> None:
    """Import snapshots and prepare observed daily sales."""
    parser = ArgumentParser(prog="python -m smartsupply")
    parser.add_argument(
        "--version",
        action="version",
        version=f"SmartSupply AI {version('smartsupply-ai')}",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("data"),
        help="Local data directory (default: data)",
    )
    commands = parser.add_subparsers(dest="action")
    ingest = commands.add_parser(
        "import", help="Copy a local source or download UCI Online Retail"
    )
    inputs = ingest.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--file", type=Path, help="Local CSV, XLSX or UCI ZIP")
    inputs.add_argument(
        "--download", action="store_true", help="Download the official UCI ZIP"
    )
    ingest.add_argument("--sha256", help="Require this source checksum")
    for name, description in (
        ("validate", "Audit a snapshot without publishing output files"),
        ("process", "Save daily sales, quarantine index and quality report"),
        ("report", "Verify and display a saved quality report"),
    ):
        command = commands.add_parser(name, help=description)
        command.add_argument(
            "--product", help="Limit to one exact StockCode across all dates"
        )
        command.add_argument("snapshot", help="SHA-256 returned by import")
    args = parser.parse_args()
    try:
        if not args.action:
            parser.print_help()
        elif args.action == "import":
            print(acquire(args.root, args.file, args.sha256))
        else:
            report = (
                load_report(args.root, args.snapshot, args.product)
                if args.action == "report"
                else run(
                    args.root,
                    args.snapshot,
                    save=args.action == "process",
                    product=args.product,
                )
            )
            print(json.dumps(report, indent=2, sort_keys=True))
    except (
        OSError,
        ValueError,
        csv.Error,
        sqlite3.Error,
        BadZipFile,
        ExpatError,
        HTTPException,
        EOFError,
        zlib.error,
        NotImplementedError,
    ) as exc:
        parser.error(f"Cannot {args.action} dataset: {exc}")


if __name__ == "__main__":
    main()
