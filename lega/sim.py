"""Corridor simulator for one Transjakarta route (SIMULATED DATA).

Models the bunching mechanism: a bus that meets more waiting riders dwells longer,
falls behind, and is caught by the next bus, which then runs emptier.
Each time a bus leaves a bus stop it produces an occupancy *reading*, the same thing the
real occupancy engine would produce from cabin camera frames.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

from . import models
from .models import Phase
from .registry import Registry, SimVehicle, default_registry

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
    stop_index: int  # bus stop the bus just left
    time_s: float
    women: int
    mixed: int
    levels: dict[str, str]
    load_factor: float
    simulated: bool = True
    model_version: str | None = None  # set when the engine measured it, None for simulator truth


@dataclass(frozen=True)
class StopEvent:
    """A bus at a stop: the event that triggers a capture. women and mixed are the simulated truth.

    phase "arrival": the doors open, before anyone alights. phase "departure": the doors have closed.
    """

    phase: Phase
    vehicle: SimVehicle
    trip_id: str
    stop_id: str
    stop_sequence: int
    women: int
    mixed: int
    trip_started_s: float
    time_s: float


@dataclass
class Bus:
    bus_id: str
    vehicle: SimVehicle
    started_s: float
    women: int = 0
    mixed: int = 0
    stop_index: int = 0  # current bus stop (dwelling) or last bus stop left (travelling)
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
    registry: Registry = field(default_factory=default_registry)
    on_arrival: list[Callable[[StopEvent], None]] = field(default_factory=list)
    on_departure: list[Callable[[StopEvent], None]] = field(default_factory=list)
    # Time asked for but not yet stepped, because it was less than one step.
    carry_s: float = 0.0
    # True once the capture worker measures this corridor: departures then wait for apply().
    engine: bool = False

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)
        self.stops = self.cfg["stops"]
        self.segments = self.cfg["segment_travel_s"]
        self.waiting = [0.0] * len(self.stops)
        if len(self.segments) != len(self.stops) - 1:
            raise ValueError("segment_travel_s must have one entry per pair of consecutive stops")

    # ---------- levels ----------
    def make_reading(self, bus: Bus) -> Reading:
        v = bus.vehicle
        lf = bus.riders / v.capacity
        whole = v.level(lf)
        # Only T3 has a level per area. T2 has one level for the whole bus, as in apply().
        t3 = v.tier == "T3"
        return Reading(
            bus_id=bus.bus_id,
            stop_index=bus.stop_index,
            time_s=self.time_s,
            women=bus.women,
            mixed=bus.mixed,
            levels={
                "women": v.area_level("women", bus.women) if t3 else whole,
                "mixed": v.area_level("mixed", bus.mixed) if t3 else whole,
                "bus": whole,
            },
            load_factor=round(lf, 2),
        )

    # ---------- dynamics ----------
    def _dispatch(self) -> None:
        self.dispatched += 1
        bus_id = f"{self.cfg['source']['trip_id']}-{self.dispatched:03d}"
        bus = Bus(
            bus_id, self.registry.new_vehicle(bus_id, self.cfg["route"], self.rng), self.time_s
        )
        self.buses.append(bus)
        self._arrive(bus)
        jitter = self.rng.uniform(-0.25, 0.25)
        self.next_dispatch_s = self.time_s + self.cfg["headway_s"] * (1 + jitter)

    def _event(self, bus: Bus, phase: Phase) -> StopEvent:
        return StopEvent(
            phase=phase,
            vehicle=bus.vehicle,
            trip_id=self.cfg["source"]["trip_id"],
            stop_id=self.stops[bus.stop_index]["id"],
            stop_sequence=bus.stop_index,
            women=bus.women,
            mixed=bus.mixed,
            trip_started_s=bus.started_s,
            time_s=self.time_s,
        )

    def _terminus(self, i: int) -> bool:
        return i >= len(self.stops) - 1 and not self.cfg.get("loop", False)

    def _arrive(self, bus: Bus) -> None:
        i = bus.stop_index
        stop = self.stops[i]
        # Counted before anyone alights. Sent once the bus state is final, so a failing handler
        # can't leave the bus between stops.
        event = self._event(bus, "arrival")
        alight_w = round(bus.women * stop["alight_share"])
        alight_m = round(bus.mixed * stop["alight_share"])
        bus.women -= alight_w
        bus.mixed -= alight_m
        boarded = 0
        v = bus.vehicle
        while self.waiting[i] >= 1 and bus.riders < v.capacity:
            self.waiting[i] -= 1
            boarded += 1
            wants_women_area = (
                self.rng.random() < WOMEN_SHARE_OF_RIDERS
                and self.rng.random() < WOMEN_PREFER_WOMEN_AREA
            )
            if wants_women_area and bus.women < v.women_cap:
                bus.women += 1
            elif bus.mixed < v.mixed_cap:
                bus.mixed += 1
            elif bus.women < v.women_cap:
                bus.women += 1
        bus.state = "dwell"
        bus.remaining_s = BASE_DWELL_S + DWELL_PER_RIDER_S * (boarded + alight_w + alight_m)
        # A new bus is empty at its first stop, and nobody waits for a regular trip at its last.
        if i > 0 and not self._terminus(i):
            for handler in self.on_arrival:
                handler(event)

    def apply(self, r: models.Reading, time_s: float) -> None:
        """Show an engine reading on its bus unless the bus is gone or shows a newer stop."""
        bus = next((b for b in self.buses if b.vehicle.vehicle_id == r.vehicle_id), None)
        if bus is None or (bus.reading and bus.reading.stop_index > r.stop_sequence):
            return
        v = bus.vehicle
        levels: dict[str, str]
        if r.areas:
            women = next(a for a in r.areas if a.area == "women")
            mixed = next(a for a in r.areas if a.area == "mixed")
            counts = (women.passengers, mixed.passengers)
            levels = {"women": women.level, "mixed": mixed.level, "bus": r.level}
        else:
            # T2 has one level for the whole bus. Both areas show it, split by floor share.
            w = round(r.passengers * v.women_cap / v.capacity)
            counts = (w, r.passengers - w)
            levels = {"women": r.level, "mixed": r.level, "bus": r.level}
        bus.reading = Reading(
            bus_id=bus.bus_id,
            stop_index=r.stop_sequence,
            time_s=time_s,
            women=counts[0],
            mixed=counts[1],
            levels=levels,
            load_factor=r.load_factor,
            simulated=r.simulated,
            model_version=r.model_version,
        )

    def _depart(self, bus: Bus) -> None:
        if not self.engine:
            bus.reading = self.make_reading(bus)
        event = self._event(bus, "departure")
        if bus.stop_index >= len(self.stops) - 1:
            bus.state = "done"
        else:
            bus.state = "travel"
            bus.remaining_s = self.segments[bus.stop_index] * self.rng.uniform(0.9, 1.2)
        # Everyone leaves at a regular trip's last stop, so there is nothing to measure.
        if not self._terminus(bus.stop_index):
            for handler in self.on_departure:
                handler(event)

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
            # Only buses that have already left a bus stop before the target have a reading.
            if bus.reading is None or bus.stop_index >= target:
                continue
            r = bus.reading
            out.append(
                {
                    "route": self.cfg["route"],
                    "stop_id": stop_id,
                    "direction": f"Toward {self.stops[target]['toward']}",
                    "bus_id": bus.bus_id,
                    "eta_min": max(1, round(self.eta_s(bus, target) / 60)),
                    "stops_away": target - bus.stop_index,
                    "measured_at_stop": self.stops[r.stop_index]["name"],
                    "measured_ago_s": round(self.time_s - r.time_s),
                    "levels": r.levels,
                    "gtfs_rt": {k: GTFS_RT[v] for k, v in r.levels.items()},
                    "load_pct": {
                        "women": round(100 * r.women / bus.vehicle.women_cap),
                        "mixed": round(100 * r.mixed / bus.vehicle.mixed_cap),
                    },
                    "bus_type": bus.vehicle.bus_type,
                    "tier": bus.vehicle.tier,
                    "model_version": r.model_version,
                    "simulated": r.simulated,
                }
            )
        out.sort(key=lambda a: a["eta_min"])
        return out[:limit]

    def live_buses(self) -> list[dict]:
        """Every bus of the trip with the levels of its last reading, for the passenger route view."""
        return [
            {
                "bus_id": bus.bus_id,
                "position": bus.stop_index + (0.5 if bus.state == "travel" else 0.0),
                "bus_type": bus.vehicle.bus_type,
                "tier": bus.vehicle.tier,
                "levels": bus.reading.levels if bus.reading else None,
                "measured_ago_s": round(self.time_s - bus.reading.time_s) if bus.reading else None,
            }
            for bus in self.buses
        ]

    def fleet(self) -> list[dict]:
        """Corridor view for the operator monitor, with a simple bunching flag."""
        rows: list[dict[str, Any]] = []
        for bus in sorted(
            self.buses, key=lambda b: (b.stop_index, b.state == "travel"), reverse=True
        ):
            pos = bus.stop_index + (0.5 if bus.state == "travel" else 0.0)
            r = bus.reading
            # Without the engine the simulator is the measurement. With it, a bus has no level
            # until the engine reads it, so the monitor never shows truth as a measurement.
            if r:
                level = r.levels["bus"]
            elif self.engine:
                level = None
            else:
                level = bus.vehicle.level(bus.riders / bus.vehicle.capacity)
            rows.append(
                {
                    "bus_id": bus.bus_id,
                    "position": pos,
                    "level": level,
                    "riders": bus.riders,
                    "bus_type": bus.vehicle.bus_type,
                    "bus_model": bus.vehicle.bus_model,
                    "tier": bus.vehicle.tier,
                    "confidence": bus.vehicle.confidence,
                    "measured_at_stop": self.stops[r.stop_index]["name"] if r else None,
                    "measured_ago_s": round(self.time_s - r.time_s) if r else None,
                    "model_version": r.model_version if r else None,
                    "simulated": True,
                }
            )
        # Bunching: two consecutive buses within one stop, leader at least two levels fuller.
        for lead, follow in pairwise(rows):
            if lead["level"] is None or follow["level"] is None:
                continue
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

    def apply(self, r: models.Reading, epoch: datetime) -> None:
        """An engine reading, timed by the clock whose simulated second 0 is `epoch`."""
        self.corridor(r.trip_id).apply(r, (r.measured_at - epoch).total_seconds())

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
