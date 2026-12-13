"""Build the simulator's route files from the trips listed in data/brt_trips.json.

Run:  python -m lega.gtfs path/to/file_gtfs.zip

Stops, doors, travel times and headway come from the feed. Demand per stop is hand-set in an
existing route file and kept, or filled with placeholder values for a new route.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import zipfile
import zlib
from datetime import date
from itertools import pairwise
from pathlib import Path

from .sim import ROUTES, TRIPS

FEED_URL = "https://gtfs.transjakarta.co.id/files/file_gtfs.zip"
DEMAND_KEYS = ("board_per_min", "alight_share")
# Placeholder demand for routes nobody has tuned: passengers on board at the busiest point.
PEAK_LOAD = 35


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
        for f in _table(feed, "frequencies"):
            if f["trip_id"] in headways:
                headways[f["trip_id"]].append(int(f["headway_secs"]))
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


def placeholder_demand(route: dict) -> list[dict]:
    """Peak load near PEAK_LOAD at any headway and trip length, trip ends spread evenly."""
    n = len(route["stops"])
    # With trip ends spread evenly, the load peaks mid-route at about n / 4 stops of boardings.
    per_bus = PEAK_LOAD * 4 / n
    out = []
    for i, stop in enumerate(route["stops"]):
        # Busier and quieter stops, fixed per stop so the demo repeats.
        weight = 0.5 + (zlib.crc32(stop["id"].encode()) % 101) / 100
        board = per_bus * weight * 60 / route["headway_s"]
        out.append(
            {
                "board_per_min": round(board, 2) if i < n - 1 else 0.0,
                "alight_share": round(1 / (n - i), 2) if i > 0 else 0.0,
            }
        )
    return out


def merge(generated: dict, current: dict | None) -> dict:
    """Keep the hand-set fields of the current route file, by stop ID."""
    if current is None:
        demand = dict(
            zip((s["id"] for s in generated["stops"]), placeholder_demand(generated), strict=False)
        )
        kept = {}
        note = "Generated from the TJ GTFS feed (python -m lega.gtfs). Demand per stop is a placeholder."
    else:
        demand = {s["id"]: {k: s[k] for k in DEMAND_KEYS} for s in current["stops"]}
        missing = [s["name"] for s in generated["stops"] if s["id"] not in demand]
        if missing:
            raise ValueError(f"set board_per_min and alight_share for: {', '.join(missing)}")
        kept = {k: v for k, v in current.items() if k not in generated and k != "_note"}
        note = current.get("_note", "")
    stops = [s | demand[s["id"]] for s in generated["stops"]]
    return {"_note": note, **generated, "stops": stops, **kept}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("feed", type=Path, help="GTFS zip, for example file_gtfs.zip")
    args = parser.parse_args()
    trip_ids = json.loads(TRIPS.read_text(encoding="utf-8"))["trips"]
    ROUTES.mkdir(exist_ok=True)
    for generated in routes_from_feed(args.feed, trip_ids):
        path = ROUTES / f"{generated['source']['trip_id']}.json"
        current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        route = merge(generated, current)
        path.write_text(
            json.dumps(route, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
    print(f"{ROUTES}: {len(trip_ids)} routes")


if __name__ == "__main__":
    main()
