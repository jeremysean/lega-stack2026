"""Occupancy API: serves simulated BRT readings to the bus stop screen and dashboard.

Run:  uvicorn lega.api:app --reload      (from the lega/ folder)
Env:  LEGA_SPEED  simulated seconds per real second (default 5)
      LEGA_SEED   random seed for a repeatable demo (default 7)
"""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse, StreamingResponse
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

network = load_network(seed=SEED)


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


def _stops_or_404(stop_ids: str) -> list[dict]:
    """One screen covers one or more platforms (door groups), given as comma-separated IDs."""
    try:
        return [network.stop(i) for i in stop_ids.split(",")]
    except KeyError as e:
        raise HTTPException(404, f"unknown stop {e}") from None


def _board(stop_ids: str, trip: str | None = None) -> dict:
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
        # A pinned route shows its next 2 or 3 buses (plan 2.1).
        "arrivals": network.arrivals(ids, 3 if trip else 5, trip),
    }


@app.get("/api/stops")
async def stops() -> list[dict]:
    return network.stops()


@app.get("/api/stops/{stop_ids}/arrivals")
async def arrivals(stop_ids: str, trip: str | None = None) -> dict:
    return _board(stop_ids, trip)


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
    }


@app.get("/api/stops/{stop_ids}/stream")
async def stream(stop_ids: str, trip: str | None = None) -> StreamingResponse:
    """Server-Sent Events: pushes the bus stop screen, or one trip's buses, every 2 s."""
    _board(stop_ids, trip)

    async def events():
        while True:
            yield f"data: {json.dumps(_board(stop_ids, trip))}\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(events(), media_type="text/event-stream")


@app.get("/")
async def index() -> RedirectResponse:
    return RedirectResponse("/halte.html?stop=G00034")


app.mount("/", StaticFiles(directory=WEB), name="web")
