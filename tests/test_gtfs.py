import zipfile

import pytest

from lega.gtfs import merge, route_from_feed

FEED = {
    "routes.txt": "route_id,route_short_name,route_long_name\n1,1,Blok M - Kota\n",
    "trips.txt": "trip_id,route_id,trip_headsign\n1-R07,1,Kali Besar Barat\n1-R08,1,Blok M\n",
    "stops.txt": (
        "stop_id,stop_name,stop_lat,stop_lon,parent_station\n"
        "H1,Karet,0,0,\nH2,Tosari,0,0,\n"
        "G1,Karet,-6.21,106.82,H1\nG2,Tosari Platform,-6.19,106.82,H2\nG3,Glodok,-6.14,106.81,\n"
    ),
    "stop_times.txt": (
        "trip_id,stop_sequence,stop_id,arrival_time,departure_time\n"
        "1-R07,2,G3,24:10:00,24:10:00\n"
        "1-R07,0,G1,23:58:00,23:58:10\n"
        "1-R07,1,G2,24:00:00,24:00:10\n"
        "1-R08,0,G3,05:00:00,05:00:00\n"
    ),
    "frequencies.txt": (
        "trip_id,start_time,end_time,headway_secs\n"
        "1-R07,05:00:00,10:00:00,360\n1-R07,10:00:00,22:00:00,600\n"
    ),
}


@pytest.fixture
def feed(tmp_path):
    path = tmp_path / "gtfs.zip"
    with zipfile.ZipFile(path, "w") as z:
        for name, text in FEED.items():
            z.writestr(name, text)
    return path


def test_route_follows_stop_sequence(feed):
    route = route_from_feed(feed, "1-R07")
    assert [s["id"] for s in route["stops"]] == ["G1", "G2", "G3"]
    assert route["direction"] == "Toward Kali Besar Barat"
    assert route["headway_s"] == 360


def test_stop_takes_station_name_and_own_position(feed):
    tosari = route_from_feed(feed, "1-R07")["stops"][1]
    assert tosari == {
        "id": "G2",
        "station_id": "H2",
        "name": "Tosari",
        "lat": -6.19,
        "lon": 106.82,
    }


def test_travel_time_runs_from_departure_to_next_arrival_past_midnight(feed):
    assert route_from_feed(feed, "1-R07")["segment_travel_s"] == [110, 590]


def test_unknown_trip_is_an_error(feed):
    with pytest.raises(KeyError):
        route_from_feed(feed, "9-X")


def test_trip_without_headway_is_an_error(feed):
    with pytest.raises(ValueError, match="headway"):
        route_from_feed(feed, "1-R08")


def test_merge_keeps_hand_set_fields(feed):
    current = {
        "route": "old",
        "demand_scale": 0.4,
        "bus": {"capacity": 85},
        "stops": [
            {"id": sid, "board_per_min": 2.0, "alight_share": 0.1} for sid in ("G1", "G2", "G3")
        ],
    }
    route = merge(route_from_feed(feed, "1-R07"), current)
    assert route["route"] == "1"
    assert route["demand_scale"] == 0.4
    assert route["bus"] == {"capacity": 85}
    assert route["stops"][2]["board_per_min"] == 2.0


def test_merge_names_stops_without_demand(feed):
    current = {"stops": [{"id": "G1", "board_per_min": 2.0, "alight_share": 0.1}]}
    with pytest.raises(ValueError, match="Tosari, Glodok"):
        merge(route_from_feed(feed, "1-R07"), current)
