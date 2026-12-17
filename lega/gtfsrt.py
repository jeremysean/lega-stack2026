"""GTFS-Realtime VehiclePositions feed (plan item 6, #40), the standard transit apps already read.

One entity per simulated bus: where it is, how full it is, and for a T3 bus how full each area is.
A bus with no reading in the last 15 minutes carries no occupancy, as on the screens. The bus label
starts with SIM because the feed has no field that says the data is simulated.
"""

from __future__ import annotations

from google.transit import gtfs_realtime_pb2 as gtfs_rt

from .sim import GTFS_RT, Bus, Corridor, Network

# The same age at which the passenger screens show "No data".
NO_DATA_S = 900
Vehicle = gtfs_rt.VehiclePosition


def feed(network: Network, now: int) -> bytes:
    """The whole fleet at `now`, a POSIX time, as a serialised FeedMessage."""
    message = gtfs_rt.FeedMessage()
    message.header.gtfs_realtime_version = "2.0"
    message.header.incrementality = gtfs_rt.FeedHeader.FULL_DATASET
    message.header.timestamp = now
    for corridor in network.corridors:
        for bus in corridor.buses:
            entity = message.entity.add()
            entity.id = bus.bus_id
            _vehicle(entity.vehicle, corridor, bus, now)
    return message.SerializeToString()


def _vehicle(v: gtfs_rt.VehiclePosition, corridor: Corridor, bus: Bus, now: int) -> None:
    v.trip.trip_id = corridor.cfg["source"]["trip_id"]
    v.vehicle.id = bus.bus_id
    v.vehicle.label = f"SIM {bus.bus_id}"
    v.timestamp = now

    here = corridor.stops[bus.stop_index]
    if bus.state == "travel":
        ahead = corridor.stops[bus.stop_index + 1]
        # Straight line between the two stops. The leg takes 0.9 to 1.2 times its nominal time.
        done = min(max(1 - bus.remaining_s / corridor.segments[bus.stop_index], 0), 1)
        v.position.latitude = here["lat"] + (ahead["lat"] - here["lat"]) * done
        v.position.longitude = here["lon"] + (ahead["lon"] - here["lon"]) * done
        v.stop_id, v.current_status = ahead["id"], Vehicle.IN_TRANSIT_TO
    else:
        v.position.latitude, v.position.longitude = here["lat"], here["lon"]
        v.stop_id, v.current_status = here["id"], Vehicle.STOPPED_AT

    r = bus.reading
    if r is None or corridor.time_s - r.time_s > NO_DATA_S:
        return
    v.occupancy_status = _status(r.levels["bus"])
    v.occupancy_percentage = round(r.load_factor * 100)
    if bus.vehicle.tier != "T3":
        return
    # The women's area is the front of the bus, so it is the first carriage.
    areas = (
        ("women", r.women, bus.vehicle.women_cap),
        ("mixed", r.mixed, bus.vehicle.mixed_cap),
    )
    for sequence, (area, riders, capacity) in enumerate(areas, start=1):
        carriage = v.multi_carriage_details.add()
        carriage.label = area
        carriage.carriage_sequence = sequence
        carriage.occupancy_status = _status(r.levels[area])
        carriage.occupancy_percentage = round(100 * riders / capacity)


def _status(level: str):
    return Vehicle.OccupancyStatus.Value(GTFS_RT[level])
