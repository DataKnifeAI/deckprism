"""Streamable HTTP MCP. Bearer required off loopback. No claim tools."""

from __future__ import annotations

import hashlib
import hmac
import os
from collections.abc import Callable
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from deckprism.server import build_mcp

LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})


def mcp_tokens() -> frozenset[str]:
    raw = os.environ.get("DECKPRISM_MCP_TOKEN", "").strip()
    return frozenset(part.strip() for part in raw.split(",") if part.strip())


def bind_requires_token(host: str) -> bool:
    return host not in LOOPBACK


def _token_ok(offered: str, tokens: frozenset[str]) -> bool:
    offered_digest = hashlib.sha256(offered.encode("utf-8")).digest()
    matched = False
    for token in tokens:
        token_digest = hashlib.sha256(token.encode("utf-8")).digest()
        matched = hmac.compare_digest(offered_digest, token_digest) or matched
    return matched


class BearerGate(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, tokens: frozenset[str], require: bool) -> None:
        super().__init__(app)
        self._tokens = tokens
        self._require = require

    async def dispatch(self, request: Request, call_next: Callable[[Request], Any]) -> Response:
        if request.url.path in {"/healthz", "/health"}:
            return await call_next(request)
        if not self._require and not self._tokens:
            return await call_next(request)
        if not self._tokens:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        auth = request.headers.get("authorization") or ""
        scheme, _, provided = auth.partition(" ")
        if scheme.lower() != "bearer" or not provided.strip():
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        if not _token_ok(provided.strip(), self._tokens):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)


async def healthz(_request: Request) -> Response:
    return JSONResponse({"status": "ok", "service": "deckprism"})


def create_http_app(*, host: str = "127.0.0.1"):
    mcp = build_mcp(
        host=host,
        stateless_http=True,
        json_response=True,
        streamable_http_path="/mcp",
    )

    @mcp.custom_route("/healthz", methods=["GET"])
    async def _healthz(request: Request) -> Response:
        return await healthz(request)

    @mcp.custom_route("/health", methods=["GET"])
    async def _health(request: Request) -> Response:
        return await healthz(request)

    app = mcp.streamable_http_app()
    app.add_middleware(BearerGate, tokens=mcp_tokens(), require=bind_requires_token(host))
    return app


def run_http(host: str, port: int) -> None:
    import uvicorn

    uvicorn.run(create_http_app(host=host), host=host, port=port, log_level="info")


def probe_listener(base: str = "http://127.0.0.1:8080") -> None:
    """CI: healthz 200 and /mcp 401 without a bearer."""
    import urllib.error
    import urllib.request

    print(urllib.request.urlopen(f"{base}/healthz", timeout=5).read().decode())
    req = urllib.request.Request(f"{base}/mcp", method="POST")
    try:
        urllib.request.urlopen(req, timeout=5)
    except urllib.error.HTTPError as exc:
        if exc.code != 401:
            raise SystemExit(f"mcp expected 401 got {exc.code}") from exc
        print("mcp 401 without bearer")
        return
    raise SystemExit("mcp allowed without bearer")
