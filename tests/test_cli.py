"""Check the installed command through its public entry point."""

import subprocess
import sys
from importlib.metadata import version
from pathlib import Path


def run_cli(directory: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run outside the checkout to catch packaging errors."""
    return subprocess.run(  # noqa: S603 - Fixed interpreter and test arguments.
        [sys.executable, "-I", "-m", "smartsupply", *args],
        cwd=directory,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def test_version(tmp_path: Path) -> None:
    result = run_cli(tmp_path, "--version")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"SmartSupply AI {version('smartsupply-ai')}"
    assert not result.stderr


def test_default_help(tmp_path: Path) -> None:
    result = run_cli(tmp_path)
    assert result.returncode == 0, result.stderr
    assert "--version" in result.stdout


def test_rejects_unknown_options(tmp_path: Path) -> None:
    result = run_cli(tmp_path, "--unknown")
    assert result.returncode == 2
    assert "--unknown" in result.stderr


def test_data_commands(tmp_path: Path) -> None:
    source = tmp_path / "synthetic.csv"
    source.write_text(
        "InvoiceNo,InvoiceDate,StockCode,Quantity\n"
        "123456,2011-06-02,12345,0\n"
        "123457,2011-06-01,12345,4\n"
    )
    result = run_cli(tmp_path, "import", "--file", str(source))
    assert result.returncode == 0, result.stderr
    sha = result.stdout.strip()
    assert len(sha) == 64
    for action in ("validate", "process", "report"):
        result = run_cli(tmp_path, action, sha)
        assert result.returncode == 0, result.stderr
        assert '"processed_rows": 2' in result.stdout
        assert '"zero_sales_days": 1' in result.stdout
    bad = run_cli(tmp_path, "import", "--file", "missing.csv")
    assert bad.returncode == 2 and "missing.csv" in bad.stderr
    assert "Traceback" not in bad.stderr
