from fastapi.testclient import TestClient
from google.transit import gtfs_realtime_pb2 as gtfs_rt

from lega.api import app
from lega.gtfsrt import NO_DATA_S, feed
from lega.sim import GTFS_RT, load_network


def parse(body: bytes) -> gtfs_rt.FeedMessage:
    message = gtfs_rt.FeedMessage()
    message.ParseFromString(body)
    assert message.IsInitialized()
    return message


def test_the_feed_parses_and_matches_the_simulator():
    network = load_network(seed=7)
    network.run(3600)
    message = parse(feed(network, now=1_800_000_000))
    buses = {b.bus_id: (c, b) for c in network.corridors for b in c.buses}
    assert message.header.timestamp == 1_800_000_000
    assert {e.id for e in message.entity} == set(buses)

    areas = 0
    for entity in message.entity:
        v = entity.vehicle
        corridor, bus = buses[entity.id]
        assert v.trip.trip_id == corridor.cfg["source"]["trip_id"]
        assert v.vehicle.label.startswith("SIM ")
        assert -7 < v.position.latitude < -5 and 106 < v.position.longitude < 108
        if bus.reading is None or corridor.time_s - bus.reading.time_s > NO_DATA_S:
            assert not v.HasField("occupancy_status")
            continue
        name = gtfs_rt.VehiclePosition.OccupancyStatus.Name(v.occupancy_status)
        assert name == GTFS_RT[bus.reading.levels["bus"]]
        if bus.vehicle.tier == "T3":
            areas += 1
            assert [c.label for c in v.multi_carriage_details] == ["women", "mixed"]
        else:
            assert not v.multi_carriage_details
    assert areas


def test_an_old_reading_sends_no_occupancy():
    network = load_network(seed=7)
    network.run(3600)
    corridor = network.corridors[0]
    bus = next(b for b in corridor.buses if b.reading)
    bus.reading.time_s = corridor.time_s - NO_DATA_S - 1
    entity = next(e for e in parse(feed(network, now=0)).entity if e.id == bus.bus_id)
    assert not entity.vehicle.HasField("occupancy_status")


def test_the_route_serves_protobuf():
    # Entering the client runs the warm-up, which fills the routes with buses.
    with TestClient(app) as client:
        res = client.get("/gtfs-rt/vehicle-positions.pb")
        # A second request inside 15 s gets the same build.
        assert client.get("/gtfs-rt/vehicle-positions.pb").content == res.content
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/x-protobuf"
    assert parse(res.content).entity
