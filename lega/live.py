"""Runs the capture worker beside the live simulator (#4).

The simulator only queues departures, so a slow engine never holds up a tick. One thread works
through the queue, which keeps the newest departure per bus: when the engine falls behind, a bus
skips a stop instead of every screen falling further behind. The simulator collects finished
readings with take() on its own tick, so bus state is only ever changed from one thread.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict, deque

from .capture import CaptureWorker
from .models import Reading
from .sim import Departure

log = logging.getLogger(__name__)
# Capture times kept for the p95 in stats().
RECENT = 200


class LiveCapture:
    def __init__(self, worker: CaptureWorker):
        self.worker = worker
        self._jobs: OrderedDict[str, tuple[Departure, float]] = OrderedDict()
        self._ready = threading.Condition()
        self._readings: deque[Reading] = deque()
        self._seconds: deque[float] = deque(maxlen=RECENT)
        self.done = 0
        self.dropped = 0
        self.failed = 0
        self.last_error: str | None = None
        self.last_failed = False

    def submit(self, d: Departure) -> None:
        with self._ready:
            queued = self._jobs.get(d.vehicle.vehicle_id)
            if queued is not None:
                self.dropped += 1
            # A newer departure replaces the old one in place, so a bus that departs often keeps
            # its turn and its waiting time instead of going back to the end of the queue.
            self._jobs[d.vehicle.vehicle_id] = (d, queued[1] if queued else time.monotonic())
            self._ready.notify()

    def work_once(self, timeout: float | None = None) -> bool:
        """Capture the bus that has waited longest. False if nothing arrived within timeout."""
        with self._ready:
            if not self._ready.wait_for(lambda: self._jobs, timeout):
                return False
            _, (d, _) = self._jobs.popitem(last=False)
        started = time.monotonic()
        # One bad frame or engine error must not stop the thread. It is logged once until it
        # changes and counted in stats().
        try:
            reading = self.worker.capture(d)
        except Exception as e:
            self.failed += 1
            self.last_failed = True
            if repr(e) != self.last_error:
                log.exception("capture failed for %s", d.vehicle.vehicle_id)
            self.last_error = repr(e)
            return True
        self.last_failed = False
        self._seconds.append(time.monotonic() - started)
        self._readings.append(reading)
        self.done += 1
        return True

    def start(self) -> None:
        threading.Thread(target=self._run, name="lega-capture", daemon=True).start()

    def _run(self) -> None:
        while True:
            self.work_once()

    def take(self) -> Reading | None:
        return self._readings.popleft() if self._readings else None

    def stats(self, now: float) -> dict:
        with self._ready:
            queued = len(self._jobs)
            oldest = next(iter(self._jobs.values()), None)
        seconds = sorted(self._seconds)
        return {
            "ok": not self.last_failed,
            "queued": queued,
            "queue_lag_s": round(now - oldest[1], 1) if oldest else 0.0,
            "capture_p95_s": round(seconds[int(0.95 * (len(seconds) - 1))], 2) if seconds else None,
            "readings": self.done,
            "skipped": self.dropped,
            "failed": self.failed,
            "last_error": self.last_error,
            "model_version": self.worker.model_version,
        }
