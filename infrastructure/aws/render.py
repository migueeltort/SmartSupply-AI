"""Render a single reviewed DNS authority. No secrets or network calls."""

import re
import sys
from pathlib import Path


def render(authority: str) -> str:
    if authority == "demo.test:18443":
        domain = "demo.test"
    else:
        domain = authority
        label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        if len(domain) > 253 or not re.fullmatch(rf"({label}\.)+[a-z]{{2,63}}", domain):
            raise ValueError("Expected a lowercase DNS name without scheme or port")
    template = Path(__file__).with_name("nginx.conf.in").read_text()
    return template.replace("@DOMAIN@", domain).replace("@AUTHORITY@", authority)


if __name__ == "__main__":
    print(render(sys.argv[1]), end="")
