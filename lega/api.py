"""Occupancy API: serves simulated BRT readings to the bus stop screen and dashboard.

Run:  uvicorn lega.api:app --reload      (from the lega/ folder)
Env:  LEGA_SPEED           simulated seconds per real second (default 5)
      LEGA_SEED            random seed for a repeatable demo (default 7)
      LEGA_OPERATOR_TOKEN  bearer token for the operator routes. Unset, they refuse every request.
      LEGA_DB              path of a SQLite file that keeps the readings. Unset, nothing is stored.
      LEGA_VAPID_PRIVATE_KEY  turns web push on. `python -m lega.push` prints a new key.
      LEGA_ENGINE          1 runs the head detector on frame bank frames for corridor 1 (needs
                           engine/ and engine/data). Unset, every reading is simulator truth.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import random
import secrets
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import http_exception_handler
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import feedback, gtfsrt, push
from .capture import CaptureWorker, FrameBankSource, TruthReader, engine_counter
from .framebank import FrameBank
from .live import LiveCapture
from .models import Levels, Reading
from .security import RateLimit, SecurityHeaders
from .sim import DATA, StopEvent, load_network
from .store import Store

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
OPERATOR_TOKEN = os.getenv("LEGA_OPERATOR_TOKEN", "")
# Simulated second 0, set so the clock reads about now when the warm-up ends. The capture worker
# (#4) uses it too, so Reading.measured_at and the board's generated_at share one clock. That clock
# runs at LEGA_SPEED and drifts ahead of real time: clients compare generated_at with measured_at,
# never with their own clock.
SIM_EPOCH = datetime.now(timezone.utc) - timedelta(seconds=WARMUP_S)
# No good tick for this long and the simulator counts as stalled.
STALE_S = 10.0
ENGINE = os.getenv("LEGA_ENGINE") == "1"
# Corridor 1 both ways, the demo story. A laptop CPU reads about 25 frames/s (LOAD_TEST.md), and
# every BRT route would need about 100.
ENGINE_TRIPS = ("1-R07", "1-R08")
DB_PATH = os.getenv("LEGA_DB", "")

network = load_network(seed=SEED)


def _load_screens() -> list[dict]:
    """Physical displays that cover several platforms. A platform the network lacks fails at start."""
    screens = json.loads((DATA / "screens.json").read_text(encoding="utf-8"))["screens"]
    for screen in screens:
        for stop_id in screen["stops"]:
            network.stop(stop_id)
    return screens


SCREENS = _load_screens()
log = logging.getLogger(__name__)
# The norm for a GTFS-Realtime feed (plan 2.3).
GTFS_RT_S = 15
gtfs_feed: tuple[float, bytes] = (float("-inf"), b"")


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
            "stale_after_s": STALE_S,
            "failed_ticks": self.failed_ticks,
            "last_error": self.last_error,
        }


health = SimHealth()
live: LiveCapture | None = None
store: Store | None = None
truth = TruthReader(SIM_EPOCH)
# Stop events of the corridors without the engine, waiting to be stored.
stop_events: list[StopEvent] = []


def _start_engine() -> LiveCapture:
    count, version = engine_counter()
    frames = FrameBankSource(FrameBank.load(), random.Random(SEED))
    capture = LiveCapture(CaptureWorker(frames, count, version, SIM_EPOCH))
    for trip in ENGINE_TRIPS:
        corridor = network.corridor(trip)
        corridor.engine = True
        corridor.on_arrival.append(capture.submit)
        corridor.on_departure.append(capture.submit)
    capture.start()
    return capture


# One JSON line per operator request, granted or refused (plan 3.10). Stderr, which `docker logs` keeps.
access_log = logging.getLogger("lega.access")
access_log.setLevel(logging.INFO)
access_log.addHandler(logging.StreamHandler())
access_log.propagate = False


def _save(events: list[StopEvent], captured: list[Reading]) -> None:
    assert store
    # Only a T2 or T3 bus has a camera reading to store.
    simulated = [truth.capture(e) for e in events if e.vehicle.tier in ("T2", "T3")]
    store.save(simulated + captured)


async def _run_sim() -> None:
    store_error = None
    while True:
        await asyncio.sleep(TICK_REAL_S)
        captured: list[Reading] = []
        # One failed tick must not stop the simulator. The error is logged once until it changes,
        # and /api/health and the screens show the simulator as stalled after STALE_S.
        try:
            network.run(SPEED * TICK_REAL_S)
            # One at a time, so a reading that fails to apply does not lose the ones after it.
            while live and (reading := live.take()):
                network.apply(reading, SIM_EPOCH)
                captured.append(reading)
            health.ok(time.monotonic())
        except Exception as e:
            if health.failed(e):
                log.exception("simulator tick failed")
        if store:
            events = stop_events.copy()
            stop_events.clear()
            # The disk must never stop the simulator. The error is logged once until it changes.
            try:
                await asyncio.to_thread(_save, events, captured)
                store_error = None
            except Exception as e:
                if repr(e) != store_error:
                    log.exception("readings were not stored")
                store_error = repr(e)


async def _run_push() -> None:
    """Its own task, so a slow push service never holds up the simulator."""
    while True:
        await asyncio.sleep(2)
        try:
            if ready := push.due():
                await asyncio.to_thread(push.deliver, ready)
        except Exception:
            log.exception("web push failed")


def _sim_ok() -> bool:
    return health.report(time.monotonic())["ok"]


@asynccontextmanager
async def lifespan(_: FastAPI):
    global live, store
    await asyncio.to_thread(network.run, WARMUP_S)
    # Attached after the warm-up, which would otherwise queue 5 h of departures.
    if ENGINE:
        live = await asyncio.to_thread(_start_engine)
    if DB_PATH:
        store = Store(DB_PATH)
        # An engine corridor stores what the engine reads instead, taken from live above.
        for corridor in network.corridors:
            if not corridor.engine:
                corridor.on_arrival.append(stop_events.append)
                corridor.on_departure.append(stop_events.append)
    health.ok(time.monotonic())
    tasks = [asyncio.create_task(_run_sim())]
    if push.enabled():
        tasks.append(asyncio.create_task(_run_push()))
    yield
    for task in tasks:
        task.cancel()


app = FastAPI(title="Lega occupancy API (simulated data)", lifespan=lifespan)
bearer = HTTPBearer(auto_error=False)


def operator(
    request: Request, cred: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> None:
    granted = (
        bool(OPERATOR_TOKEN)
        and cred is not None
        and secrets.compare_digest(cred.credentials.encode(), OPERATOR_TOKEN.encode())
    )
    access_log.info(
        json.dumps(
            {
                "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "role": "operator",
                "granted": granted,
                "method": request.method,
                "path": request.url.path,
                "query": request.url.query,
                "client": request.client.host if request.client else None,
            }
        )
    )
    if not granted:
        raise HTTPException(401, "operator token required", headers={"WWW-Authenticate": "Bearer"})


def _cached(request: Request, data: Any) -> Response:
    """Every passenger at one bus stop gets the same answer, so a proxy or browser may reuse it for 5 s."""
    body = json.dumps(jsonable_encoder(data), separators=(",", ":")).encode()
    etag = f'"{hashlib.sha256(body).hexdigest()[:16]}"'
    headers = {"Cache-Control": "public, max-age=5", "ETag": etag}
    if request.headers.get("if-none-match", "").removeprefix("W/") == etag:
        return Response(status_code=304, headers=headers)
    return Response(body, media_type="application/json", headers=headers)


# Other sites may read the public API only from these origins, comma-separated. Empty: none.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o for o in os.getenv("LEGA_CORS_ORIGINS", "").split(",") if o],
    allow_methods=["GET"],
)
app.add_middleware(SecurityHeaders)
app.include_router(feedback.router)
app.include_router(push.router)
push.network = network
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
        "generated_at": (SIM_EPOCH + timedelta(seconds=network.time_s)).isoformat(),
        "simulated": True,
        "sim_ok": _sim_ok(),
        "arrivals": network.arrivals(ids, limit, trip),
    }


@app.get("/api/stops")
async def stops(request: Request) -> Response:
    return _cached(request, network.stops())


@app.get("/api/screens")
async def screens(request: Request) -> Response:
    return _cached(request, SCREENS)


@app.get("/api/stops/{stop_ids}/arrivals")
async def arrivals(
    stop_ids: str, request: Request, trip: str | None = None, limit: int = LIMIT
) -> Response:
    return _cached(request, _board(stop_ids, trip, limit))


@app.get("/api/stops/{stop_ids}/trips")
async def stop_trips(stop_ids: str, request: Request) -> Response:
    return _cached(request, [t for s in _stops_or_404(stop_ids) for t in network.trips(s["id"])])


@app.get("/api/routes")
async def routes(request: Request) -> Response:
    return _cached(
        request,
        [
            {
                "trip": c.cfg["source"]["trip_id"],
                "route": c.cfg["route"],
                "name": c.cfg["name"],
                "direction": c.cfg["direction"],
                "stops": [{k: s[k] for k in ("id", "name", "lat", "lon")} for s in c.stops],
            }
            for c in network.corridors
        ],
    )


def _route_buses(trip: str) -> dict:
    try:
        corridor = network.corridor(trip)
    except KeyError:
        raise HTTPException(404, f"unknown trip '{trip}'") from None
    return {"trip": trip, "buses": corridor.live_buses(), "simulated": True, "sim_ok": _sim_ok()}


@app.get("/api/routes/{trip}/buses")
async def route_buses(trip: str, request: Request) -> Response:
    return _cached(request, _route_buses(trip))


@app.get("/api/routes/{trip}/stream")
async def route_stream(trip: str, _: None = Depends(sse_connects)) -> StreamingResponse:
    """Server-Sent Events: pushes every bus of one trip with its levels, every 2 s."""
    _route_buses(trip)

    async def events():
        while True:
            yield f"data: {json.dumps(_route_buses(trip))}\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(events(), media_type="text/event-stream")


@app.get("/gtfs-rt/vehicle-positions.pb")
async def gtfs_rt_vehicle_positions() -> Response:
    """The feed TJ's own backend would pull (plan 2.3). Public, like the levels on the screens."""
    global gtfs_feed
    # Built at most every GTFS_RT_S, so many requests cost no more than one.
    built, body = gtfs_feed
    if time.monotonic() - built >= GTFS_RT_S:
        body = gtfsrt.feed(network, int(time.time()))
        gtfs_feed = time.monotonic(), body
    headers = {"Cache-Control": f"public, max-age={GTFS_RT_S}"}
    return Response(body, media_type="application/x-protobuf", headers=headers)


@app.get("/api/levels", response_model=Levels)
async def levels(request: Request) -> Response:
    return _cached(request, LEVELS)


@app.get("/api/fleet", dependencies=[Depends(operator)])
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


@app.get("/api/network", dependencies=[Depends(operator)])
async def network_overview() -> dict:
    """Every corridor's buses at once, for the operator monitor's all-routes view."""
    keep = ("bus_id", "position", "level", "tier", "bus_type")
    return {
        "corridors": [
            {
                "trip": c.cfg["source"]["trip_id"],
                "route": c.cfg["route"],
                "direction": c.cfg["direction"],
                "buses": [
                    {k: b[k] for k in keep} | {"bunching_alert": b.get("bunching_alert", False)}
                    for b in c.fleet()
                ],
            }
            for c in network.corridors
        ],
        "simulated": True,
        "sim_ok": _sim_ok(),
    }


@app.get("/api/vehicles/{vehicle_id}", dependencies=[Depends(operator)])
async def vehicle(vehicle_id: str) -> dict:
    for c in network.corridors:
        for bus in c.buses:
            if bus.bus_id != vehicle_id:
                continue
            r = bus.reading
            return {
                "vehicle_id": bus.bus_id,
                "bus_type": bus.vehicle.bus_type,
                "tier": bus.vehicle.tier,
                "trip": c.cfg["source"]["trip_id"],
                "route": c.cfg["route"],
                "direction": c.cfg["direction"],
                "state": bus.state,
                "stop": c.stops[bus.stop_index]["name"],
                "position": bus.stop_index + (0.5 if bus.state == "travel" else 0.0),
                "riders": {"women": bus.women, "mixed": bus.mixed},
                "reading": r
                and {
                    "measured_at_stop": c.stops[r.stop_index]["name"],
                    "measured_ago_s": round(c.time_s - r.time_s),
                    "levels": r.levels,
                    "load_factor": r.load_factor,
                },
                "simulated": True,
            }
    raise HTTPException(404, f"unknown vehicle '{vehicle_id}'")


@app.get("/api/health")
async def health_check() -> JSONResponse:
    """200 while the simulator ticks, 503 once it has had no good tick for STALE_S seconds."""
    now = time.monotonic()
    engine = live.stats(now) if live else None
    report = health.report(now) | {"engine": engine}
    # A failing engine leaves its buses off every screen, so it counts as down too.
    report["ok"] = report["ok"] and (engine is None or engine["ok"])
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
async def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/", StaticFiles(directory=WEB), name="web")
