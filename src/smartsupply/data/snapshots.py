"""Content-addressed, immutable input snapshots."""

import hashlib
import json
import re
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO
from urllib.request import urlopen

from .readers import read_rows

URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
DOI = "https://doi.org/10.24432/C5BW33"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path: Path, data: dict[str, object]) -> None:
    path.write_text(
        json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def raw_path(root: Path, snapshot: str) -> Path:
    if not re.fullmatch("[a-f0-9]{64}", snapshot):
        raise ValueError("Expected a full lowercase SHA-256 snapshot ID")
    folder = root / "raw" / snapshot
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if (
        not isinstance(manifest, dict)
        or manifest.get("sha256") != snapshot
        or manifest.get("format") not in (".csv", ".xlsx", ".zip")
    ):
        raise ValueError("Invalid snapshot manifest")
    path = folder / ("source" + manifest["format"])
    if digest(path) != snapshot:
        raise ValueError("Raw checksum mismatch. Restore the original snapshot.")
    return path


def copy_input(source: BinaryIO, target: Path) -> None:
    with target.open("xb") as dest:
        while chunk := source.read(1024**2):
            dest.write(chunk)
            if dest.tell() > 256 * 1024**2:
                raise ValueError("Source exceeds the 256 MiB UCI adapter limit")


def acquire(root: Path, local: Path | None, expected: str | None = None) -> str:
    """Import a local file or fetch the fixed public URL on explicit request."""
    raw = root / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    suffix = local.suffix.lower() if local else ".zip"
    if suffix not in (".csv", ".xlsx", ".zip"):
        raise ValueError("Expected a .zip, .xlsx or .csv file")
    with TemporaryDirectory(dir=raw) as tmp:
        stage = Path(tmp)
        path = stage / ("source" + suffix)
        if local:
            with local.open("rb") as stream:
                copy_input(stream, path)
        else:
            with urlopen(URL, timeout=60) as response:  # noqa: S310 - fixed HTTPS URL
                copy_input(response, path)
        snapshot = digest(path)
        if expected is not None and snapshot != expected.lower():
            raise ValueError("Source SHA-256 does not match the requested checksum")
        if (raw / snapshot).exists():
            raw_path(root, snapshot)
            return snapshot
        with closing(read_rows(path)) as rows:
            if next(rows, None) is None:
                raise ValueError("Source contains no data rows")
        write_json(
            stage / "manifest.json",
            {
                "sha256": snapshot,
                "format": suffix,
                "bytes": path.stat().st_size,
                "source": local.name if local else URL,
                "adapter": "uci-online-retail",
                "reference": DOI,
                "method": "local" if local else "download",
                "imported_utc": datetime.now(UTC).isoformat(),
            },
        )
        stage.rename(raw / snapshot)
        return snapshot
