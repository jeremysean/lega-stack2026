"""Occupancy API: serves simulated route 1 readings to the halte display and dashboard.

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

from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .models import Levels
from .sim import Corridor, load_config

WEB = Path(__file__).resolve().parent.parent / "web"
LEVELS = Levels.model_validate_json(
    (Path(__file__).resolve().parent.parent / "data" / "levels.json").read_text(encoding="utf-8")
)
SPEED = float(os.getenv("LEGA_SPEED", "5"))
SEED = int(os.getenv("LEGA_SEED", "7"))
WARMUP_S = 1800  # fill the corridor with buses before the first request
TICK_REAL_S = 0.5

corridor = Corridor(load_config(), seed=SEED)


async def _run_sim() -> None:
    corridor.run(WARMUP_S)
    while True:
        await asyncio.sleep(TICK_REAL_S)
        corridor.run(SPEED * TICK_REAL_S)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(_run_sim())
    yield
    task.cancel()


app = FastAPI(title="Lega occupancy API (simulated data)", lifespan=lifespan)


def _stop_or_404(stop_id: str) -> dict:
    try:
        return corridor.stops[corridor.stop_index(stop_id)]
    except KeyError:
        raise HTTPException(404, f"unknown stop '{stop_id}'") from None


def _board(stop_id: str) -> dict:
    stop = _stop_or_404(stop_id)
    return {
        "stop": {"id": stop["id"], "name": stop["name"]},
        "route": corridor.cfg["route"],
        "direction": corridor.cfg["direction"],
        "sim_time_s": round(corridor.time_s),
        "simulated": True,
        "arrivals": corridor.arrivals(stop_id),
    }


@app.get("/api/stops")
async def stops() -> list[dict]:
    return [{"id": s["id"], "name": s["name"]} for s in corridor.stops]


@app.get("/api/stops/{stop_id}/arrivals")
async def arrivals(stop_id: str) -> dict:
    return _board(stop_id)


@app.get("/api/levels")
async def levels() -> Levels:
    return LEVELS


@app.get("/api/fleet")
async def fleet() -> dict:
    return {
        "stops": [s["name"] for s in corridor.stops],
        "buses": corridor.fleet(),
        "simulated": True,
    }


@app.get("/api/stops/{stop_id}/stream")
async def stream(stop_id: str) -> StreamingResponse:
    """Server-Sent Events: pushes the halte board every 2 s."""
    _stop_or_404(stop_id)

    async def events():
        while True:
            yield f"data: {json.dumps(_board(stop_id))}\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(events(), media_type="text/event-stream")


@app.get("/")
async def index() -> RedirectResponse:
    return RedirectResponse("/halte.html?stop=bundaran-hi")


app.mount("/", StaticFiles(directory=WEB), name="web")
