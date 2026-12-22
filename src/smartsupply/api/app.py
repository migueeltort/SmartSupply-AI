"""Loopback-only development app with bounded requests and redacted errors."""

import json
import logging
import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from smartsupply.database.port import Factory, StoreUnavailable

from .routes import api, health
from .schemas import Error

LOG = logging.getLogger("uvicorn.error")
MAX_BODY = 8192


def error(scope: Scope, status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        {"code": code, "message": message, "request_id": scope["request_id"]},
        status_code=status,
    )


class Boundary:
    def __init__(self, app: ASGIApp, origin: str | None) -> None:
        self.app = app
        self.origin = origin

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = perf_counter()
        scope["request_id"] = uuid4().hex
        status = 0

        async def respond(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"].append(
                    (b"x-request-id", scope["request_id"].encode())
                )
                message["headers"].extend(
                    [
                        (b"x-content-type-options", b"nosniff"),
                        (b"x-frame-options", b"DENY"),
                        (b"referrer-policy", b"no-referrer"),
                        (b"cache-control", b"no-store"),
                    ]
                )
                if scope["path"].startswith("/api/"):
                    message["headers"].append(
                        (
                            b"content-security-policy",
                            b"default-src 'none'; frame-ancestors 'none'",
                        )
                    )
            await send(message)

        try:
            await self.dispatch(scope, receive, respond)
        except Exception:
            if status:
                raise
            await error(scope, 500, "internal_error", "Request failed")(
                scope, receive, respond
            )
        finally:
            LOG.info(
                json.dumps(
                    dict(
                        request_id=scope["request_id"],
                        method=scope["method"],
                        route=getattr(scope.get("route"), "path", "unmatched"),
                        status=status,
                        elapsed_ms=round((perf_counter() - started) * 1000, 3),
                        internal_error=status >= 500,
                    )
                )
            )

    async def dispatch(self, scope: Scope, receive: Receive, send: Send) -> None:
        request = Request(scope, receive)
        host = request.headers.get("host", "")
        origin = request.headers.get("origin")
        if (
            len(request.headers.getlist("host")) != 1
            or len(request.headers.getlist("origin")) > 1
        ):
            await error(scope, 400, "headers", "Ambiguous request headers")(
                scope, receive, send
            )
            return
        if not re.fullmatch(r"(127\.0\.0\.1|localhost)(:[0-9]{1,5})?", host):
            await error(scope, 400, "host", "Local host required")(scope, receive, send)
            return
        if "origin" in request.headers and origin not in (
            self.origin,
            "http://" + host,
        ):
            await error(scope, 403, "origin", "Origin denied")(scope, receive, send)
            return
        if len(scope["query_string"]) > 2048 or len(scope["path"]) > 256:
            await error(scope, 414, "uri", "URI too long")(scope, receive, send)
            return
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_BODY:
                await error(scope, 413, "size", "Request exceeds 8192 bytes")(
                    scope, receive, send
                )
                return
            body.extend(chunk)
        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)


def application(
    factory: Factory,
    origin: str | None = None,
    dispose: Callable[[], None] | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            if dispose:
                dispose()

    app = FastAPI(
        title="SmartSupply AI",
        version="1.0.0",
        lifespan=lifespan,
        description="Local research API. Observed gross bookings and simulated stock. "
        "The example uses a synthetic snapshot. No purchase orders.",
        responses={
            k: {"model": Error} for k in (400, 403, 404, 413, 414, 422, 500, 503)
        },
    )
    app.state.factory = factory
    if origin:
        if not re.fullmatch(r"http://(127\.0\.0\.1|localhost):[0-9]{1,5}", origin):
            raise ValueError("Only one explicit local CORS origin is supported")
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[origin],
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type"],
        )
    app.add_middleware(Boundary, origin=origin)

    @app.exception_handler(StoreUnavailable)
    async def unavailable(request: Request, _: StoreUnavailable) -> JSONResponse:
        return error(
            request.scope, 503, "unavailable", "Database or snapshot unavailable"
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [
            str(x)
            for x in exc.errors()[0]["loc"]
            if x
            in {
                "limit",
                "offset",
                "product_id",
                "observation_date",
                "pack",
                "policy",
                "inventory_on_hand",
                "inventory_on_order",
                "lead_time",
                "service_level",
                "review_period",
                "forecast_horizon",
                "start",
                "end",
                "model",
                "scenario",
            }
        ]
        return error(
            request.scope,
            422,
            "validation",
            "Invalid " + (fields[-1] if fields else "request"),
        )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        return error(request.scope, exc.status_code, "http_error", str(exc.detail))

    app.include_router(health)
    app.include_router(api)
    return app


def create_app() -> FastAPI:
    from smartsupply.database.repository import reader
    from smartsupply.database.settings import Settings, connect

    cfg = Settings()
    engine = connect(cfg)
    return application(lambda: reader(engine, cfg.snapshot), cfg.origin, engine.dispose)
