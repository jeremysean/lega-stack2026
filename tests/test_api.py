import json
import logging
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from lega import api
from lega.api import app

TOKEN = "test-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
BUNDARAN_HI = "G00034"


@pytest.fixture(scope="module", autouse=True)
def buses_on_the_road():
    # The tests skip the 5 h warm-up, so run the simulator just long enough to have readings.
    api.network.run(1800)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(api, "OPERATOR_TOKEN", TOKEN)
    return TestClient(app)


@pytest.mark.parametrize("path", ["/api/stops", "/api/routes", "/api/levels"])
def test_public_lists(client, path):
    resp = client.get(path)
    assert resp.status_code == 200
    assert resp.json()


def test_arrivals_for_a_platform(client):
    board = client.get(f"/api/stops/{BUNDARAN_HI}/arrivals").json()
    assert board["stop"]["id"] == BUNDARAN_HI
    assert board["simulated"] is True
    assert board["arrivals"]


def test_board_time_runs_on_the_sim_epoch(client):
    board = client.get(f"/api/stops/{BUNDARAN_HI}/arrivals").json()
    generated = datetime.fromisoformat(board["generated_at"])
    expected = api.SIM_EPOCH + timedelta(seconds=board["sim_time_s"])
    assert abs(generated - expected) < timedelta(seconds=1)
    assert generated.tzinfo is not None


def test_public_get_can_be_reused_for_5_s(client):
    first = client.get("/api/levels")
    assert first.headers["cache-control"] == "public, max-age=5"
    again = client.get("/api/levels", headers={"If-None-Match": first.headers["etag"]})
    assert again.status_code == 304
    weak = client.get("/api/levels", headers={"If-None-Match": "W/" + first.headers["etag"]})
    assert weak.status_code == 304
    assert again.content == b""


def test_stream_sends_the_board(client):
    with client.stream("GET", f"/api/stops/{BUNDARAN_HI}/stream") as resp:
        assert resp.headers["content-type"].startswith("text/event-stream")
        line = next(resp.iter_lines())
    assert json.loads(line.removeprefix("data: "))["stop"]["id"] == BUNDARAN_HI


@pytest.mark.parametrize(
    "path", ["/api/stops/NOPE/arrivals", "/api/stops/NOPE/stream", "/api/fleet?trip=NOPE"]
)
def test_unknown_stop_or_trip_is_404(client, path):
    assert client.get(path, headers=AUTH).status_code == 404


@pytest.mark.parametrize("path", ["/api/fleet", "/api/vehicles/1-R07-001"])
@pytest.mark.parametrize(
    "headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": f"Basic {TOKEN}"}]
)
def test_operator_routes_need_the_token(client, path, headers):
    resp = client.get(path, headers=headers)
    assert resp.status_code == 401
    assert resp.headers["www-authenticate"] == "Bearer"


def test_operator_routes_are_closed_when_no_token_is_set(monkeypatch):
    monkeypatch.setattr(api, "OPERATOR_TOKEN", "")
    resp = TestClient(app).get("/api/fleet", headers={"Authorization": "Bearer "})
    assert resp.status_code == 401


def test_fleet_with_the_token(client):
    fleet = client.get("/api/fleet?trip=1-R07", headers=AUTH).json()
    assert fleet["route"] == "1"
    assert fleet["buses"]


def test_vehicle_detail(client):
    bus = client.get("/api/fleet?trip=1-R07", headers=AUTH).json()["buses"][0]
    detail = client.get(f"/api/vehicles/{bus['bus_id']}", headers=AUTH).json()
    assert detail["vehicle_id"] == bus["bus_id"]
    assert detail["route"] == "1"
    assert detail["bus_type"] in {"SB", "MB", "AB", "MAXI", "LE"}
    assert detail["tier"] in {"T0", "T1", "T2", "T3"}
    assert detail["simulated"] is True
    assert client.get("/api/vehicles/NOPE", headers=AUTH).status_code == 404


def test_every_operator_request_is_logged(client):
    records: list[logging.LogRecord] = []
    handler = logging.Handler()
    handler.emit = records.append  # type: ignore[method-assign]
    api.access_log.addHandler(handler)
    try:
        client.get("/api/fleet", headers={"Authorization": "Bearer wrong"})
        client.get("/api/fleet", headers=AUTH)
    finally:
        api.access_log.removeHandler(handler)
    lines = [r.getMessage() for r in records]
    assert [json.loads(line)["granted"] for line in lines] == [False, True]
    assert json.loads(lines[0])["path"] == "/api/fleet"
    assert not any(TOKEN in line for line in lines)


def test_index_serves_the_landing_page(client):
    resp = client.get("/", follow_redirects=False)
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/html")
    assert "See how full the bus is" in resp.text


def test_routes_list_their_stops_with_coordinates(client):
    route = client.get("/api/routes").json()[0]
    assert route["stops"][0].keys() == {"id", "name", "lat", "lon"}


def test_route_buses_are_public(client):
    trip = client.get("/api/routes").json()[0]["trip"]
    body = client.get(f"/api/routes/{trip}/buses").json()
    assert body["buses"]
    assert body["buses"][0].keys() >= {"bus_id", "position", "levels", "tier"}
    assert client.get("/api/routes/nope/buses").status_code == 404


def test_network_overview_needs_the_token_and_covers_every_corridor(client):
    assert client.get("/api/network").status_code == 401
    body = client.get("/api/network", headers=AUTH).json()
    assert len(body["corridors"]) == len(client.get("/api/routes").json())
    assert body["corridors"][0]["buses"][0].keys() >= {
        "bus_id",
        "position",
        "level",
        "bunching_alert",
    }


def test_screens_list_the_platforms_each_display_covers(client):
    screens = client.get("/api/screens").json()
    assert {s["id"] for s in screens} >= {"senen-monas", "senen-pulo-gadung"}
    for screen in screens:
        board = client.get(f"/api/stops/{','.join(screen['stops'])}/arrivals").json()
        assert board["stop"]["doors"] == [
            client.get(f"/api/stops/{i}/arrivals").json()["stop"]["doors"][0]
            for i in screen["stops"]
        ]


def test_each_platform_belongs_to_at_most_one_screen(client):
    stops = [i for s in client.get("/api/screens").json() for i in s["stops"]]
    assert len(stops) == len(set(stops))
