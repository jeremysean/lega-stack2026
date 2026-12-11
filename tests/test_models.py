import math
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from lega.api import LEVELS, app
from lega.models import Arrival, ArrivalBoard, Reading, Vehicle

MEASURED = datetime(2026, 12, 11, 7, 30, tzinfo=timezone.utc)
STARTED = datetime(2026, 12, 11, 7, 5, tzinfo=timezone.utc)


def t3_reading(**changes) -> dict:
    reading = {
        "vehicle_id": "SIM-001",
        "trip_id": "1-R07",
        "trip_started_at": STARTED,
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
        {"trip_started_at": datetime(2026, 12, 11, 7, 40, tzinfo=timezone.utc)},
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
        "measured-before-trip-start",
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


def arrival(**changes) -> dict:
    a = {
        "vehicle_id": "SIM-001",
        "route_id": "1",
        "trip_id": "1-R07",
        "stop_id": "G00034",
        "direction": "Toward Kali Besar Barat",
        "bus_type": "AB",
        "eta_s": 180,
        "stops_away": 2,
        "reading": None,
        "simulated": True,
    }
    return a | changes


def test_arrival_without_reading_means_no_data():
    a = Arrival(**arrival())
    assert a.reading is None
    assert a.measured_at_stop is None


def test_runs_of_the_same_trip_have_different_keys():
    first = Reading(**t3_reading())
    rerun = Reading(
        **t3_reading(
            trip_started_at=datetime(2026, 12, 11, 8, 5, tzinfo=timezone.utc),
            measured_at=datetime(2026, 12, 11, 8, 30, tzinfo=timezone.utc),
        )
    )
    key = lambda r: (r.vehicle_id, r.trip_id, r.trip_started_at, r.stop_sequence, r.phase)  # noqa: E731
    assert key(first) != key(rerun)


@pytest.mark.parametrize(
    "changes",
    [{"reading": None, "measured_at_stop": "Karet"}, {"reading": "t3", "measured_at_stop": None}],
    ids=["stop-without-reading", "reading-without-stop"],
)
def test_measured_at_stop_goes_with_reading(changes):
    if changes["reading"] == "t3":
        changes["reading"] = t3_reading()
    with pytest.raises(ValidationError):
        Arrival(**arrival(**changes))


def test_arrival_board_round_trips_through_json():
    board = ArrivalBoard(
        stop_id="G00034",
        stop_name="Karet",
        doors=("A", "B", "C"),
        generated_at=MEASURED,
        arrivals=[arrival(reading=t3_reading(), measured_at_stop="Karet")],
        simulated=True,
    )
    assert ArrivalBoard.model_validate_json(board.model_dump_json()) == board
    assert board.arrivals[0].measured_at_stop == "Karet"


def board(doors) -> ArrivalBoard:
    return ArrivalBoard(
        stop_id="P00017",
        stop_name="Blok M",
        doors=doors,
        generated_at=MEASURED,
        arrivals=(),
        simulated=True,
    )


@pytest.mark.parametrize("doors", [(), ("3D", "3E")])
def test_doors_are_a_list_of_labels(doors):
    assert board(doors).doors == doors


def test_a_platform_without_code_has_no_empty_door_label():
    with pytest.raises(ValidationError):
        board(("",))


def test_levels_match_tj_capacity_table():
    capacity = {code: t.capacity for code, t in LEVELS.bus_types.items()}
    assert capacity == {"SB": 65, "MB": 30, "AB": 115, "MAXI": 79, "LE": 64}
    assert [lvl.id for lvl in LEVELS.levels] == ["SEATS_AVAILABLE", "STANDING", "CROWDED", "FULL"]


@pytest.mark.parametrize("code", ["SB", "MB", "AB", "MAXI", "LE"])
def test_level_changes_at_exact_passenger_counts(code):
    t = LEVELS.bus_types[code]
    assert t.seats + t.hand_grips == t.capacity

    def level(passengers):
        return t.level(passengers / t.capacity)

    standing_limit = t.seats + t.hand_grips / 2
    assert level(t.seats - 1) == "SEATS_AVAILABLE"
    assert level(t.seats) == "STANDING"
    assert level(math.ceil(standing_limit) - 1) == "STANDING"
    assert level(math.ceil(standing_limit)) == "CROWDED"
    assert level(t.capacity - 1) == "CROWDED"
    assert level(t.capacity) == "FULL"


def test_get_levels():
    resp = TestClient(app).get("/api/levels")
    assert resp.status_code == 200
    assert resp.json()["bus_types"]["AB"]["capacity"] == 115
