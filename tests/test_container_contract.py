"""Offline checks for the Compose trust boundary and clean demo."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from smartsupply.database.evidence import audit, demo
from smartsupply.database.settings import Settings


def test_compose_host_is_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SS_DB_PASSWORD", "test-only")
    monkeypatch.setenv("SS_DB_HOST", "db")
    assert Settings().db_host == "db"
    monkeypatch.setenv("SS_DB_HOST", "external.example")
    with pytest.raises(ValidationError):
        Settings()


def test_clean_demo_has_no_file_dependency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    result = audit(demo())
    assert result["fingerprint"] == (
        "72d1fb2a90b003f96b67768b4254e3620dd94514e3fd1ec73af5ec9029657674"
    )
    assert result["validated"]["products"] == 2


@pytest.mark.parametrize("severity", ["HIGH", "CRITICAL"])
def test_scans_reject_unfixed_blockers(tmp_path: Path, severity: str) -> None:
    import json
    from runpy import run_path

    scan = run_path("scripts/stack-check.py")["scan"]
    file = tmp_path / "report.json"
    item = {"Severity": severity, "VulnerabilityID": "fixture", "PkgName": "demo"}
    result = {"Class": "os-pkgs", "Vulnerabilities": [item]}
    file.write_text(json.dumps({"Results": [result]}))
    with pytest.raises(RuntimeError, match="block publication"):
        scan([str(file)])


def test_scans_require_os_inventory(tmp_path: Path) -> None:
    from runpy import run_path

    scan = run_path("scripts/stack-check.py")["scan"]
    file = tmp_path / "report.json"
    file.write_text('{"Results":[{"Class":"os-pkgs"}]}')
    scan([str(file)])
    file.write_text('{"Results":[{"Class":"lang-pkgs"}]}')
    with pytest.raises(RuntimeError, match="Missing OS"):
        scan([str(file)])


def test_database_rejects_reuse_of_debian_volume() -> None:
    from runpy import run_path

    validate = run_path("scripts/stack-check.py")["database_config"]
    mount = {
        "type": "volume",
        "source": "pg16_alpine",
        "target": "/var/lib/postgresql/data",
    }
    volume = {"name": "check_pg16_alpine"}
    db = {"user": "70:70", "volumes": [mount]}
    model = {
        "name": "check",
        "services": {"db": db},
        "volumes": {"pg16_alpine": volume},
    }
    validate(model)
    volume["name"] = "check_pgdata"
    with pytest.raises(RuntimeError, match="physical volume"):
        validate(model)
    volume["name"] = "check_pg16_alpine"
    db["user"] = "999:999"
    with pytest.raises(RuntimeError, match="identity"):
        validate(model)
