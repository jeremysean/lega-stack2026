"""Build the simulator's route files from the trips listed in data/brt_trips.json.

Run:  python -m lega.gtfs path/to/file_gtfs.zip

Stops, doors, travel times and headway come from the feed. Demand per stop is hand-set in an
existing route file and kept. Otherwise it is generated: each route carries its share of its
corridor's daily passengers (data/corridor_passengers.json), spread over stops by placeholder weights.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import zipfile
import zlib
from datetime import date
from itertools import pairwise
from pathlib import Path

from .registry import default_registry
from .sim import DATA, ROUTES, TRIPS

FEED_URL = "https://gtfs.transjakarta.co.id/files/file_gtfs.zip"
DEMAND_KEYS = ("board_per_min", "alight_share")
CORRIDOR_PASSENGERS = DATA / "corridor_passengers.json"
# Placeholder demand for routes nobody has tuned: passengers on board at the busiest point.
PEAK_LOAD = 35
# Highest peak load a generated route may plan for, as a share of its fleet's mean capacity.
# Above it, waiting queues grow faster than buses clear them and every bus reads FULL.
MAX_PEAK_SHARE = 0.5
# Note of a route file whose demand this module generated, so a rebuild may replace it.
GENERATED_NOTE = (
    "Generated from the TJ GTFS feed (python -m lega.gtfs). Boardings per trip follow the "
    "corridor's TJ passengers per trip, scaled to peak. Demand per stop is a placeholder."
)
# Every generated note starts like this, older wordings included.
GENERATED_PREFIX = "Generated from the TJ GTFS feed"


def _table(feed: zipfile.ZipFile, name: str) -> list[dict]:
    with feed.open(f"{name}.txt") as f:
        return list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")))


def _seconds(hms: str) -> int:
    # GTFS times pass 24:00:00 for trips that run after midnight.
    h, m, s = (int(x) for x in hms.split(":"))
    return h * 3600 + m * 60 + s


def routes_from_feed(path: Path, trip_ids: list[str]) -> list[dict]:
    with zipfile.ZipFile(path) as feed:
        trips = {t["trip_id"]: t for t in _table(feed, "trips")}
        routes = {r["route_id"]: r for r in _table(feed, "routes")}
        stops = {s["stop_id"]: s for s in _table(feed, "stops")}
        calls: dict[str, list[dict]] = {t: [] for t in trip_ids}
        for c in _table(feed, "stop_times"):
            if c["trip_id"] in calls:
                calls[c["trip_id"]].append(c)
        headways: dict[str, list[int]] = {t: [] for t in trip_ids}
        trips_per_day = dict.fromkeys(trip_ids, 0.0)
        for f in _table(feed, "frequencies"):
            if f["trip_id"] in headways:
                headway = int(f["headway_secs"])
                headways[f["trip_id"]].append(headway)
                span = _seconds(f["end_time"]) - _seconds(f["start_time"])
                trips_per_day[f["trip_id"]] += span / headway
        feed_date = date(*feed.infolist()[0].date_time[:3]).isoformat()

    out = []
    for trip_id in trip_ids:
        if trip_id not in trips:
            raise KeyError(f"trip '{trip_id}' is not in the feed")
        if not headways[trip_id]:
            raise ValueError(f"trip '{trip_id}' has no headway in frequencies.txt")
        trip = trips[trip_id]
        seq = sorted(calls[trip_id], key=lambda c: int(c["stop_sequence"]))
        if len(seq) < 2:
            raise ValueError(f"trip '{trip_id}' has fewer than 2 calls in stop_times.txt")
        trip_stops = [_stop(stops, c["stop_id"]) for c in seq]
        # A loop trip ends at the station it started from, at times on another platform. Its
        # last call adds nothing for passengers waiting.
        loop = trip_stops[0]["station_id"] == trip_stops[-1]["station_id"]
        if loop:
            seq, trip_stops = seq[:-1], trip_stops[:-1]
        route = routes[trip["route_id"]]
        for stop, toward in zip(
            trip_stops, _toward(trip_stops, trip["trip_headsign"], loop), strict=True
        ):
            stop["toward"] = toward
        out.append(
            {
                "route": route["route_short_name"],
                "name": route["route_long_name"],
                "direction": f"Toward {trip['trip_headsign']}",
                "loop": loop,
                "source": {"feed": FEED_URL, "feed_date": feed_date, "trip_id": trip_id},
                "headway_s": min(headways[trip_id]),
                "trips_per_day": round(trips_per_day[trip_id], 1),
                "stops": trip_stops,
                "segment_travel_s": [
                    _seconds(b["arrival_time"]) - _seconds(a["departure_time"])
                    for a, b in pairwise(seq)
                ],
            }
        )
    return out


def _stop(stops: dict, stop_id: str) -> dict:
    stop = stops[stop_id]
    station = stops.get(stop["parent_station"], stop)
    return {
        "id": stop_id,
        "station_id": station["stop_id"],
        "name": station["stop_name"],
        "doors": stop.get("platform_code", ""),
        "lat": float(stop["stop_lat"]),
        "lon": float(stop["stop_lon"]),
    }


def _toward(stops: list[dict], headsign: str, loop: bool) -> list[str]:
    """Where the bus heads next from each stop, as a passenger waiting there reads it."""
    if not loop:
        return [headsign] * len(stops)
    # A loop runs out to its farthest stop and back to where it started.
    o = stops[0]
    far = max(
        range(len(stops)),
        key=lambda i: (stops[i]["lat"] - o["lat"]) ** 2 + (stops[i]["lon"] - o["lon"]) ** 2,
    )
    return [stops[far]["name"] if i < far else o["name"] for i in range(len(stops))]


def corridor_of(route: str) -> int:
    """TJ corridor ('Group Rute') of a BRT route: the number in its name, so 9A -> 9, L13E -> 13."""
    m = re.search(r"\d+", route)
    if m is None:
        raise ValueError(f"route '{route}' has no corridor number")
    return int(m.group())


def daily_passengers(table: dict) -> dict[int, float]:
    """Average passengers per day per corridor over the months in data/corridor_passengers.json."""
    days = sum(m["days"] for m in table["months"].values())
    total: dict[int, float] = {}
    for month in table["months"].values():
        for corridor, n in month["corridors"].items():
            total[int(corridor)] = total.get(int(corridor), 0) + n
    return {c: n / days for c, n in total.items()}


def boardings_per_trip(routes: list[dict], per_day: dict[int, float]) -> dict[str, float]:
    """Each route's boardings per trip, from its corridor's TJ passengers per trip."""
    # TJ's daily totals set the ratio between corridors. The simulator runs peak headways all
    # day, so a daily average would show peak buses nearly empty: the trip-weighted network
    # average is set to the PEAK_LOAD placeholder instead. Variants (9, 9A, ...) share their
    # corridor per trip. TJ counts per corridor only, so the split below that is our assumption.
    trips: dict[int, float] = {}
    for r in routes:
        c = corridor_of(r["route"])
        trips[c] = trips.get(c, 0.0) + r["trips_per_day"]
    counted = {c: t for c, t in trips.items() if c in per_day and t > 0}
    if not counted:
        return {}
    # Square root: corridor 1 carries 4.3 times corridor 4's passengers per trip, but buses
    # on both run full at peak. Raw ratios push the busiest routes past what their buses carry.
    per_trip = {c: (per_day[c] / t) ** 0.5 for c, t in counted.items()}
    mean = sum(per_trip[c] * t for c, t in counted.items()) / sum(counted.values())
    scale = PEAK_LOAD * 4 / mean
    out = {}
    for r in routes:
        c = corridor_of(r["route"])
        if c in counted:
            out[r["source"]["trip_id"]] = per_trip[c] * scale
    return out


def placeholder_demand(route: dict, boardings: float = PEAK_LOAD * 4) -> list[dict]:
    """`boardings` passengers board each bus over its trip, trip ends spread evenly."""
    # With trip ends spread evenly, the load peaks mid-route at about a quarter of the boardings.
    stops = route["stops"]
    n = len(stops)
    # Busier and quieter stops, fixed per stop so the demo repeats. Nobody boards at the last stop.
    weights = [0.5 + (zlib.crc32(s["id"].encode()) % 101) / 100 for s in stops[:-1]]
    total = sum(weights) or 1.0
    out = []
    for i in range(n):
        board = boardings * weights[i] / total * 60 / route["headway_s"] if i < n - 1 else 0.0
        out.append(
            {
                "board_per_min": round(board, 2),
                "alight_share": round(1 / (n - i), 2) if i > 0 else 0.0,
            }
        )
    return out


def merge(generated: dict, current: dict | None, boardings: float | None = None) -> dict:
    """Keep the hand-set fields of the current route file, by stop ID."""
    # A new route, or one whose demand this module generated (note prefix), gets generated demand.
    if current is None or current.get("_note", "").startswith(GENERATED_PREFIX):
        per_trip = PEAK_LOAD * 4 if boardings is None else boardings
        demand = dict(
            zip(
                (s["id"] for s in generated["stops"]),
                placeholder_demand(generated, per_trip),
                strict=False,
            )
        )
        kept = {}
        note = GENERATED_NOTE
    else:
        demand = {s["id"]: {k: s[k] for k in DEMAND_KEYS} for s in current["stops"]}
        missing = [s["name"] for s in generated["stops"] if s["id"] not in demand]
        if missing:
            raise ValueError(f"set board_per_min and alight_share for: {', '.join(missing)}")
        kept = {k: v for k, v in current.items() if k not in generated and k != "_note"}
        note = current.get("_note", "")
    stops = [s | demand[s["id"]] for s in generated["stops"]]
    return {"_note": note, **generated, "stops": stops, **kept}


def capped(route: dict, boardings: float | None) -> float | None:
    """`boardings` limited to what the route's fleet carries at MAX_PEAK_SHARE of capacity."""
    if boardings is None:
        return None
    return min(boardings, 4 * MAX_PEAK_SHARE * default_registry().mean_capacity(route["route"]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("feed", type=Path, help="GTFS zip, for example file_gtfs.zip")
    args = parser.parse_args()
    trip_ids = json.loads(TRIPS.read_text(encoding="utf-8"))["trips"]
    per_day = daily_passengers(json.loads(CORRIDOR_PASSENGERS.read_text(encoding="utf-8")))
    ROUTES.mkdir(exist_ok=True)
    generated_routes = routes_from_feed(args.feed, trip_ids)
    boardings = boardings_per_trip(generated_routes, per_day)
    for generated in generated_routes:
        trip_id = generated["source"]["trip_id"]
        path = ROUTES / f"{trip_id}.json"
        current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        route = merge(generated, current, capped(generated, boardings.get(trip_id)))
        path.write_text(
            json.dumps(route, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
    print(f"{ROUTES}: {len(trip_ids)} routes")


if __name__ == "__main__":
    main()
