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
