"""Build the simulator's route file from one trip of a GTFS feed.

Run:  python -m lega.gtfs path/to/file_gtfs.zip 1-R07

Stops, travel times and headway come from the feed. Demand per stop, demand_scale, bus and
level_thresholds are hand-set and carried over from the current route file.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import zipfile
from datetime import date
from itertools import pairwise
from pathlib import Path

from .sim import DATA

FEED_URL = "https://gtfs.transjakarta.co.id/files/file_gtfs.zip"
DEMAND_KEYS = ("board_per_min", "alight_share")


def _table(feed: zipfile.ZipFile, name: str) -> list[dict]:
    with feed.open(f"{name}.txt") as f:
        return list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")))


def _seconds(hms: str) -> int:
    # GTFS times pass 24:00:00 for trips that run after midnight.
    h, m, s = (int(x) for x in hms.split(":"))
    return h * 3600 + m * 60 + s


def route_from_feed(path: Path, trip_id: str) -> dict:
    with zipfile.ZipFile(path) as feed:
        trip = next((t for t in _table(feed, "trips") if t["trip_id"] == trip_id), None)
        if trip is None:
            raise KeyError(f"trip '{trip_id}' is not in the feed")
        route = next(r for r in _table(feed, "routes") if r["route_id"] == trip["route_id"])
        stops = {s["stop_id"]: s for s in _table(feed, "stops")}
        calls = sorted(
            (c for c in _table(feed, "stop_times") if c["trip_id"] == trip_id),
            key=lambda c: int(c["stop_sequence"]),
        )
        headways = [
            int(f["headway_secs"]) for f in _table(feed, "frequencies") if f["trip_id"] == trip_id
        ]
        feed_date = date(*feed.infolist()[0].date_time[:3]).isoformat()
    if not headways:
        raise ValueError(f"trip '{trip_id}' has no headway in frequencies.txt")

    out = []
    for c in calls:
        stop = stops[c["stop_id"]]
        station = stops.get(stop["parent_station"], stop)
        out.append(
            {
                "id": stop["stop_id"],
                "station_id": station["stop_id"],
                "name": station["stop_name"],
                "lat": float(stop["stop_lat"]),
                "lon": float(stop["stop_lon"]),
            }
        )
    return {
        "route": route["route_short_name"],
        "name": route["route_long_name"],
        "direction": f"Toward {trip['trip_headsign']}",
        "source": {"feed": FEED_URL, "feed_date": feed_date, "trip_id": trip_id},
        "headway_s": min(headways),
        "stops": out,
        "segment_travel_s": [
            _seconds(b["arrival_time"]) - _seconds(a["departure_time"]) for a, b in pairwise(calls)
        ],
    }


def merge(generated: dict, current: dict) -> dict:
    """Keep the hand-set fields of the current route file, by stop ID."""
    demand = {s["id"]: {k: s[k] for k in DEMAND_KEYS} for s in current["stops"] if "id" in s}
    missing = [s["name"] for s in generated["stops"] if s["id"] not in demand]
    if missing:
        raise ValueError(f"set board_per_min and alight_share for: {', '.join(missing)}")
    kept = {k: v for k, v in current.items() if k not in generated and k != "_note"}
    stops = [s | demand[s["id"]] for s in generated["stops"]]
    return {
        "_note": "Stops, travel times and headway come from the TJ GTFS feed (python -m lega.gtfs). Demand per stop, demand_scale, bus and level_thresholds are hand-set placeholders.",
        **generated,
        "stops": stops,
        **kept,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("feed", type=Path, help="GTFS zip, for example file_gtfs.zip")
    parser.add_argument("trip_id", help="trip to follow, for example 1-R07")
    parser.add_argument("--out", type=Path, default=DATA)
    args = parser.parse_args()
    current = json.loads(args.out.read_text(encoding="utf-8"))
    route = merge(route_from_feed(args.feed, args.trip_id), current)
    args.out.write_text(json.dumps(route, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{args.out}: {len(route['stops'])} stops, headway {route['headway_s']} s")


if __name__ == "__main__":
    main()
