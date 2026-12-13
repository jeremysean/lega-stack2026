"""Corridor simulator for one Transjakarta route (SIMULATED DATA).

Models the bunching mechanism: a bus that meets more waiting riders dwells longer,
falls behind, and is caught by the next bus, which then runs emptier.
Each time a bus leaves a halte it produces an occupancy *reading*, the same thing the
real occupancy engine would produce from cabin camera frames.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parent.parent / "data"
ROUTES = DATA / "routes"
TRIPS = DATA / "brt_trips.json"
SETTINGS = DATA / "sim.json"
CORRIDOR_1 = ROUTES / "1-R07.json"

LEVELS = ["SEATS_AVAILABLE", "STANDING", "CROWDED", "FULL"]
# GTFS-Realtime OccupancyStatus each level maps to.
GTFS_RT = {
    "SEATS_AVAILABLE": "FEW_SEATS_AVAILABLE",
    "STANDING": "STANDING_ROOM_ONLY",
    "CROWDED": "CRUSHED_STANDING_ROOM_ONLY",
    "FULL": "FULL",
}

BASE_DWELL_S = 15.0
DWELL_PER_RIDER_S = 1.2
WOMEN_SHARE_OF_RIDERS = 0.5
WOMEN_PREFER_WOMEN_AREA = 0.6


@dataclass
class Reading:
    bus_id: str
    stop_index: int  # halte the bus just left
    time_s: float
    women: int
    mixed: int
    levels: dict[str, str]
    load_factor: float
    simulated: bool = True


@dataclass
class Bus:
    bus_id: str
    women: int = 0
    mixed: int = 0
    stop_index: int = 0  # current halte (dwelling) or last halte left (travelling)
    state: str = "dwell"  # "dwell" | "travel" | "done"
    remaining_s: float = 0.0
    reading: Reading | None = None

    @property
    def riders(self) -> int:
        return self.women + self.mixed


@dataclass
class Corridor:
    cfg: dict
    seed: int | str | None = None
    time_s: float = 0.0
    buses: list[Bus] = field(default_factory=list)
    waiting: list[float] = field(default_factory=list)
    next_dispatch_s: float = 0.0
    dispatched: int = 0
    # Time asked for but not yet stepped, because it was less than one step.
    carry_s: float = 0.0

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)
        self.stops = self.cfg["stops"]
        self.segments = self.cfg["segment_travel_s"]
        bus = self.cfg["bus"]
        self.capacity = bus["capacity"]
        self.women_cap = round(bus["capacity"] * bus["women_area_share"])
        self.mixed_cap = self.capacity - self.women_cap
        self.thresholds = self.cfg["level_thresholds"]
        self.waiting = [0.0] * len(self.stops)
        if len(self.segments) != len(self.stops) - 1:
            raise ValueError("segment_travel_s must have one entry per pair of consecutive stops")

    # ---------- levels ----------
    def level(self, load_factor: float) -> str:
        for name in ("SEATS_AVAILABLE", "STANDING", "CROWDED"):
            if load_factor <= self.thresholds[name]:
                return name
        return "FULL"

    def make_reading(self, bus: Bus) -> Reading:
        lf_w = bus.women / self.women_cap
        lf_m = bus.mixed / self.mixed_cap
        lf = bus.riders / self.capacity
        return Reading(
            bus_id=bus.bus_id,
            stop_index=bus.stop_index,
            time_s=self.time_s,
            women=bus.women,
            mixed=bus.mixed,
            levels={"women": self.level(lf_w), "mixed": self.level(lf_m), "bus": self.level(lf)},
            load_factor=round(lf, 2),
        )

    # ---------- dynamics ----------
    def _dispatch(self) -> None:
        self.dispatched += 1
        bus = Bus(bus_id=f"{self.cfg['source']['trip_id']}-{self.dispatched:03d}")
        self.buses.append(bus)
        self._arrive(bus)
        jitter = self.rng.uniform(-0.25, 0.25)
        self.next_dispatch_s = self.time_s + self.cfg["headway_s"] * (1 + jitter)

    def _arrive(self, bus: Bus) -> None:
        i = bus.stop_index
        stop = self.stops[i]
        alight_w = round(bus.women * stop["alight_share"])
        alight_m = round(bus.mixed * stop["alight_share"])
        bus.women -= alight_w
        bus.mixed -= alight_m
        boarded = 0
        while self.waiting[i] >= 1 and bus.riders < self.capacity:
            self.waiting[i] -= 1
            boarded += 1
            wants_women_area = (
                self.rng.random() < WOMEN_SHARE_OF_RIDERS
                and self.rng.random() < WOMEN_PREFER_WOMEN_AREA
            )
            if wants_women_area and bus.women < self.women_cap:
                bus.women += 1
            elif bus.mixed < self.mixed_cap:
                bus.mixed += 1
            elif bus.women < self.women_cap:
                bus.women += 1
        bus.state = "dwell"
        bus.remaining_s = BASE_DWELL_S + DWELL_PER_RIDER_S * (boarded + alight_w + alight_m)

    def _depart(self, bus: Bus) -> None:
        bus.reading = self.make_reading(bus)
        if bus.stop_index >= len(self.stops) - 1:
            bus.state = "done"
            return
        bus.state = "travel"
        bus.remaining_s = self.segments[bus.stop_index] * self.rng.uniform(0.9, 1.2)

    def step(self, dt: float = 1.0) -> None:
        self.time_s += dt
        for i, stop in enumerate(self.stops):
            rate = self.cfg.get("demand_scale", 1.0) * stop["board_per_min"] / 60.0
            self.waiting[i] += self.rng.uniform(0.5, 1.5) * rate * dt
        if self.time_s >= self.next_dispatch_s:
            self._dispatch()
        for bus in self.buses:
            if bus.state == "done":
                continue
            bus.remaining_s -= dt
            if bus.remaining_s > 0:
                continue
            if bus.state == "dwell":
                self._depart(bus)
            else:
                bus.stop_index += 1
                self._arrive(bus)
        self.buses = [b for b in self.buses if b.state != "done"]

    def run(self, seconds: float, dt: float = 1.0) -> None:
        # The API asks for LEGA_SPEED x 0.5 s per tick. Keep the remainder so short ticks add up.
        self.carry_s += seconds
        while self.carry_s >= dt:
            self.step(dt)
            self.carry_s -= dt

    # ---------- queries ----------
    def stop_index(self, stop_id: str) -> int:
        for i, s in enumerate(self.stops):
            if s["id"] == stop_id:
                return i
        raise KeyError(stop_id)

    def eta_s(self, bus: Bus, target: int) -> float:
        """Rough arrival estimate: remaining travel + nominal travel and dwell for stops in between."""
        if bus.state == "travel":
            eta = max(bus.remaining_s, 0)
            nxt = bus.stop_index + 1
        else:
            eta = max(bus.remaining_s, 0) + self.segments[bus.stop_index]
            nxt = bus.stop_index + 1
        for k in range(nxt, target):
            eta += 25 + self.segments[k]
        return eta

    def boards_at(self, stop_id: str) -> bool:
        # A regular trip ends at its last stop, so nobody can board there. A loop trip's last
        # stop is a real call on the way back to where it started.
        return self.stop_index(stop_id) < len(self.stops) - 1 or bool(self.cfg.get("loop", False))

    def arrivals(self, stop_id: str, limit: int = 3) -> list[dict]:
        target = self.stop_index(stop_id)
        if not self.boards_at(stop_id):
            return []
        out = []
        for bus in self.buses:
            # Only buses that have already left a halte before the target have a reading.
            if bus.reading is None or bus.stop_index >= target:
                continue
            r = bus.reading
            out.append(
                {
                    "route": self.cfg["route"],
                    "direction": f"Toward {self.stops[target]['toward']}",
                    "bus_id": bus.bus_id,
                    "eta_min": max(1, round(self.eta_s(bus, target) / 60)),
                    "stops_away": target - bus.stop_index,
                    "measured_at_stop": self.stops[r.stop_index]["name"],
                    "measured_ago_s": round(self.time_s - r.time_s),
                    "levels": r.levels,
                    "gtfs_rt": {k: GTFS_RT[v] for k, v in r.levels.items()},
                    "load_pct": {
                        "women": round(100 * r.women / self.women_cap),
                        "mixed": round(100 * r.mixed / self.mixed_cap),
                    },
                    "simulated": r.simulated,
                }
            )
        out.sort(key=lambda a: a["eta_min"])
        return out[:limit]

    def fleet(self) -> list[dict]:
        """Corridor view for the operator dashboard, with a simple bunching flag."""
        rows: list[dict[str, Any]] = []
        for bus in sorted(
            self.buses, key=lambda b: (b.stop_index, b.state == "travel"), reverse=True
        ):
            pos = bus.stop_index + (0.5 if bus.state == "travel" else 0.0)
            level = (
                bus.reading.levels["bus"] if bus.reading else self.level(bus.riders / self.capacity)
            )
            rows.append(
                {
                    "bus_id": bus.bus_id,
                    "position": pos,
                    "level": level,
                    "riders": bus.riders,
                    "simulated": True,
                }
            )
        # Bunching: two consecutive buses within one stop, leader at least two levels fuller.
        for lead, follow in pairwise(rows):
            gap = lead["position"] - follow["position"]
            diff = LEVELS.index(lead["level"]) - LEVELS.index(follow["level"])
            if gap <= 1.0 and diff >= 2:
                lead["bunching_alert"] = follow["bunching_alert"] = True
        return rows


@dataclass
class Network:
    """Every simulated corridor. A bus stop platform can be served by several of them."""

    corridors: list[Corridor]

    def __post_init__(self) -> None:
        self.serving: dict[str, list[Corridor]] = {}
        for c in self.corridors:
            for stop in c.stops:
                self.serving.setdefault(stop["id"], []).append(c)

    @property
    def time_s(self) -> float:
        return self.corridors[0].time_s

    def run(self, seconds: float) -> None:
        for c in self.corridors:
            c.run(seconds)

    def stop(self, stop_id: str) -> dict:
        c = self.serving[stop_id][0]
        return c.stops[c.stop_index(stop_id)]

    def stops(self) -> list[dict]:
        out = []
        for stop_id, corridors in self.serving.items():
            s = self.stop(stop_id)
            routes = sorted({c.cfg["route"] for c in corridors})
            out.append(
                {
                    "id": stop_id,
                    "name": s["name"],
                    "doors": s["doors"],
                    "routes": routes,
                    "lat": s["lat"],
                    "lon": s["lon"],
                }
            )
        return sorted(out, key=lambda s: (s["name"], s["doors"]))

    def trips(self, stop_id: str) -> list[dict]:
        """Route and direction of every trip a passenger can board at this platform."""
        return sorted(
            (
                {
                    "trip": c.cfg["source"]["trip_id"],
                    "route": c.cfg["route"],
                    "direction": f"Toward {c.stops[c.stop_index(stop_id)]['toward']}",
                }
                for c in self.serving[stop_id]
                if c.boards_at(stop_id)
            ),
            key=lambda t: (t["route"], t["direction"]),
        )

    def arrivals(self, stop_ids: list[str], limit: int = 5, trip: str | None = None) -> list[dict]:
        out = [
            a
            for stop_id in stop_ids
            for c in self.serving[stop_id]
            if trip is None or c.cfg["source"]["trip_id"] == trip
            for a in c.arrivals(stop_id, limit)
        ]
        # A loop bus can call at two of the platforms one screen covers. Show its first call.
        first: dict[str, dict] = {}
        for a in sorted(out, key=lambda a: a["eta_min"]):
            first.setdefault(a["bus_id"], a)
        return list(first.values())[:limit]

    def corridor(self, trip_id: str) -> Corridor:
        for c in self.corridors:
            if c.cfg["source"]["trip_id"] == trip_id:
                return c
        raise KeyError(trip_id)


def load_config(path: Path = CORRIDOR_1) -> dict:
    """Shared simulator settings, overridden by the route file."""
    settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
    return settings | json.loads(path.read_text(encoding="utf-8"))


def load_network(seed: int | None = None) -> Network:
    paths = sorted(ROUTES.glob("*.json"))
    return Network([Corridor(load_config(p), seed=f"{seed}-{p.stem}") for p in paths])
