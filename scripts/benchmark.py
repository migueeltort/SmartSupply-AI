"""Fixed local ASGI workload. No network HTTP transport or configurable targets."""

import asyncio
import json
import resource
import sys
from contextlib import nullcontext
from math import ceil
from statistics import median
from time import perf_counter, process_time

import httpx
from fastapi import FastAPI

from smartsupply.api.app import application, create_app


class Fixture:
    snapshot = "demo"

    def ready(self) -> bool:
        return True

    def models(self) -> list[str]:
        return ["MA28"]

    def analytics(self, *args: object) -> dict:
        return dict(products=2, units=441, observations=294)

    def daily(self, *args: object) -> dict:
        from datetime import date

        return {date(2011, 9, 15): 441}

    def page(self, *args: object, **kwargs: object) -> list[dict]:
        return []


async def run(app: FastAPI, budget: int) -> None:
    failed = []
    cpu = process_time()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1"
    ) as client:
        for path in (
            "/ready",
            "/api/v1/models",
            "/api/v1/products?limit=12",
            "/api/v1/analytics/sales?bucket=weekly",
            "/api/v1/inventory/simulations?limit=50",
        ):
            expected = (await client.get(path)).raise_for_status().json()

            async def measure(path: str, expected: object) -> float:
                start = perf_counter()
                response = await client.get(path)
                elapsed = (perf_counter() - start) * 1000
                if response.raise_for_status().json() != expected:
                    raise ValueError(f"Inconsistent response on {path}")
                return elapsed

            times = []
            for batch in range(52):
                group = await asyncio.gather(
                    *(measure(path, expected) for _ in range(4))
                )
                if batch >= 2:
                    times.extend(group)
            times.sort()
            if times[ceil(0.95 * len(times)) - 1] >= budget:
                failed.append(path)
            print(
                json.dumps(
                    dict(
                        path=path,
                        n=len(times),
                        median=median(times),
                        p95=times[ceil(0.95 * len(times)) - 1],
                        p99=times[ceil(0.99 * len(times)) - 1],
                    )
                )
            )
    scale = 1024**2 if sys.platform == "darwin" else 1024
    print(
        json.dumps(
            dict(
                cpu_s=process_time() - cpu,
                peak_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / scale,
            )
        )
    )

    if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / scale >= 512:
        failed.append("peak RSS")
    if failed:
        raise SystemExit(f"Budget exceeded: {failed}")


if __name__ == "__main__":
    if sys.argv[1:] == ["--postgres"]:
        from smartsupply.database.settings import Settings

        cfg = Settings()
        if (cfg.db_host, cfg.db_user, cfg.snapshot) != (
            "127.0.0.1",
            "ss_reader",
            "uci-v2",
        ):
            raise SystemExit("Use scripts/postgres-local bench")
        asyncio.run(run(create_app(), 500))
    elif not sys.argv[1:]:
        asyncio.run(run(application(lambda: nullcontext(Fixture())), 50))
    else:
        raise SystemExit("Use no arguments for the fixture workload")
