import sqlite3
import time
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from lega import api
from lega.capture import TruthReader
from lega.models import Reading
from lega.sim import load_network
from lega.store import KEEP, Store

NOW = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)


def reading(**changes) -> Reading:
    fields = {
        "vehicle_id": "1-R07-001",
        "trip_id": "1-R07",
        "trip_started_at": NOW,
        "stop_id": "G00001",
        "stop_sequence": 3,
        "phase": "departure",
        "passengers": 20,
        "load_factor": 0.33,
        "level": "SEATS_AVAILABLE",
        "tier": "T2",
        "confidence": "medium",
        "model_version": "simulator-truth",
        "measured_at": NOW + timedelta(minutes=5),
        "simulated": True,
    }
    return Reading(**(fields | changes))


def rows(path, columns="passengers, level"):
    with sqlite3.connect(path) as db:
        return db.execute(f"SELECT {columns} FROM readings").fetchall()


def test_a_retried_capture_overwrites_and_never_duplicates(tmp_path):
    path = tmp_path / "lega.db"
    store = Store(path)
    store.save([reading()])
    store.save([reading(passengers=55, load_factor=0.9, level="CROWDED")])
    assert rows(path) == [(55, "CROWDED")]
    store.save([reading(phase="arrival")])
    assert len(rows(path)) == 2


def test_readings_survive_a_restart_and_old_ones_are_pruned(tmp_path):
    path = tmp_path / "lega.db"
    Store(path).save([reading()], now=NOW)
    again = Store(path)
    again.save([], now=NOW + timedelta(minutes=1))
    assert len(rows(path)) == 1
    again.save([], now=NOW + KEEP + timedelta(minutes=2))
    assert rows(path) == []


def test_simulator_truth_becomes_a_reading_with_the_exact_counts():
    corridor = load_network(seed=7).corridor("1-R07")
    events = []
    corridor.on_departure.append(events.append)
    corridor.run(3600)
    worker = TruthReader(NOW)
    for e in events:
        r = worker.capture(e)
        assert r.passengers == e.women + e.mixed
        assert r.level == e.vehicle.level(r.passengers / e.vehicle.capacity)


def test_the_api_stores_readings_when_lega_db_is_set(tmp_path, monkeypatch):
    path = tmp_path / "lega.db"
    monkeypatch.setattr(api, "DB_PATH", str(path))
    monkeypatch.setattr(api, "SPEED", 60.0)
    monkeypatch.setattr(api, "store", None)
    handlers = [(c.on_arrival[:], c.on_departure[:]) for c in api.network.corridors]
    try:
        with TestClient(api.app):
            time.sleep(1.5)
        assert rows(path, "count(*)")[0][0] > 0
    finally:
        for c, (arrival, departure) in zip(api.network.corridors, handlers, strict=True):
            c.on_arrival[:], c.on_departure[:] = arrival, departure
        api.stop_events.clear()
