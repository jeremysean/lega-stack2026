"""Occupancy API: serves simulated BRT readings to the bus stop screen and dashboard.

Run:  uvicorn lega.api:app --reload      (from the lega/ folder)
Env:  LEGA_SPEED           simulated seconds per real second (default 5)
      LEGA_SEED            random seed for a repeatable demo (default 7)
      LEGA_OPERATOR_TOKEN  bearer token for the operator routes. Unset, they refuse every request.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles

from .models import Levels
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
OPERATOR_TOKEN = os.getenv("LEGA_OPERATOR_TOKEN", "")
# Simulated second 0, set so the clock reads about now when the warm-up ends. The capture worker
# (#4) uses it too, so Reading.measured_at and the board's generated_at share one clock.
SIM_EPOCH = datetime.now(timezone.utc) - timedelta(seconds=WARMUP_S)

network = load_network(seed=SEED)

# One JSON line per operator request, granted or refused (plan 3.10). Stdout, so `docker logs` keeps it.
access_log = logging.getLogger("lega.access")
access_log.setLevel(logging.INFO)
access_log.addHandler(logging.StreamHandler())
access_log.propagate = False


async def _run_sim() -> None:
    while True:
        await asyncio.sleep(TICK_REAL_S)
        network.run(SPEED * TICK_REAL_S)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await asyncio.to_thread(network.run, WARMUP_S)
    task = asyncio.create_task(_run_sim())
    yield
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
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(body, media_type="application/json", headers=headers)


def _stops_or_404(stop_ids: str) -> list[dict]:
    """One screen covers one or more platforms (door groups), given as comma-separated IDs."""
    try:
        return [network.stop(i) for i in stop_ids.split(",")]
    except KeyError as e:
        raise HTTPException(404, f"unknown stop {e}") from None


def _board(stop_ids: str) -> dict:
    stops = _stops_or_404(stop_ids)
    return {
        "stop": {
            "id": stop_ids,
            "name": " / ".join(dict.fromkeys(s["name"] for s in stops)),
            "doors": [s["doors"] for s in stops],
        },
        "sim_time_s": round(network.time_s),
        "generated_at": (SIM_EPOCH + timedelta(seconds=network.time_s)).isoformat(),
        "simulated": True,
        "arrivals": network.arrivals([s["id"] for s in stops]),
    }


@app.get("/api/stops")
async def stops(request: Request) -> Response:
    return _cached(request, network.stops())


@app.get("/api/stops/{stop_ids}/arrivals")
async def arrivals(stop_ids: str, request: Request) -> Response:
    return _cached(request, _board(stop_ids))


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
            }
            for c in network.corridors
        ],
    )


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


@app.get("/api/stops/{stop_ids}/stream")
async def stream(stop_ids: str) -> StreamingResponse:
    """Server-Sent Events: pushes the bus stop screen every 2 s."""
    _stops_or_404(stop_ids)

    async def events():
        while True:
            yield f"data: {json.dumps(_board(stop_ids))}\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(events(), media_type="text/event-stream")


@app.get("/")
async def index() -> RedirectResponse:
    return RedirectResponse("/halte.html?stop=G00034")


app.mount("/", StaticFiles(directory=WEB), name="web")
