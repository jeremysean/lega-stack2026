"""Shared data contract between the engine side and the app side.

Changes here need approval from both developers (CONTRIBUTING.md).
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Level = Literal["SEATS_AVAILABLE", "STANDING", "CROWDED", "FULL"]
Area = Literal["women", "mixed"]
BusType = Literal["SB", "MB", "AB", "MAXI", "LE"]
# T3 layout calibrated, T2 bus type known, T1 door counts only, T0 nothing usable (plan section 3.6).
Tier = Literal["T0", "T1", "T2", "T3"]
Confidence = Literal["high", "medium", "low"]
Phase = Literal["departure", "arrival"]


class _Contract(BaseModel):
    """Base for every contract model: unknown fields are rejected and instances are immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class AreaCount(_Contract):
    """Passenger count and level for one area of a bus (women or mixed), part of a T3 Reading."""

    area: Area
    passengers: int = Field(ge=0)
    load_factor: float = Field(ge=0)
    level: Level


class Reading(_Contract):
    """One measurement of one bus at one stop. Key: vehicle_id, trip_id, trip_started_at, stop_sequence, phase.

    trip_id and stop_id are GTFS IDs from the TJ feed. stop_id is the platform the bus called at.
    trip_started_at tells runs of the same trip apart, since trip_id repeats every run and
    simulated vehicle IDs restart at each simulator start.
    """

    vehicle_id: str = Field(min_length=1)
    trip_id: str = Field(min_length=1)
    trip_started_at: AwareDatetime
    stop_id: str = Field(min_length=1)
    stop_sequence: int = Field(ge=0)
    phase: Phase
    passengers: int = Field(ge=0)
    load_factor: float = Field(ge=0)
    level: Level
    areas: tuple[AreaCount, ...] = ()
    tier: Literal["T1", "T2", "T3"]
    confidence: Confidence
    model_version: str | None = None
    profile_version: str | None = None
    measured_at: AwareDatetime
    simulated: bool

    @model_validator(mode="after")
    def _check_tier(self) -> Reading:
        if self.measured_at < self.trip_started_at:
            raise ValueError("measured_at is before trip_started_at")
        if self.tier == "T3":
            if sorted(a.area for a in self.areas) != ["mixed", "women"]:
                raise ValueError("a T3 reading has exactly one women and one mixed area")
            if sum(a.passengers for a in self.areas) != self.passengers:
                raise ValueError("area passengers must add up to passengers")
            if self.profile_version is None:
                raise ValueError("a T3 reading needs profile_version")
        elif self.areas:
            raise ValueError("only a T3 reading has areas")
        if self.tier != "T1" and self.model_version is None:
            raise ValueError("a camera reading needs model_version")
        return self


class Vehicle(_Contract):
    """One bus in the fleet: its type, camera layout and how well the engine can measure it (tier)."""

    vehicle_id: str = Field(min_length=1)
    bus_type: BusType
    layout_id: str | None = None
    tier: Tier
    simulated: bool

    @model_validator(mode="after")
    def _check_layout(self) -> Vehicle:
        if self.tier == "T3" and self.layout_id is None:
            raise ValueError("a T3 vehicle needs layout_id")
        return self


class Arrival(_Contract):
    """A bus coming to stop_id. reading and measured_at_stop are None when there is no recent data.

    stop_id is a GTFS platform ID, one door group of a bus stop. direction is where the bus
    heads next from that platform, so a loop route shows a different one on each side.
    measured_at_stop is the name of the stop where reading was taken, for "Measured at Karet".
    """

    vehicle_id: str = Field(min_length=1)
    route_id: str = Field(min_length=1)
    trip_id: str = Field(min_length=1)
    stop_id: str = Field(min_length=1)
    direction: str = Field(min_length=1)
    bus_type: BusType
    eta_s: int = Field(ge=0)
    stops_away: int = Field(ge=0)
    reading: Reading | None
    measured_at_stop: str | None = Field(default=None, min_length=1)
    simulated: bool

    @model_validator(mode="after")
    def _check_measured_at_stop(self) -> Arrival:
        if (self.reading is None) != (self.measured_at_stop is None):
            raise ValueError("measured_at_stop is set exactly when reading is set")
        return self


class ArrivalBoard(_Contract):
    """Response for the arrivals at one platform.

    generated_at is on the same clock as Reading.measured_at, which runs ahead of real time
    in the simulator. Clients work out "1 min ago" from these two, never from their own clock.
    stop_name and doors are for the screen header. doors comes from GTFS platform_code
    ("A-B-C" becomes ("A", "B", "C")) and is empty for the platforms that have no code.
    """

    stop_id: str = Field(min_length=1)
    stop_name: str = Field(min_length=1)
    doors: tuple[Annotated[str, Field(min_length=1)], ...]
    generated_at: AwareDatetime
    arrivals: tuple[Arrival, ...]
    simulated: bool


class LevelInfo(_Contract):
    """How a screen shows one level: its bar count and the matching GTFS-Realtime OccupancyStatus."""

    id: Level
    bars: int = Field(ge=1, le=4)
    gtfs_rt: str


class BusTypeCapacity(_Contract):
    """Seats, hand grips and capacity of one bus type (TJ PPID answer). Level cutoffs follow from them."""

    seats: int = Field(gt=0)
    hand_grips: int = Field(ge=0)
    capacity: int = Field(gt=0)

    @property
    def upper_bounds(self) -> dict[Level, float]:
        # Exclusive load-factor cutoffs, kept unrounded: a rounded 0.45 for 29 / 65 showed a bus with
        # every seat taken as SEATS_AVAILABLE. The STANDING cutoff at half the hand grips is our choice.
        return {
            "SEATS_AVAILABLE": self.seats / self.capacity,
            "STANDING": (self.seats + self.hand_grips / 2) / self.capacity,
            "CROWDED": 1.0,
        }

    def level(self, load_factor: float) -> Level:
        for name, bound in self.upper_bounds.items():
            if load_factor < bound:
                return name
        return "FULL"


class Levels(_Contract):
    """The level scale and per-bus-type capacities, loaded from data/levels.json and served at /api/levels."""

    source: str
    rule: str
    levels: tuple[LevelInfo, ...]
    bus_types: dict[BusType, BusTypeCapacity]
