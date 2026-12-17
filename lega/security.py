"""Security headers and per-IP rate limits for the public demo (plan sections 3.10 and 16)."""

import time

from fastapi import HTTPException, Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# 'unsafe-inline' scripts stay until dashboard.html moves its script to a file.
# The other pages have no inline script, so they get the strict policy. Inline styles stay allowed
# everywhere: the dashboard and the corridor strip set positions in style attributes.
CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; "
    "form-action 'self'"
)
CSP_STRICT = CSP.replace("script-src 'self' 'unsafe-inline'", "script-src 'self'")
# The operator monitor can show a street map, so it alone may load OpenStreetMap tiles.
CSP_OPERATOR = CSP.replace(
    "img-src 'self' data:", "img-src 'self' data: https://tile.openstreetmap.org"
)
STRICT_PAGES = {"/", "/index.html", "/pin.html", "/app.html", "/halte.html"}
OPERATOR_PAGES = {"/dashboard.html"}
HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-frame-options", b"DENY"),
    (b"permissions-policy", b"geolocation=(self), camera=(), microphone=()"),
]


class SecurityHeaders:
    """Adds the security headers to every response, streams included."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope["path"]
        csp = (
            CSP_STRICT if path in STRICT_PAGES else CSP_OPERATOR if path in OPERATOR_PAGES else CSP
        )
        extra = [*HEADERS, (b"content-security-policy", csp.encode())]
        if path in OPERATOR_PAGES:
            extra.append((b"x-robots-tag", b"noindex"))

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), *extra]
            await send(message)

        await self.app(scope, receive, send_with_headers)


# No `from __future__ import annotations` in this module: FastAPI 0.115 then reads the
# `request: Request` hint below as a string and asks for `request` as a query parameter.
class RateLimit:
    """FastAPI dependency: at most `limit` requests per client IP in any 60 s, then 429."""

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.hits: dict[str, list[float]] = {}

    def __call__(self, request: Request) -> None:
        now = time.monotonic()
        ip = request.client.host if request.client else "unknown"
        recent = [t for t in self.hits.get(ip, []) if now - t < 60]
        if len(recent) >= self.limit:
            raise HTTPException(429, "too many requests", headers={"Retry-After": "60"})
        recent.append(now)
        self.hits[ip] = recent
        # Forget idle clients so the table cannot grow without bound.
        if len(self.hits) > 10_000:
            self.hits = {k: v for k, v in self.hits.items() if now - v[-1] < 60}
