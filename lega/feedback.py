"""'Was this right?' answers from the passenger view (plan 8.2, lega-feedback)."""

import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from .models import Level
from .security import RateLimit

# TODO(takeshi): store answers in SQLite once #31 has a feedback table. Until then each answer is
# one JSON line on stderr, which `docker logs` keeps, and the tally lives in memory.
log = logging.getLogger("lega.feedback")
log.setLevel(logging.INFO)
log.addHandler(logging.StreamHandler())
log.propagate = False

router = APIRouter()
tally = {"right": 0, "wrong": 0}
# Judges at the venue share one IP, so the limit only stops a client that posts in a loop.
posts = RateLimit(20)


class Feedback(BaseModel):
    """A passenger's answer to "Was this right?" for the level shown for one bus."""

    model_config = ConfigDict(extra="forbid")

    vehicle_id: str = Field(min_length=1, max_length=64)
    stop_id: str = Field(min_length=1, max_length=64)
    level: Level
    right: bool


@router.post("/api/feedback", status_code=204, dependencies=[Depends(posts)])
async def post_feedback(answer: Feedback) -> None:
    tally["right" if answer.right else "wrong"] += 1
    time = datetime.now(timezone.utc).isoformat(timespec="seconds")
    log.info(json.dumps({"time": time, **answer.model_dump()}))


@router.get("/api/feedback")
async def feedback_tally() -> dict[str, int]:
    return tally
