"""Occupancy API: serves simulated BRT readings to the bus stop screen and dashboard.

Run:  uvicorn lega.api:app --reload      (from the lega/ folder)
Env:  LEGA_SPEED  simulated seconds per real second (default 5)
      LEGA_SEED   random seed for a repeatable demo (default 7)
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    Response,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import feedback
from .models import Levels
from .security import RateLimit, SecurityHeaders
from .sim import load_network

WEB = Path(__file__).resolve().parent.parent / "web"
LEVELS = Levels.model_validate_json(
    (Path(__file__).resolve().parent.parent / "data" / "levels.json").read_text(encoding="utf-8")
)
SPEED = float(os.getenv("LEGA_SPEED", "5"))
SEED = int(os.getenv("LEGA_SEED", "7"))
# Fill every route with buses before the first request. The longest BRT trip, 7F-L03, takes
# about 4.6 h in the simulator.
WARMUP_S = 5 * 3600
TICK_REAL_S = 0.5
# No good tick for this long and the simulator counts as stalled.
STALE_S = 10.0

network = load_network(seed=SEED)
log = logging.getLogger(__name__)


@dataclass
class SimHealth:
    """When the simulator last ticked cleanly, so a stalled one shows on screens and /api/health."""

    last_ok: float | None = None  # time.monotonic() of the last good tick, None before warm-up ends
    last_error: str | None = None
    failed_ticks: int = 0

    def ok(self, now: float) -> None:
        self.last_ok, self.last_error = now, None

    def failed(self, error: Exception) -> bool:
        """Record a failed tick. True when the error differs from the previous one."""
        new = repr(error) != self.last_error
        self.last_error = repr(error)
        self.failed_ticks += 1
        return new

    def report(self, now: float) -> dict:
        ago = None if self.last_ok is None else now - self.last_ok
        return {
            "ok": ago is not None and ago <= STALE_S,
            "last_ok_ago_s": None if ago is None else round(ago, 1),
            "failed_ticks": self.failed_ticks,
            "last_error": self.last_error,
        }


health = SimHealth()


async def _run_sim() -> None:
    while True:
        await asyncio.sleep(TICK_REAL_S)
        # One failed tick must not stop the simulator. The error is logged once until it changes,
        # and /api/health and the screens show the simulator as stalled after STALE_S.
        try:
            network.run(SPEED * TICK_REAL_S)
            health.ok(time.monotonic())
        except Exception as e:
            if health.failed(e):
                log.exception("simulator tick failed")


def _sim_ok() -> bool:
    return health.report(time.monotonic())["ok"]


@asynccontextmanager
async def lifespan(_: FastAPI):
    await asyncio.to_thread(network.run, WARMUP_S)
    health.ok(time.monotonic())
    task = asyncio.create_task(_run_sim())
    yield
    task.cancel()


app = FastAPI(title="Lega occupancy API (simulated data)", lifespan=lifespan)
# Other sites may read the public API only from these origins, comma-separated. Empty: none.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o for o in os.getenv("LEGA_CORS_ORIGINS", "").split(",") if o],
    allow_methods=["GET"],
)
app.add_middleware(SecurityHeaders)
app.include_router(feedback.router)
# A dropped stream reconnects about every 3 s (20 a minute), and judges at the venue share one
# IP, so 60 a minute only stops a client that opens streams in a loop.
sse_connects = RateLimit(60)
# Buses per board. A whole bus stop such as Rasuna Said has 10 directions, so the passenger view
# asks for up to 30 to show each direction's next buses.
LIMIT = Query(5, ge=1, le=30)
NOT_FOUND_PAGE = (WEB / "404.html").read_text(encoding="utf-8")


@app.exception_handler(StarletteHTTPException)
async def not_found_page(request: Request, exc: StarletteHTTPException) -> Response:
    """A missing page gets the 404 page. The API keeps its JSON errors."""
    if exc.status_code == 404 and not request.url.path.startswith("/api/"):
        return HTMLResponse(NOT_FOUND_PAGE, status_code=404)
    return await http_exception_handler(request, exc)


def _stops_or_404(stop_ids: str) -> list[dict]:
    """One screen covers one or more platforms (door groups), given as comma-separated IDs."""
    try:
        return [network.stop(i) for i in stop_ids.split(",")]
    except KeyError as e:
        raise HTTPException(404, f"unknown stop {e}") from None


def _board(stop_ids: str, trip: str | None, limit: int) -> dict:
    stops = _stops_or_404(stop_ids)
    ids = [s["id"] for s in stops]
    if trip is not None and not any(t["trip"] == trip for i in ids for t in network.trips(i)):
        raise HTTPException(404, f"trip '{trip}' does not board at {stop_ids}")
    return {
        "stop": {
            "id": stop_ids,
            "name": " / ".join(dict.fromkeys(s["name"] for s in stops)),
            "doors": [s["doors"] for s in stops],
        },
        "sim_time_s": round(network.time_s),
        "simulated": True,
        "sim_ok": _sim_ok(),
        "arrivals": network.arrivals(ids, limit, trip),
    }


@app.get("/api/stops")
async def stops() -> list[dict]:
    return network.stops()


@app.get("/api/stops/{stop_ids}/arrivals")
async def arrivals(stop_ids: str, trip: str | None = None, limit: int = LIMIT) -> dict:
    return _board(stop_ids, trip, limit)


@app.get("/api/stops/{stop_ids}/trips")
async def stop_trips(stop_ids: str) -> list[dict]:
    return [t for s in _stops_or_404(stop_ids) for t in network.trips(s["id"])]


@app.get("/api/routes")
async def routes() -> list[dict]:
    return [
        {
            "trip": c.cfg["source"]["trip_id"],
            "route": c.cfg["route"],
            "name": c.cfg["name"],
            "direction": c.cfg["direction"],
        }
        for c in network.corridors
    ]


@app.get("/api/levels")
async def levels() -> Levels:
    return LEVELS


@app.get("/api/fleet")
async def fleet(trip: str = Query("1-R07", description="GTFS trip of the corridor")) -> dict:
    try:
        corridor = network.corridor(trip)
    except KeyError:
        raise HTTPException(404, f"unknown trip '{trip}'") from None
    return {
        "trip": trip,
        "route": corridor.cfg["route"],
        "name": corridor.cfg["name"],
        "direction": corridor.cfg["direction"],
        "stops": [s["name"] for s in corridor.stops],
        "buses": corridor.fleet(),
        "simulated": True,
        "sim_ok": _sim_ok(),
    }


@app.get("/api/health")
async def health_check() -> JSONResponse:
    """200 while the simulator ticks, 503 once it has had no good tick for STALE_S seconds."""
    report = health.report(time.monotonic())
    return JSONResponse(report, status_code=200 if report["ok"] else 503)


@app.get("/api/stops/{stop_ids}/stream")
async def stream(
    stop_ids: str,
    trip: str | None = None,
    limit: int = LIMIT,
    _: None = Depends(sse_connects),
) -> StreamingResponse:
    """Server-Sent Events: pushes the bus stop screen, or one trip's buses, every 2 s."""
    _board(stop_ids, trip, limit)

    async def events():
        while True:
            yield f"data: {json.dumps(_board(stop_ids, trip, limit))}\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(events(), media_type="text/event-stream")


@app.get("/")
async def index() -> RedirectResponse:
    return RedirectResponse("/halte.html?stop=G00034")


app.mount("/", StaticFiles(directory=WEB), name="web")
