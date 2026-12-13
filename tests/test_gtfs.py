import zipfile

import pytest

from lega.gtfs import (
    GENERATED_NOTE,
    MAX_PEAK_SHARE,
    PEAK_LOAD,
    boardings_per_trip,
    capped,
    corridor_of,
    daily_passengers,
    merge,
    placeholder_demand,
    routes_from_feed,
)
from lega.registry import default_registry
from lega.sim import ROUTES, Corridor, load_config

FEED = {
    "routes.txt": "route_id,route_short_name,route_long_name\n1,1,Blok M - Kota\n",
    "trips.txt": (
        "trip_id,route_id,trip_headsign\n1-R07,1,Kali Besar Barat\n1-R08,1,Blok M\n1-L01,1,Blok M\n1-L02,1,Blok M\n"
    ),
    "stops.txt": (
        "stop_id,stop_name,stop_lat,stop_lon,parent_station,platform_code\n"
        "H1,Karet,0,0,,\nH2,Tosari,0,0,,\n"
        "G1,Karet,-6.21,106.82,H1,D-E-F\nG2,Tosari Platform,-6.19,106.82,H2,G-H-J\n"
        "G3,Glodok,-6.14,106.81,,\nG4,Karet,-6.21,106.82,H1,A-B\n"
    ),
    "stop_times.txt": (
        "trip_id,stop_sequence,stop_id,arrival_time,departure_time\n"
        "1-R07,2,G3,24:10:00,24:10:00\n"
        "1-R07,0,G1,23:58:00,23:58:10\n"
        "1-R07,1,G2,24:00:00,24:00:10\n"
        "1-R08,0,G3,05:00:00,05:00:00\n"
        "1-L01,0,G1,05:00:00,05:00:00\n"
        "1-L01,1,G2,05:02:00,05:02:00\n"
        "1-L01,2,G1,05:05:00,05:05:00\n"
        "1-L02,0,G1,05:00:00,05:00:00\n"
        "1-L02,1,G2,05:02:00,05:02:00\n"
        "1-L02,2,G4,05:05:00,05:05:00\n"
    ),
    "frequencies.txt": (
        "trip_id,start_time,end_time,headway_secs\n"
        "1-R07,05:00:00,10:00:00,360\n1-R07,10:00:00,22:00:00,600\n"
        "1-L01,05:00:00,22:00:00,600\n1-L02,05:00:00,22:00:00,600\n"
    ),
}


@pytest.fixture
def feed(tmp_path):
    path = tmp_path / "gtfs.zip"
    with zipfile.ZipFile(path, "w") as z:
        for name, text in FEED.items():
            z.writestr(name, text)
    return path


def r07(feed) -> dict:
    return routes_from_feed(feed, ["1-R07"])[0]


def test_route_follows_stop_sequence(feed):
    route = r07(feed)
    assert [s["id"] for s in route["stops"]] == ["G1", "G2", "G3"]
    assert route["direction"] == "Toward Kali Besar Barat"
    assert route["headway_s"] == 360


def test_stop_takes_station_name_doors_and_own_position(feed):
    assert r07(feed)["stops"][1] == {
        "id": "G2",
        "station_id": "H2",
        "name": "Tosari",
        "doors": "G-H-J",
        "lat": -6.19,
        "lon": 106.82,
        "toward": "Kali Besar Barat",
    }


def test_travel_time_runs_from_departure_to_next_arrival_past_midnight(feed):
    assert r07(feed)["segment_travel_s"] == [110, 590]


def test_loop_drops_its_return_to_the_first_stop(feed):
    loop = routes_from_feed(feed, ["1-L01"])[0]
    assert loop["loop"]
    assert not r07(feed)["loop"]
    assert [s["id"] for s in loop["stops"]] == ["G1", "G2"]
    assert loop["segment_travel_s"] == [120]
    # Out to the farthest stop, then back toward the start.
    assert [s["toward"] for s in loop["stops"]] == ["Tosari", "Karet"]


def test_loop_can_end_on_another_platform_of_its_first_station(feed):
    loop = routes_from_feed(feed, ["1-L02"])[0]
    assert [s["id"] for s in loop["stops"]] == ["G1", "G2"]


def test_unknown_trip_is_an_error(feed):
    with pytest.raises(KeyError):
        routes_from_feed(feed, ["9-X"])


def test_trip_without_headway_is_an_error(feed):
    with pytest.raises(ValueError, match="headway"):
        routes_from_feed(feed, ["1-R08"])


def test_new_route_gets_placeholder_demand(feed):
    route = merge(r07(feed), None)
    assert [s["alight_share"] for s in route["stops"]] == [0.0, 0.5, 1.0]
    assert route["stops"][-1]["board_per_min"] == 0.0
    assert "placeholder" in route["_note"]


def test_placeholder_boardings_do_not_grow_with_trip_length():
    def per_bus(n_stops: int, headway_s: int) -> float:
        route = {"headway_s": headway_s, "stops": [{"id": f"S{i}"} for i in range(n_stops)]}
        demand = placeholder_demand(route)[:-1]
        return sum(d["board_per_min"] for d in demand) * headway_s / 60

    assert per_bus(50, 1200) == pytest.approx(per_bus(10, 180), rel=0.2)
    assert per_bus(50, 1200) == pytest.approx(PEAK_LOAD * 4, rel=0.2)


def test_merge_keeps_hand_set_fields(feed):
    current = {
        "_note": "corridor 1",
        "route": "old",
        "demand_scale": 0.4,
        "stops": [
            {"id": sid, "board_per_min": 2.0, "alight_share": 0.1} for sid in ("G1", "G2", "G3")
        ],
    }
    route = merge(r07(feed), current)
    assert route["route"] == "1"
    assert route["_note"] == "corridor 1"
    assert route["demand_scale"] == 0.4
    assert route["stops"][2]["board_per_min"] == 2.0


def test_merge_names_stops_without_demand(feed):
    current = {"stops": [{"id": "G1", "board_per_min": 2.0, "alight_share": 0.1}]}
    with pytest.raises(ValueError, match="Tosari, Glodok"):
        merge(r07(feed), current)


def test_trips_per_day_add_up_every_frequency_window(feed):
    # 05:00-10:00 every 360 s is 50 trips, 10:00-22:00 every 600 s is 72.
    assert r07(feed)["trips_per_day"] == 122


@pytest.mark.parametrize(("route", "corridor"), [("1", 1), ("9A", 9), ("10H", 10), ("L13E", 13)])
def test_corridor_is_the_number_in_the_route_name(route, corridor):
    assert corridor_of(route) == corridor


def test_daily_passengers_average_over_all_days():
    table = {
        "months": {
            "a": {"days": 30, "corridors": {"1": 300, "4": 60}},
            "b": {"days": 30, "corridors": {"1": 300}},
        }
    }
    assert daily_passengers(table) == {1: 10.0, 4: 1.0}


def test_boardings_follow_tj_ratios_softened_and_average_the_peak_placeholder():
    def route(name: str, trip: str, trips: float) -> dict:
        return {"route": name, "trips_per_day": trips, "source": {"trip_id": trip}}

    routes = [route("8", "8-R1", 100), route("4", "4-R1", 50), route("4A", "4A-R1", 50)]
    out = boardings_per_trip(routes, {8: 2000.0, 4: 1000.0, 99: 5.0})
    # Corridor 8 carries 20 per trip and corridor 4 carries 10, split evenly across its variants.
    assert out["8-R1"] == pytest.approx(2**0.5 * out["4-R1"])
    assert out["4-R1"] == pytest.approx(out["4A-R1"])
    trips = {"8-R1": 100, "4-R1": 50, "4A-R1": 50}
    mean = sum(out[t] * n for t, n in trips.items()) / sum(trips.values())
    assert mean == pytest.approx(PEAK_LOAD * 4)


def test_placeholder_demand_boards_exactly_the_target():
    route = {"headway_s": 300, "stops": [{"id": f"S{i}"} for i in range(12)]}
    demand = placeholder_demand(route, boardings=90)
    assert sum(d["board_per_min"] for d in demand) * 300 / 60 == pytest.approx(90, abs=0.5)


def test_merge_regenerates_generated_demand_and_keeps_hand_set(feed):
    generated = r07(feed)
    old = {
        "_note": "Generated from the TJ GTFS feed (python -m lega.gtfs). Old wording.",
        "stops": [{"id": i, "board_per_min": 9.0, "alight_share": 0.1} for i in ("G1", "G2", "G3")],
    }
    route = merge(generated, old, boardings=30)
    assert route["_note"] == GENERATED_NOTE
    assert sum(s["board_per_min"] for s in route["stops"]) * route[
        "headway_s"
    ] / 60 == pytest.approx(30, abs=0.5)
    hand = old | {"_note": "Corridor 1, hand-set"}
    assert merge(generated, hand, boardings=30)["stops"][0]["board_per_min"] == 9.0


def test_trip_without_stop_times_names_the_trip(tmp_path):
    path = tmp_path / "gtfs.zip"
    files = FEED | {
        "trips.txt": FEED["trips.txt"] + "1-X01,1,Blok M\n",
        "frequencies.txt": FEED["frequencies.txt"] + "1-X01,05:00:00,22:00:00,600\n",
    }
    with zipfile.ZipFile(path, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    with pytest.raises(ValueError, match="1-X01"):
        routes_from_feed(path, ["1-X01"])


def test_generated_boardings_stay_within_what_the_fleet_carries():
    big, small = {"route": "1"}, {"route": "4"}
    assert capped(big, 10_000.0) == pytest.approx(
        4 * MAX_PEAK_SHARE * default_registry().mean_capacity("1")
    )
    assert capped(small, 50.0) == 50.0
    assert capped(small, None) is None


def test_busiest_generated_route_keeps_its_queues_short():
    # Raw TJ ratios gave 1-R08 416 boardings per trip: every bus FULL and 1,000+ people waiting.
    corridor = Corridor(load_config(ROUTES / "1-R08.json"), seed=7)
    corridor.run(7 * 3600)
    assert max(corridor.waiting) < 100
