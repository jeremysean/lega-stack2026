import time
from datetime import datetime, timezone

from lega.capture import CaptureWorker
from lega.live import LiveCapture
from lega.models import Phase
from lega.registry import default_registry
from lega.sim import CORRIDOR_1, Corridor, StopEvent, load_config

START = datetime(2026, 12, 14, 7, 0, tzinfo=timezone.utc)


class Source:
    def grab(self, expected_heads: int) -> bytes:
        return str(expected_heads).encode()


def live(count=lambda b: 0) -> LiveCapture:
    return LiveCapture(CaptureWorker(Source(), count, "fake@0", START))


def departure(
    stop_sequence: int, vehicle_id: str = "1-R07-001", phase: Phase = "departure"
) -> StopEvent:
    return StopEvent(
        phase=phase,
        vehicle=default_registry().vehicle(vehicle_id, "mb_oh1626"),
        trip_id="1-R07",
        stop_id="G00027",
        stop_sequence=stop_sequence,
        women=30,
        mixed=50,
        trip_started_s=0,
        time_s=600 + stop_sequence,
    )


def engine_corridor(capture: LiveCapture) -> Corridor:
    corridor = Corridor(
        load_config(CORRIDOR_1),
        seed=3,
        on_arrival=[capture.submit],
        on_departure=[capture.submit],
    )
    corridor.engine = True
    return corridor


def test_departure_in_reading_on_the_screen_no_file_written(no_file_writes):
    # The engine sees nobody, so every reading it shows is SEATS_AVAILABLE whatever the truth.
    capture = live()
    corridor = engine_corridor(capture)
    shown = []
    for _ in range(3600):
        corridor.run(1)
        while capture.work_once(timeout=0):
            pass
        while r := capture.take():
            corridor.apply(r, (r.measured_at - START).total_seconds())
        shown += corridor.arrivals(corridor.stops[-2]["id"], limit=10)
    assert capture.done > 50 and capture.failed == 0
    assert shown
    for a in shown:
        assert a["model_version"] == "fake@0"
        assert set(a["levels"].values()) == {"SEATS_AVAILABLE"}
        assert a["simulated"] is True


def test_without_the_engine_the_simulator_reading_shows_at_once():
    corridor = Corridor(load_config(CORRIDOR_1), seed=3)
    corridor.run(1800)
    readings = [b.reading for b in corridor.buses if b.reading]
    assert readings and all(r.model_version is None for r in readings)


def test_engine_corridor_shows_nothing_until_the_engine_answers():
    corridor = engine_corridor(live())
    corridor.run(1800)
    assert all(b.reading is None for b in corridor.buses)


def test_queue_keeps_the_newest_departure_per_bus():
    capture = live()
    capture.submit(departure(2))
    capture.submit(departure(3, "1-R07-002"))
    capture.submit(departure(4))
    assert capture.stats(time.monotonic())["queued"] == 2
    while capture.work_once(timeout=0):
        pass
    # A newer departure keeps the bus's place in the queue, so 001 still goes first.
    assert [(r.vehicle_id, r.stop_sequence) for r in iter(capture.take, None)] == [
        ("1-R07-001", 4),
        ("1-R07-002", 3),
    ]
    assert capture.stats(time.monotonic())["skipped"] == 1


def test_a_bus_is_measured_when_its_doors_open():
    capture = live()
    corridor = engine_corridor(capture)
    phases = set()
    for _ in range(1800):
        corridor.run(1)
        while capture.work_once(timeout=0):
            pass
        phases |= {r.phase for r in iter(capture.take, None)}
    assert phases == {"arrival", "departure"}


def test_an_older_reading_never_replaces_a_newer_one():
    capture = live()
    corridor = engine_corridor(capture)
    corridor.run(60)
    bus = corridor.buses[0]
    capture.submit(departure(5, bus.bus_id))
    capture.work_once(timeout=0)
    capture.submit(departure(4, bus.bus_id))
    capture.work_once(timeout=0)
    while r := capture.take():
        corridor.apply(r, 0)
    assert bus.reading is not None and bus.reading.stop_index == 5


def test_reading_for_a_bus_that_finished_its_trip_is_dropped():
    capture = live()
    corridor = engine_corridor(capture)
    capture.submit(departure(5, "1-R07-999"))
    capture.work_once(timeout=0)
    r = capture.take()
    assert r is not None
    corridor.apply(r, 0)
    assert all(b.reading is None for b in corridor.buses)


def test_a_failed_capture_is_counted_and_the_worker_goes_on():
    def broken(_: bytes) -> int:
        raise ValueError("frame is not a decodable image")

    capture = live(broken)
    capture.submit(departure(2))
    assert capture.work_once(timeout=0)
    stats = capture.stats(time.monotonic())
    assert (stats["ok"], stats["failed"], stats["readings"], capture.take()) == (False, 1, 0, None)
    assert "decodable" in stats["last_error"]


def test_worker_thread_returns_readings():
    capture = live()
    capture.start()
    capture.submit(departure(2))
    deadline = time.monotonic() + 5
    reading = None
    while reading is None and time.monotonic() < deadline:
        reading = capture.take()
        time.sleep(0.01)
    assert reading is not None and reading.stop_sequence == 2
    assert capture.stats(time.monotonic())["capture_p95_s"] is not None


def test_health_is_down_while_the_engine_fails(monkeypatch):
    from fastapi.testclient import TestClient

    from lega import api

    def broken(_: bytes) -> int:
        raise FileNotFoundError("frame bank image missing")

    capture = live(broken)
    capture.submit(departure(2))
    capture.work_once(timeout=0)
    monkeypatch.setattr(api, "health", api.SimHealth())
    monkeypatch.setattr(api, "live", capture)
    api.health.ok(time.monotonic())
    client = TestClient(api.app)
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["engine"]["failed"] == 1


def test_fleet_rows_carry_confidence_and_where_they_were_measured():
    corridor = Corridor(load_config(CORRIDOR_1), seed=3)
    corridor.run(1800)
    rows = corridor.fleet()
    assert {r["confidence"] for r in rows} <= {"high", "medium"}
    for r in rows:
        assert r["confidence"] == ("high" if r["tier"] == "T3" else "medium")
    measured = [r for r in rows if r["measured_at_stop"]]
    assert measured and all(r["measured_ago_s"] >= 0 for r in measured)


def test_engine_fleet_shows_no_level_until_the_engine_reads_the_bus():
    capture = live()
    corridor = engine_corridor(capture)
    corridor.run(1800)
    rows = corridor.fleet()
    assert rows and all(r["level"] is None and r["measured_at_stop"] is None for r in rows)
    assert not any(r.get("bunching_alert") for r in rows)
    while capture.work_once(timeout=0):
        pass
    while r := capture.take():
        corridor.apply(r, corridor.time_s)
    read = [r for r in corridor.fleet() if r["level"] is not None]
    assert read and all(r["model_version"] == "fake@0" for r in read)
