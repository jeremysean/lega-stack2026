"""Web push for a pinned route: tell the passenger when the next bus is 2 stops away (#41).

Run:  python -m lega.push      prints a new VAPID private key for LEGA_VAPID_PRIVATE_KEY

Unset, push is off and the pinned page shows no button. A request is for one notification: it is
deleted once sent, or after 2 hours. Requests live in memory, so a restart drops them.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import time
from dataclasses import dataclass
from urllib.parse import quote, urlsplit

from cryptography.hazmat.primitives import serialization
from fastapi import APIRouter, Depends, HTTPException
from py_vapid import Vapid02  # type: ignore[import-untyped]
from pydantic import BaseModel, ConfigDict, Field
from pywebpush import webpush  # type: ignore[import-untyped]

from .security import RateLimit
from .sim import Network

PRIVATE_KEY = os.getenv("LEGA_VAPID_PRIVATE_KEY", "")
# Push services want a way to reach the sender.
SUBJECT = os.getenv("LEGA_VAPID_SUBJECT", "https://15-233-30-0.sslip.io")
STOPS_AWAY = 2
EXPIRES_S = 2 * 3600
MAX_REQUESTS = 500
# The server posts to the address a browser gives it, so only real push services are allowed.
PUSH_HOSTS = ("fcm.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com")
PUSH_SUFFIXES = (".push.apple.com", ".notify.windows.com")

log = logging.getLogger(__name__)
router = APIRouter()
posts = RateLimit(20)


class Keys(BaseModel):
    model_config = ConfigDict(extra="forbid")

    p256dh: str = Field(min_length=1, max_length=200)
    auth: str = Field(min_length=1, max_length=100)


class Subscription(BaseModel):
    """PushSubscription.toJSON() from the browser."""

    endpoint: str = Field(max_length=1000)
    keys: Keys


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subscription: Subscription
    stop_id: str = Field(min_length=1, max_length=64)
    trip_id: str = Field(min_length=1, max_length=64)


@dataclass
class Waiting:
    request: Request
    # Buses that were already close when the passenger asked. The notification is for the next one.
    passed: set[str]
    until: float


waiting: dict[tuple[str, str, str], Waiting] = {}
# Set by the app at start, so this module does not import it.
network: Network | None = None


def enabled() -> bool:
    return bool(PRIVATE_KEY)


def allowed(endpoint: str) -> bool:
    url = urlsplit(endpoint)
    host = url.hostname or ""
    return url.scheme == "https" and (host in PUSH_HOSTS or host.endswith(PUSH_SUFFIXES))


def public_key(private_key: str) -> str:
    """The applicationServerKey the browser subscribes with."""
    point = Vapid02.from_string(private_key).public_key.public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return base64.urlsafe_b64encode(point).rstrip(b"=").decode()


def _close(stop_id: str, trip_id: str) -> list[dict]:
    assert network
    arrivals = network.arrivals([stop_id], 30, trip_id)
    return [a for a in arrivals if a["stops_away"] <= STOPS_AWAY]


@router.get("/api/push/key")
async def key() -> dict[str, str]:
    if not enabled():
        raise HTTPException(404, "web push is off")
    return {"key": public_key(PRIVATE_KEY)}


@router.post("/api/push/subscribe", status_code=204, dependencies=[Depends(posts)])
async def subscribe(body: Request) -> None:
    if not enabled() or not network:
        raise HTTPException(404, "web push is off")
    if not allowed(body.subscription.endpoint):
        raise HTTPException(422, "unknown push service")
    served = network.serving.get(body.stop_id) and any(
        t["trip"] == body.trip_id for t in network.trips(body.stop_id)
    )
    if not served:
        raise HTTPException(404, "that trip does not board at that stop")
    who = (body.subscription.endpoint, body.stop_id, body.trip_id)
    if who not in waiting and len(waiting) >= MAX_REQUESTS:
        raise HTTPException(503, "too many notifications are waiting")
    passed = {a["bus_id"] for a in _close(body.stop_id, body.trip_id)}
    waiting[who] = Waiting(body, passed, time.monotonic() + EXPIRES_S)


def due(now: float | None = None) -> list[tuple[Request, dict]]:
    """Take out every request whose next bus is now close, with that bus. Drops expired ones."""
    now = time.monotonic() if now is None else now
    ready = []
    for who, w in list(waiting.items()):
        bus = next(
            (
                a
                for a in _close(w.request.stop_id, w.request.trip_id)
                if a["bus_id"] not in w.passed
            ),
            None,
        )
        if bus:
            ready.append((w.request, bus))
        if bus or now > w.until:
            del waiting[who]
    return ready


def message(request: Request, bus: dict) -> dict[str, str]:
    stops = bus["stops_away"]
    level = bus["levels"]["bus"].replace("_", " ").capitalize()
    return {
        "title": f"Route {bus['route']} is {stops} stop{'s' if stops != 1 else ''} away",
        "body": f"{bus['direction']}. Bus {bus['bus_id']}: {level}. Simulated data.",
        "url": f"pin.html?stop={quote(request.stop_id)}&trip={quote(request.trip_id)}",
    }


def deliver(ready: list[tuple[Request, dict]]) -> None:
    for request, bus in ready:
        _send(request, bus)


def _send(request: Request, bus: dict) -> None:
    """A failure is logged and the request stays gone."""
    try:
        webpush(
            request.subscription.model_dump(),
            data=json.dumps(message(request, bus)),
            vapid_private_key=PRIVATE_KEY,
            vapid_claims={"sub": SUBJECT},
            ttl=120,
            timeout=10,
        )
    except Exception as e:
        log.warning("push not sent: %s", type(e).__name__)


if __name__ == "__main__":
    vapid = Vapid02()
    vapid.generate_keys()
    number = vapid.private_key.private_numbers().private_value
    print(base64.urlsafe_b64encode(number.to_bytes(32, "big")).rstrip(b"=").decode())
