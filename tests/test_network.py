import json

import pytest
from fastapi.testclient import TestClient

from lega import api
from lega.api import app
from lega.sim import ROUTES, TRIPS, Corridor, Network, load_config, load_network


def corridor(route: str, trip_id: str, seed: int) -> Corridor:
    cfg = load_config()
    cfg = cfg | {"route": route, "source": cfg["source"] | {"trip_id": trip_id}}
    return Corridor(cfg, seed=seed)


def test_arrivals_merge_every_route_at_a_shared_platform():
    a, b = corridor("1", "1-R07", seed=1), corridor("9X", "9X-R01", seed=2)
    net = Network([a, b])
    net.run(3600)
    bundaran_hi = "G00034"
    arr = net.arrivals([bundaran_hi], limit=10)
    assert {x["route"] for x in arr} == {"1", "9X"}
    assert [x["eta_min"] for x in arr] == sorted(x["eta_min"] for x in arr)
    assert len({x["bus_id"] for x in arr}) == len(arr)


def test_bus_calling_at_two_covered_platforms_is_listed_once():
    c = corridor("1", "1-R07", seed=1)
    net = Network([c])
    net.run(3600)
    karet, tosari = "G00690", "G00027"
    both = net.arrivals([karet, tosari], limit=50)
    assert len({a["bus_id"] for a in both}) == len(both)
    assert {a["bus_id"] for a in both} == {a["bus_id"] for a in net.arrivals([karet], 50)} | {
        a["bus_id"] for a in net.arrivals([tosari], 50)
    }


def test_stop_list_names_every_route_at_a_platform():
    net = Network([corridor("1", "1-R07", seed=1), corridor("9X", "9X-R01", seed=2)])
    tosari = next(s for s in net.stops() if s["id"] == "G00027")
    assert {k: tosari[k] for k in ("id", "name", "doors", "routes")} == {
        "id": "G00027",
        "name": "Tosari",
        "doors": "G-H-J",
        "routes": ["1", "9X"],
    }
    assert -6.3 < tosari["lat"] < -6.1 and 106.7 < tosari["lon"] < 107.0


def test_trips_at_a_platform_skip_a_regular_trip_that_ends_there():
    net = Network([Corridor(load_config(ROUTES / "5C-R09.json"), seed=1)])
    first, last = net.corridors[0].stops[0]["id"], net.corridors[0].stops[-1]["id"]
    assert [t["trip"] for t in net.trips(first)] == ["5C-R09"]
    assert net.trips(first)[0]["direction"].startswith("Toward ")
    assert net.trips(last) == []


def test_arrivals_for_one_trip_show_only_its_buses():
    net = Network([corridor("1", "1-R07", seed=1), corridor("9X", "9X-R01", seed=2)])
    net.run(3600)
    bundaran_hi = "G00034"
    arr = net.arrivals([bundaran_hi], limit=3, trip="9X-R01")
    assert arr
    assert len(arr) <= 3
    assert {a["route"] for a in arr} == {"9X"}


def test_network_runs_every_listed_brt_trip():
    trips = json.loads(TRIPS.read_text(encoding="utf-8"))["trips"]
    net = load_network(seed=1)
    assert sorted(c.cfg["source"]["trip_id"] for c in net.corridors) == sorted(trips)
    assert len({c.cfg["route"] for c in net.corridors}) == 31


def test_board_covers_several_platforms():
    client = TestClient(app)
    board = client.get("/api/stops/G00117,G00120/arrivals").json()
    assert board["stop"]["name"] == "Juanda"
    assert board["stop"]["doors"] == ["D-E-F", "K-L-M"]
    assert board["simulated"] is True


def test_unknown_platform_or_trip_is_404(monkeypatch):
    from lega import api

    monkeypatch.setattr(api, "OPERATOR_TOKEN", "t")
    client = TestClient(app)
    auth = {"Authorization": "Bearer t"}
    assert client.get("/api/stops/G00117,NOPE/arrivals").status_code == 404
    assert client.get("/api/fleet?trip=NOPE", headers=auth).status_code == 404
    assert client.get("/api/stops/G00034/arrivals?trip=NOPE").status_code == 404
    assert client.get("/api/stops/G00034/stream?trip=NOPE").status_code == 404
    assert client.get("/api/stops/NOPE/trips").status_code == 404


def test_board_size_follows_limit():
    client = TestClient(app)
    for limit in (0, 31):
        assert client.get(f"/api/stops/G00034/arrivals?limit={limit}").status_code == 422
        assert client.get(f"/api/stops/G00034/stream?limit={limit}").status_code == 422
    net = load_network(seed=1)
    net.run(5 * 3600)
    rasuna_said = [s["id"] for s in net.stops() if s["name"] == "Rasuna Said"]
    assert len(net.arrivals(rasuna_said, 30)) > len(net.arrivals(rasuna_said, 5)) == 5


def test_each_arrival_names_its_platform():
    c = corridor("1", "1-R07", seed=1)
    net = Network([c])
    net.run(3600)
    karet, tosari = "G00690", "G00027"
    arr = net.arrivals([karet, tosari], limit=50)
    assert arr
    assert {a["stop_id"] for a in arr} <= {karet, tosari}


def test_pinned_trip_board_lists_at_most_three_buses():
    client = TestClient(app)
    trips = client.get("/api/stops/G00034/trips").json()
    assert {"trip": "1-R07", "route": "1", "direction": "Toward Kali Besar Barat"} in trips
    board = client.get("/api/stops/G00034/arrivals?trip=1-R07&limit=3").json()
    assert board["simulated"] is True
    assert len(board["arrivals"]) <= 3
    assert {a["route"] for a in board["arrivals"]} <= {"1"}


def test_loop_bus_shows_where_it_heads_from_each_platform():
    # Sumur Batu: one screen per direction, routes 2, 2A and 7F at both.
    loop = Corridor(load_config(ROUTES / "2-L02.json"), seed=1)
    loop.run(2 * 3600)
    west = {a["direction"] for a in loop.arrivals("G00094")}
    east = {a["direction"] for a in loop.arrivals("G00095")}
    assert west == {"Toward Monumen Nasional"}
    assert east == {"Toward Pulo Gadung"}


def test_regular_trip_shows_no_arrivals_at_its_last_stop():
    # 5C-R09 ends at Juanda G00116. Its buses there finish the trip.
    c = Corridor(load_config(ROUTES / "5C-R09.json"), seed=1)
    c.run(3 * 3600)
    assert c.stops[-1]["id"] == "G00116"
    assert c.arrivals("G00116") == []
    assert c.arrivals(c.stops[-2]["id"])


def test_loop_trip_still_shows_arrivals_at_its_last_stop():
    c = Corridor(load_config(ROUTES / "2-L02.json"), seed=1)
    c.run(5 * 3600)
    assert c.cfg["loop"]
    assert c.arrivals(c.stops[-1]["id"])


def test_route_list_matches_the_fleet_view(monkeypatch):
    monkeypatch.setattr(api, "OPERATOR_TOKEN", "t")
    client = TestClient(app)
    listed = {r["trip"]: r for r in client.get("/api/routes").json()}
    fleet = client.get("/api/fleet?trip=9-R01", headers={"Authorization": "Bearer t"}).json()
    assert len(listed) == len(json.loads(TRIPS.read_text(encoding="utf-8"))["trips"])
    assert listed["9-R01"]["name"] == fleet["name"]
    assert fleet["route"] == "9"


def test_a_failed_simulator_tick_is_logged_and_the_loop_goes_on(monkeypatch, caplog):
    import asyncio

    from lega import api

    calls = []

    def run(seconds):
        calls.append(seconds)
        if len(calls) in (1, 2):
            raise KeyError("bad stop")
        if len(calls) == 4:
            raise asyncio.CancelledError

    monkeypatch.setattr(api, "TICK_REAL_S", 0)
    monkeypatch.setattr(api.network, "run", run)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(api._run_sim())
    assert len(calls) == 4
    # The same error twice in a row is logged once.
    assert caplog.text.count("simulator tick failed") == 1


def test_health_reports_a_stalled_simulator():
    from lega.api import STALE_S, SimHealth

    h = SimHealth()
    assert h.report(0.0)["ok"] is False  # warm-up not finished
    h.ok(100.0)
    assert h.report(100.0 + STALE_S)["ok"] is True
    assert h.failed(KeyError("x")) is True
    assert h.failed(KeyError("x")) is False
    stalled = h.report(100.0 + STALE_S + 1)
    assert stalled == {
        "ok": False,
        "last_ok_ago_s": STALE_S + 1,
        "stale_after_s": STALE_S,
        "failed_ticks": 2,
        "last_error": "KeyError('x')",
    }


def test_health_endpoint_and_screens_follow_the_simulator(monkeypatch):
    import time

    from lega import api

    client = TestClient(app)
    monkeypatch.setattr(api, "health", api.SimHealth())
    monkeypatch.setattr(api, "OPERATOR_TOKEN", "t")
    api.health.ok(time.monotonic())
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/stops/G00034/arrivals").json()["sim_ok"] is True
    api.health.ok(time.monotonic() - api.STALE_S - 1)
    assert client.get("/api/health").status_code == 503
    assert client.get("/api/stops/G00034/arrivals").json()["sim_ok"] is False
    fleet = client.get("/api/fleet", headers={"Authorization": "Bearer t"}).json()
    assert fleet["sim_ok"] is False
