"""Local deployment contract checks. No cloud provider or Docker daemon needed."""

from pathlib import Path
from runpy import run_path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AWS = ROOT / "infrastructure/aws"
render = run_path(str(AWS / "render.py"))["render"]
check = run_path(str(AWS / "check_release.py"))["check"]
estimate = run_path(str(AWS / "costs.py"))["estimate"]


@pytest.mark.parametrize(
    "host",
    ["*.example.org", "localhost", "http://example.org", "foo.bar;\n}", "a.b:443"],
)
def test_edge_rejects_ambiguous_names(host: str) -> None:
    with pytest.raises(ValueError):
        render(host)


def test_same_origin_and_tls_only() -> None:
    edge = render("demo.example.org")
    assert "server_name demo.example.org;" in edge
    assert 'if ($http_origin != "https://demo.example.org")' in edge
    assert "ssl_reject_handshake on;" in edge
    assert "limit_req zone=planner" in edge
    assert "listen 80;" not in edge
    assert "@AUTHORITY@" not in edge


def test_cost_boundaries() -> None:
    assert estimate("Lightsail", 730, 200) == pytest.approx(12)
    assert estimate("EC2", 730, 200) - estimate("EC2", 730, 2) == pytest.approx(19.8)
    with pytest.raises(ValueError):
        estimate("EC2", 0, 0)


@pytest.fixture
def config() -> dict:
    services = {}
    for name in ("web", "edge", "db", "api", "migrate", "seed"):
        repo = {"edge": "web", "seed": "api", "migrate": "api"}.get(name, name)
        services[name] = {
            "image": "123456789012.dkr.ecr.eu-west-1.amazonaws.com/"
            f"smartsupply-demo/{repo}@sha256:" + "a" * 64,
            "cap_drop": ["ALL"],
            "read_only": True,
            "security_opt": ["no-new-privileges:true"],
            "environment": {"SS_SNAPSHOT": "demo", "SS_DB_USER": "ss_reader"},
        }
    services["seed"]["command"] = ["import", "demo"]
    services["web"]["ports"] = [{"host_ip": "127.0.0.1"}]
    services["edge"]["ports"] = [{"published": "443", "target": 8443}]
    services["edge"]["networks"] = {"entry": {}}
    return {
        "name": "ssportfolio",
        "services": services,
        "networks": {key: {"internal": True} for key in ["storage", "http"]},
    }


@pytest.mark.parametrize(
    "service,field,value",
    [
        ("seed", "volumes", [{"source": "historical.csv"}]),
        ("db", "ports", [{"target": 5432}]),
        ("web", "image", "nginx:latest"),
        ("api", "environment", {"SS_SNAPSHOT": "uci-v2"}),
        ("api", "environment", {"SS_SNAPSHOT": "demo", "SS_DB_USER": "ss_owner"}),
        ("edge", "privileged", True),
        ("edge", "networks", {"storage": {}}),
    ],
)
def test_release_guard(config: dict, service: str, field: str, value: object) -> None:
    check(config, "123456789012")
    config["services"][service][field] = value
    with pytest.raises(ValueError):
        check(config, "123456789012")
