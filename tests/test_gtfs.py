import zipfile

import pytest

from lega.gtfs import PEAK_LOAD, merge, placeholder_demand, routes_from_feed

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
