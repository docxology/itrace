"""Loopback Host/Origin boundary shared by the local web applications.

Both the diagnostic ``live-html`` server and the private-study server bind
loopback and expose controls that mutate local state or stream camera data.
This module centralises the Host allowlist, security headers, and same-origin
checks so the two apps enforce the same trust boundary.
"""

from __future__ import annotations

import re
import secrets
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from fastapi import FastAPI, Request, WebSocket
    from starlette.responses import Response

_LOOPBACK_HOST = re.compile(
    r"(127\.0\.0\.1|localhost|\[::1\])(?::([0-9]{1,5}))?",
    re.IGNORECASE,
)
_CONTROL_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def new_control_token() -> str:
    """Return a fresh per-run token for local control endpoints."""
    return secrets.token_urlsafe(32)


def loopback_host(headers: object) -> bool:
    """True when a request carries exactly one loopback ``Host`` header."""
    host_values = headers.getlist("host") if hasattr(headers, "getlist") else []
    if len(host_values) != 1:
        return False
    match = _LOOPBACK_HOST.fullmatch(host_values[0])
    if match is None:
        return False
    port = match[2]
    return port is None or 1 <= int(port) <= 65535


def same_origin(request: Request) -> bool:
    """Reject cross-site requests by ``Origin`` or ``Sec-Fetch-Site``."""
    origin = request.headers.get("origin")
    if origin is not None:
        expected = urlsplit(str(request.url))
        if origin != f"{expected.scheme}://{expected.netloc}":
            return False
    return request.headers.get("sec-fetch-site") != "cross-site"


def websocket_allowed(websocket: WebSocket) -> bool:
    """Validate Host and Origin for a WebSocket handshake before accepting."""
    headers = websocket.headers
    if not loopback_host(headers):
        return False
    origin = headers.get("origin")
    if origin is None:
        return True
    url = websocket.url
    scheme = "https" if url.scheme == "wss" else "http"
    return origin == f"{scheme}://{url.netloc}"


def authorized(request: Request, control_token: str) -> bool:
    """True when the request carries the per-run control token."""
    supplied = request.headers.get("x-itrace-control", "")
    return secrets.compare_digest(supplied, control_token)


def install_local_boundary(
    app: FastAPI,
    *,
    control_token: str,
    label: str = "local",
) -> None:
    """Install loopback Host validation, same-origin checks, and headers."""
    from fastapi.responses import JSONResponse, PlainTextResponse

    @app.middleware("http")
    async def local_boundary(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if not loopback_host(request.headers):
            return PlainTextResponse(f"Invalid {label} host", status_code=400)
        if request.method in _CONTROL_METHODS:
            if not same_origin(request):
                return JSONResponse(
                    {"detail": f"{label} controls require the same origin"},
                    status_code=403,
                )
            if not authorized(request, control_token):
                return JSONResponse(
                    {"detail": f"{label} control token is missing or invalid"},
                    status_code=401,
                )
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: blob:; script-src 'self'; "
            "style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"
        )
        return response
