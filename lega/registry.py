"""Bus registry: camera layouts, bus models and the simulated fleet (plan section 3.6).

A bus with a calibrated layout (a layout with an engine profile) reads at tier T3, with a level
per area. Any other bus of a known type reads at T2, one level for the whole bus.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from .models import BusType, BusTypeCapacity, Confidence, Level, Levels, Tier, Vehicle

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "registry.json"
LEVELS = ROOT / "data" / "levels.json"


class _Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AreaCapacity(_Entry):
    """Seats, hand grips and capacity of one area, kept unrounded like the bus type cutoffs."""

    seats: float = Field(gt=0)
    hand_grips: float = Field(ge=0)
    capacity: float = Field(gt=0)

    def level(self, passengers: float) -> Level:
        if passengers < self.seats:
            return "SEATS_AVAILABLE"
        if passengers < self.seats + self.hand_grips / 2:
            return "STANDING"
        return "CROWDED" if passengers < self.capacity else "FULL"


class Areas(_Entry):
    women: AreaCapacity
    mixed: AreaCapacity


class Layout(_Entry):
    bus_type: BusType
    cameras: int = Field(ge=1)
    profile: str | None
    visibility: float = Field(gt=0, le=1)
    areas: Areas
    source: str


class BusModel(_Entry):
    name: str
    bus_type: BusType
    layout: str | None


class FleetMix(_Entry):
    note: str
    default: dict[str, PositiveInt]
    routes: dict[str, dict[str, PositiveInt]]


class RegistryFile(_Entry):
    note: str
    default_women_area_share: float = Field(gt=0, lt=1)
    default_cameras: int = Field(ge=1)
    default_visibility: float = Field(gt=0, le=1)
    default_note: str
    layouts: dict[str, Layout]
    bus_models: dict[str, BusModel]
    fleet_mix: FleetMix


@dataclass(frozen=True)
class SimVehicle:
    vehicle_id: str
    bus_model: str
    bus_type: BusType
    layout_id: str | None
    tier: Tier
    capacity: int
    women_cap: int
    type_capacity: BusTypeCapacity
    areas: Areas
    cameras: int
    visibility: float
    profile: str | None

    @property
    def confidence(self) -> Confidence:
        # A calibrated layout gives a level per area, so T3 rates higher than one level per bus.
        return "high" if self.tier == "T3" else "medium"

    @property
    def mixed_cap(self) -> int:
        return math.ceil(self.areas.mixed.capacity)

    def level(self, load_factor: float) -> Level:
        return self.type_capacity.level(load_factor)

    def area_level(self, area: Literal["women", "mixed"], passengers: float) -> Level:
        return getattr(self.areas, area).level(passengers)

    def contract(self) -> Vehicle:
        return Vehicle(
            vehicle_id=self.vehicle_id,
            bus_type=self.bus_type,
            layout_id=self.layout_id,
            tier=self.tier,
            simulated=True,
        )


class Registry:
    # Profile files are not checked here: the public image ships without engine/ (.dockerignore).
    def __init__(self, raw: RegistryFile, levels: Levels):
        self.raw = raw
        self.bus_types: dict[BusType, BusTypeCapacity] = dict(levels.bus_types)
        for layout_id, layout in raw.layouts.items():
            total = self.bus_types[layout.bus_type]
            for field in ("seats", "hand_grips", "capacity"):
                parts = getattr(layout.areas.women, field) + getattr(layout.areas.mixed, field)
                if abs(parts - getattr(total, field)) > 0.02:
                    raise ValueError(
                        f"layout {layout_id}: areas do not add up to {field} of its type"
                    )
        for model_id, model in raw.bus_models.items():
            if model.layout is None:
                continue
            if model.layout not in raw.layouts:
                raise ValueError(f"bus model {model_id}: unknown layout {model.layout}")
            if raw.layouts[model.layout].bus_type != model.bus_type:
                raise ValueError(f"bus model {model_id}: layout {model.layout} is another bus type")
        for route, mix in {"default": raw.fleet_mix.default, **raw.fleet_mix.routes}.items():
            unknown = set(mix) - set(raw.bus_models)
            if unknown or not mix:
                raise ValueError(f"fleet mix {route}: unknown or no bus models {sorted(unknown)}")

    @classmethod
    def load(cls, path: Path = REGISTRY, levels: Path = LEVELS) -> Registry:
        return cls(
            RegistryFile.model_validate_json(path.read_text(encoding="utf-8")),
            Levels.model_validate_json(levels.read_text(encoding="utf-8")),
        )

    def tier(self, model_id: str) -> Tier:
        layout = self.raw.bus_models[model_id].layout
        calibrated = layout is not None and self.raw.layouts[layout].profile is not None
        return "T3" if calibrated else "T2"

    def _default_areas(self, type_capacity: BusTypeCapacity) -> Areas:
        """A bus with no layout splits its seats, hand grips and capacity by the default share."""
        share = self.raw.default_women_area_share

        def part(f: float) -> AreaCapacity:
            return AreaCapacity(
                seats=type_capacity.seats * f,
                hand_grips=type_capacity.hand_grips * f,
                capacity=type_capacity.capacity * f,
            )

        return Areas(women=part(share), mixed=part(1 - share))

    def vehicle(self, vehicle_id: str, model_id: str) -> SimVehicle:
        model = self.raw.bus_models[model_id]
        capacity = self.bus_types[model.bus_type]
        layout = self.raw.layouts[model.layout] if model.layout else None
        areas = layout.areas if layout else self._default_areas(capacity)
        return SimVehicle(
            vehicle_id=vehicle_id,
            bus_model=model_id,
            bus_type=model.bus_type,
            layout_id=model.layout,
            tier=self.tier(model_id),
            capacity=capacity.capacity,
            women_cap=math.ceil(areas.women.capacity),
            type_capacity=capacity,
            areas=areas,
            cameras=layout.cameras if layout else self.raw.default_cameras,
            visibility=layout.visibility if layout else self.raw.default_visibility,
            profile=layout.profile if layout else None,
        )

    def mean_capacity(self, route: str) -> float:
        mix = self.raw.fleet_mix.routes.get(route, self.raw.fleet_mix.default)
        caps = [self.bus_types[self.raw.bus_models[m].bus_type].capacity for m in mix]
        return sum(c * w for c, w in zip(caps, mix.values(), strict=True)) / sum(mix.values())

    def new_vehicle(self, vehicle_id: str, route: str, rng: random.Random) -> SimVehicle:
        """A simulated bus for `route`, its model drawn from the route's fleet mix."""
        mix = self.raw.fleet_mix.routes.get(route, self.raw.fleet_mix.default)
        model_id = rng.choices(list(mix), weights=list(mix.values()))[0]
        return self.vehicle(vehicle_id, model_id)


@cache
def default_registry() -> Registry:
    return Registry.load()
