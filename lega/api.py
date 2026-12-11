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
log = logging.getLogger(__name__)


async def _run_sim() -> None:
    last_error = None
    while True:
        await asyncio.sleep(TICK_REAL_S)
        # One failed tick must not stop the simulator: the screens would freeze but look live.
        # Log each new error once, so a repeating one does not fill the log every tick.
        try:
            network.run(SPEED * TICK_REAL_S)
            last_error = None
        except Exception as e:
            if repr(e) != last_error:
                log.exception("simulator tick failed")
            last_error = repr(e)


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


def _board(stop_ids: str) -> dict:
    stops = _stops_or_404(stop_ids)
    return {
        "stop": {
            "id": stop_ids,
            "name": " / ".join(dict.fromkeys(s["name"] for s in stops)),
            "doors": [s["doors"] for s in stops],
        },
        "sim_time_s": round(network.time_s),
        "simulated": True,
        "arrivals": network.arrivals([s["id"] for s in stops]),
    }


@app.get("/api/stops")
async def stops() -> list[dict]:
    return network.stops()


@app.get("/api/stops/{stop_ids}/arrivals")
async def arrivals(stop_ids: str) -> dict:
    return _board(stop_ids)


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
