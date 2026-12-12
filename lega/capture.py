"""Capture worker: a stop event (doors open or doors closed) in, camera frames through the engine, a Reading out.

Run:  python -m lega.capture --minutes 60      (corridor 1 with the real engine, needs engine/data)
      python -m lega.capture --clip bus.mp4 --door-close 12 47.5   (grab from a video clip instead)

Frames stay in memory and are never written to disk. In the simulator a FrameBankSource stands in
for the cabin cameras: it picks a frame showing about as many heads as the camera would see.
"""

from __future__ import annotations

import argparse
import random
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol

from .framebank import FrameBank
from .models import AreaCount, Confidence, Reading
from .registry import SimVehicle
from .sim import CORRIDOR_1, Corridor, StopEvent, load_config

CONFIDENCE: dict[str, Confidence] = {"T3": "high", "T2": "medium"}
SETTLE_S = 8.0  # plan item 3: doors close, then wait 8 s so passengers settle before the grab


class FrameSource(Protocol):
    def grab(self, expected_heads: int) -> bytes:
        """One JPEG frame. A real camera ignores expected_heads. A stand-in source uses it."""


class FrameBankSource:
    def __init__(self, bank: FrameBank, rng: random.Random):
        self.bank = bank
        self.rng = rng

    def grab(self, expected_heads: int) -> bytes:
        return self.bank.read(self.bank.pick(expected_heads, self.rng))


class ClipSource:
    """One camera played from a video clip. Each grab takes the frame SETTLE_S after the next door close."""

    def __init__(self, path: Path, door_close_s: list[float]):
        import cv2

        video = cv2.VideoCapture(str(path))
        if not video.isOpened():
            raise FileNotFoundError(f"cannot open video {path}")
        length_s = video.get(cv2.CAP_PROP_FRAME_COUNT) / video.get(cv2.CAP_PROP_FPS)
        self.frames: list[bytes] = []
        for t in door_close_s:
            at = t + SETTLE_S
            if at > length_s:
                raise ValueError(
                    f"door close at {t} s + {SETTLE_S} s settle is past the clip end ({length_s:.1f} s)"
                )
            video.set(cv2.CAP_PROP_POS_MSEC, at * 1000)
            ok, image = video.read()
            if not ok:
                raise ValueError(f"cannot read {path} at {at} s")
            self.frames.append(cv2.imencode(".jpg", image)[1].tobytes())
        video.release()
        self.next = 0

    def grab(self, expected_heads: int) -> bytes:
        frame = self.frames[self.next % len(self.frames)]
        self.next += 1
        return frame


class CaptureWorker:
    def __init__(
        self,
        frames: FrameSource,
        count_heads: Callable[[bytes], int],
        model_version: str,
        start: datetime,
    ):
        self.frames = frames
        self.count_heads = count_heads
        self.model_version = model_version
        self.start = start

    def _estimate(self, passengers: int, views: int, v: SimVehicle) -> int:
        """Passengers in one scope, estimated from `views` frames that each show part of it."""
        base, extra = divmod(round(passengers * v.visibility), views)
        heads = sum(self.count_heads(self.frames.grab(base + (i < extra))) for i in range(views))
        return round(heads / v.visibility)

    def capture(self, d: StopEvent) -> Reading:
        v = d.vehicle
        if v.tier != "T2" and v.tier != "T3":
            raise ValueError(f"{v.vehicle_id}: tier {v.tier} has no camera reading")
        areas: tuple[AreaCount, ...] = ()
        if v.tier == "T3":
            # The layout profile assigns each camera to an area. Cameras split by floor share.
            women_views = max(1, round(v.cameras * v.women_cap / v.capacity))
            women = self._estimate(d.women, women_views, v)
            mixed = self._estimate(d.mixed, max(1, v.cameras - women_views), v)
            areas = (
                AreaCount(
                    area="women",
                    passengers=women,
                    load_factor=round(women / v.women_cap, 2),
                    level=v.level(women / v.women_cap),
                ),
                AreaCount(
                    area="mixed",
                    passengers=mixed,
                    load_factor=round(mixed / v.mixed_cap, 2),
                    level=v.level(mixed / v.mixed_cap),
                ),
            )
            passengers = women + mixed
        else:
            passengers = self._estimate(d.women + d.mixed, v.cameras, v)
        return Reading(
            vehicle_id=v.vehicle_id,
            trip_id=d.trip_id,
            trip_started_at=self.start + timedelta(seconds=d.trip_started_s),
            stop_id=d.stop_id,
            stop_sequence=d.stop_sequence,
            phase=d.phase,
            passengers=passengers,
            load_factor=round(passengers / v.capacity, 2),
            level=v.level(passengers / v.capacity),
            areas=areas,
            tier=v.tier,
            confidence=CONFIDENCE[v.tier],
            model_version=self.model_version,
            profile_version=Path(v.profile).stem if v.tier == "T3" and v.profile else None,
            measured_at=self.start + timedelta(seconds=d.time_s),
            simulated=True,
        )


def engine_counter() -> tuple[Callable[[bytes], int], str]:
    """The champion head detector as a counter of JPEG bytes, and its model version."""
    import cv2
    import numpy as np
    from lega_engine.detect import HeadDetector
    from lega_engine.weights import sha256

    detector = HeadDetector()

    def count(jpeg: bytes) -> int:
        image = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("frame is not a decodable image")
        return len(detector.detect(image))

    return count, f"{detector.weights.name}@{sha256(detector.weights)[:8]}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--minutes", type=float, default=60, help="simulated minutes to run")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument(
        "--clip", type=Path, help="video clip to grab from instead of the frame bank"
    )
    parser.add_argument(
        "--door-close",
        type=float,
        nargs="+",
        default=[0.0],
        help="seconds into the clip where doors close",
    )
    args = parser.parse_args()

    count, version = engine_counter()
    rng = random.Random(args.seed)
    frames = (
        ClipSource(args.clip, args.door_close)
        if args.clip
        else FrameBankSource(FrameBank.load(), rng)
    )
    worker = CaptureWorker(frames, count, version, datetime.now(timezone.utc))
    pairs: Counter[tuple[str, str, str]] = Counter()

    def on_stop(d: StopEvent) -> None:
        truth = d.vehicle.level((d.women + d.mixed) / d.vehicle.capacity)
        reading = worker.capture(d)
        pairs[(reading.tier, truth, reading.level)] += 1

    corridor = Corridor(
        load_config(CORRIDOR_1), seed=args.seed, on_arrival=[on_stop], on_departure=[on_stop]
    )
    corridor.run(args.minutes * 60)
    total = sum(pairs.values())
    same = sum(n for (_, truth, level), n in pairs.items() if truth == level)
    print(f"{total} readings from {version}. Engine level equals simulated level in {same}.")
    for (tier, truth, level), n in sorted(pairs.items()):
        print(f"  {tier}  simulated {truth:<16} engine {level:<16} {n}")


if __name__ == "__main__":
    main()
