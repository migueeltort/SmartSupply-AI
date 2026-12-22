"""Reject mutable images and accidental historical or administrative exposure."""

import json
import re
import sys


def check(config: dict, account: str) -> None:
    if not re.fullmatch(r"[0-9]{12}", account):
        raise ValueError("Invalid registry account")
    services = config["services"]
    roles = dict(db="db", migrate="api", seed="api", api="api", web="web", edge="web")
    if set(services) != set(roles) or config["name"] != "ssportfolio":
        raise ValueError("Unexpected project or services")
    for name, repo in roles.items():
        spec = services[name]
        image = spec["image"]
        prefix = f"{account}.dkr.ecr.eu-west-1.amazonaws.com/smartsupply-demo/{repo}@"
        if not image.startswith(prefix) or not re.fullmatch(
            r"sha256:[0-9a-f]{64}", image[len(prefix) :]
        ):
            raise ValueError(f"Pin the approved digest for {name}")
        if image != services[repo]["image"]:
            raise ValueError("Mismatched release images")
        if (
            not spec["read_only"]
            or spec.get("privileged")
            or spec.get("network_mode")
            or spec.get("cap_add")
            or "ALL" not in spec["cap_drop"]
            or "no-new-privileges:true" not in spec["security_opt"]
        ):
            raise ValueError("Container permissions")
        ports = spec.get("ports", [])
        if name == "web":
            if len(ports) != 1 or ports[0].get("host_ip") != "127.0.0.1":
                raise ValueError("Web must remain on loopback")
        elif name == "edge":
            if (
                len(ports) != 1
                or ports[0]["published"] != "443"
                or ports[0]["target"] != 8443
                or set(spec["networks"]) != {"entry"}
            ):
                raise ValueError("Unexpected TLS exposure")
        elif ports:
            raise ValueError("Unexpected host port")
    for name in ("api", "seed"):
        if services[name]["environment"]["SS_SNAPSHOT"] != "demo":
            raise ValueError("Only synthetic data allowed")
    if services["seed"].get("volumes") or services["seed"]["command"][-1] != "demo":
        raise ValueError("Unexpected importer inputs")
    if services["api"]["environment"]["SS_DB_USER"] != "ss_reader":
        raise ValueError("API must be read only")
    for network in ("storage", "http"):
        if not config["networks"][network]["internal"]:
            raise ValueError("Internal network required")


if __name__ == "__main__":
    check(json.load(sys.stdin), sys.argv[1])
