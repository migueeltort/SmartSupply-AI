"""Offline Compose policy checks and loopback-only browser gateway probes."""

import json
import re
import sys
from pathlib import Path

import httpx

URL = "http://127.0.0.1:18080"


def require(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(message)


def database_config(model: dict) -> None:
    db = model["services"]["db"]
    require(db["user"] == "70:70", "PostgreSQL identity")
    require("pgdata" not in model["volumes"], "Legacy volume")
    (volume,) = [v for v in db["volumes"] if v["type"] == "volume"]
    require(volume["source"] == "pg16_alpine", "Expected separate Alpine volume")
    require(volume["target"] == "/var/lib/postgresql/data", "Unexpected PGDATA mount")
    require(
        model["volumes"]["pg16_alpine"]["name"] == model["name"] + "_pg16_alpine",
        "Unexpected physical volume",
    )


def config(model: dict, release: str) -> None:
    services = model["services"]
    require(set(services) == {"api", "db", "web", "seed", "migrate"}, "Service set")
    for name, spec in services.items():
        require(spec["read_only"] and not spec.get("privileged"), name)
        require("ALL" in spec["cap_drop"], name)
        require("no-new-privileges:true" in spec["security_opt"], name)
        require(not spec.get("network_mode") and not spec.get("cap_add"), name)
        for mount in spec.get("volumes", []):
            require(mount["type"] == "volume" or mount["read_only"], "Writable bind")
            require("docker.sock" not in mount["source"], "Unexpected socket")
        if name != "web":
            require(not spec.get("ports"), name)
    database_config(model)
    (port,) = services["web"]["ports"]
    require(port["host_ip"] == "127.0.0.1" and port["target"] == 8080, "Exposure")
    for net in ("storage", "http"):
        require(model["networks"][net]["internal"], net)
    require("storage" not in services["web"]["networks"], "Database isolation")
    for name, user in (
        ("api", "ss_reader"),
        ("seed", "ss_import"),
        ("migrate", "ss_owner"),
    ):
        spec = services[name]
        require(spec["environment"]["SS_DB_USER"] == user, name)
        require([s["source"] for s in spec["secrets"]] == [user], name)
    for name in ("api", "seed"):
        require(services[name]["environment"]["SS_SNAPSHOT"] == release, name)
    require(services["seed"]["command"][-1] == release, release)
    files = services["seed"].get("volumes", [])
    require(len(files) == (0 if release == "demo" else 6), "Input scope")


def inspect(containers: list[dict]) -> None:
    require(len(containers) == 5, "Expected three services and two jobs")
    for container in containers:
        label = container["Config"]["Labels"]["com.docker.compose.service"]
        require(
            container["Config"]["User"].split(":")[0] not in ("", "root", "0"), label
        )
        state = container["State"]
        if label in ("seed", "migrate"):
            require(state["Status"] == "exited" and state["ExitCode"] == 0, label)
        else:
            require(state["Health"]["Status"] == "healthy", label)
        ports = container["HostConfig"]["PortBindings"] or {}
        if label == "web":
            require(
                ports == {"8080/tcp": [{"HostIp": "127.0.0.1", "HostPort": "18080"}]},
                label,
            )
        else:
            require(not ports, label)


def smoke(release: str) -> None:
    with httpx.Client(base_url=URL, timeout=10, trust_env=False) as client:
        for path in ("/health", "/ready", "/docs", "/openapi.json"):
            client.get(path).raise_for_status()
        html = client.get("/planner").raise_for_status()
        require(html.headers["cache-control"] == "no-store", "HTML cache")
        require("default-src 'self'" in html.headers["content-security-policy"], "CSP")
        require(html.headers["x-frame-options"] == "DENY", "Framing")
        require(html.headers["x-content-type-options"] == "nosniff", "MIME")
        script = re.search(r'src="(/assets/[^"]+\.js)"', html.text)
        if not script:
            raise ValueError("Missing versioned script")
        asset = client.get(script[1]).raise_for_status()
        require("immutable" in asset.headers["cache-control"], "Asset cache")
        api = "/api/v1"
        require(client.get(api + "/models").json()["snapshot"] == release, "Snapshot")
        sku = "10001" if release == "demo" else "85123A"
        body = dict(product_id=sku, inventory_on_hand=0, observation_date="2011-09-15")
        path = api + "/inventory/recommendations"
        result = client.post(
            path, headers={"Origin": URL}, json=body
        ).raise_for_status()
        advice = result.json()
        require(advice["product_id"] == sku and advice["model"] == "MA28", "Advice")
        require(advice["simulated"] and advice["purchase_order"] is False, "Order")
        denied = client.post(path, headers={"Origin": "https://example.org"}, json=body)
        require(denied.status_code == 403, "Foreign origin")
        require(
            client.get("/health", headers={"Host": "example.org"}).status_code == 400,
            "Host",
        )


def scan(files: list[str]) -> None:
    blockers = 0
    for file in files:
        report = json.loads(Path(file).read_text())
        require(bool(report.get("Results")), "Empty Trivy report")
        require(
            any(r.get("Class") == "os-pkgs" for r in report["Results"]),
            "Missing OS package inventory",
        )
        for result in report["Results"]:
            for item in result.get("Vulnerabilities") or []:
                severity = item["Severity"]
                print(
                    file,
                    severity,
                    item["VulnerabilityID"],
                    item["PkgName"],
                    item.get("FixedVersion") or "no known fix",
                )
                blockers += severity in {"HIGH", "CRITICAL"}
    require(not blockers, "High or critical vulnerabilities block publication")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["config", release]:
            config(json.load(sys.stdin), release)
        case ["inspect"]:
            inspect(json.load(sys.stdin))
        case ["smoke", release]:
            smoke(release)
        case ["scan", *files] if len(files) == 3:
            scan(files)
        case _:
            raise SystemExit("Expected config, inspect, smoke or scan")
