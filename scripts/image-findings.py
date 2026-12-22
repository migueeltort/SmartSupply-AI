"""Summarize every package finding without changing the Trivy release gate."""

import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

LEVELS = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN")


def summary(path: Path) -> str:
    raw = path.read_bytes()
    groups: dict[tuple[str, ...], Counter[str]] = defaultdict(Counter)
    ids = set()
    for target in json.loads(raw)["Results"]:
        for row in target.get("Vulnerabilities") or []:
            level = row["Severity"]
            if level not in LEVELS:
                raise ValueError(level)
            ids.add(row["VulnerabilityID"])
            key = (
                row["PkgName"],
                row["InstalledVersion"],
                row.get("Status", "unknown"),
                row.get("FixedVersion") or "—",
            )
            groups[key][level] += 1
    total = sum(g.total() for g in groups.values())
    lines = [
        f"### {path.name} — {total} rows, {len(ids)} unique IDs",
        "",
        f"SHA-256 `{hashlib.sha256(raw).hexdigest()}`",
        "",
        "| Package | Installed | Status | Fixed versions | C | H | M | L | U |",
        "|---|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for key, counts in sorted(groups.items()):
        values = [*key, *(str(counts[level]) for level in LEVELS)]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    for service in ("db", "api", "web"):
        print(summary(Path(sys.argv[1]) / f"{service}.scan.json"), end="\n\n")
