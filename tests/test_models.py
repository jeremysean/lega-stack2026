from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from lega.api import LEVELS, app
from lega.models import Arrival, Reading, Vehicle

MEASURED = datetime(2026, 12, 11, 7, 30, tzinfo=timezone.utc)


def t3_reading(**changes) -> dict:
    reading = {
        "vehicle_id": "SIM-001",
        "trip_id": "1-R07",
        "stop_id": "G00690",
        "stop_sequence": 6,
        "phase": "departure",
        "passengers": 40,
        "load_factor": 0.62,
        "level": "STANDING",
        "areas": [
            {"area": "women", "passengers": 10, "load_factor": 0.51, "level": "SEATS_AVAILABLE"},
            {"area": "mixed", "passengers": 30, "load_factor": 0.66, "level": "STANDING"},
        ],
        "tier": "T3",
        "confidence": "high",
        "model_version": "yolo26n-head-1",
        "profile_version": "sb-older-1",
        "measured_at": MEASURED,
        "simulated": True,
    }
    return reading | changes


def test_t3_reading_round_trips_through_json():
    r = Reading(**t3_reading())
    assert Reading.model_validate_json(r.model_dump_json()) == r


def test_t2_reading_has_no_areas():
    r = Reading(**t3_reading(tier="T2", areas=[], profile_version=None, confidence="medium"))
    assert r.areas == ()


@pytest.mark.parametrize(
    "changes",
    [
        {"areas": []},
        {"passengers": 41},
        {"profile_version": None},
        {"model_version": None},
        {"tier": "T2"},
        {"tier": "T0"},
        {"level": "EMPTY"},
        {"stop_sequence": -1},
        {"measured_at": datetime(2026, 12, 11, 7, 30)},
        {"camera_frame": "jpeg bytes"},
    ],
    ids=[
        "t3-without-areas",
        "areas-do-not-add-up",
        "t3-without-profile",
        "camera-without-model",
        "areas-on-t2",
        "t0-reading",
        "unknown-level",
        "negative-sequence",
        "naive-time",
        "extra-field",
    ],
)
def test_invalid_reading_is_rejected(changes):
    with pytest.raises(ValidationError):
        Reading(**t3_reading(**changes))


def test_t1_reading_needs_no_model():
    r = Reading(
        **t3_reading(
            tier="T1", areas=[], model_version=None, profile_version=None, confidence="medium"
        )
    )
    assert r.model_version is None


def test_t3_vehicle_needs_layout():
    with pytest.raises(ValidationError):
        Vehicle(vehicle_id="SIM-001", bus_type="SB", tier="T3", simulated=True)
    assert Vehicle(vehicle_id="SIM-001", bus_type="SB", tier="T2", simulated=True).layout_id is None


def test_arrival_without_reading_means_no_data():
    a = Arrival(
        vehicle_id="SIM-001",
        route_id="1",
        trip_id="1-R07",
        stop_id="G00034",
        direction="Toward Kali Besar Barat",
        eta_s=180,
        stops_away=2,
        reading=None,
        simulated=True,
    )
    assert a.reading is None


def test_levels_match_tj_capacity_table():
    capacity = {code: t.capacity for code, t in LEVELS.bus_types.items()}
    assert capacity == {"SB": 65, "MB": 30, "AB": 115, "MAXI": 79, "LE": 64}
    assert [lvl.id for lvl in LEVELS.levels] == ["SEATS_AVAILABLE", "STANDING", "CROWDED", "FULL"]


@pytest.mark.parametrize("code", ["SB", "MB", "AB", "MAXI", "LE"])
def test_upper_bounds_follow_the_rule(code):
    t = LEVELS.bus_types[code]
    assert t.seats + t.hand_grips == t.capacity
    assert t.upper_bounds == {
        "SEATS_AVAILABLE": round(t.seats / t.capacity, 2),
        "STANDING": round((t.seats + t.hand_grips / 2) / t.capacity, 2),
        "CROWDED": 1.0,
    }


def test_get_levels():
    resp = TestClient(app).get("/api/levels")
    assert resp.status_code == 200
    assert resp.json()["bus_types"]["AB"]["capacity"] == 115
