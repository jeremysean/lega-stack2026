"""Bus registry: camera layouts, bus models and the simulated fleet (plan section 3.6).

A bus with a calibrated layout (a layout with an engine profile) reads at tier T3, with a level
per area. Any other bus of a known type reads at T2, one level for the whole bus.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from .models import BusType, BusTypeCapacity, Level, Levels, Tier, Vehicle

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "registry.json"
LEVELS = ROOT / "data" / "levels.json"


class _Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Layout(_Entry):
    bus_type: BusType
    cameras: int = Field(ge=1)
    profile: str | None
    visibility: float = Field(gt=0, le=1)
    women_area_share: float = Field(gt=0, lt=1)
    source: str


class BusModel(_Entry):
    name: str
    bus_type: BusType
    layout: str | None


class FleetMix(_Entry):
    note: str
    default: dict[str, int]
    routes: dict[str, dict[str, int]]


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
    upper_bounds: dict[str, float]
    cameras: int
    visibility: float
    profile: str | None

    @property
    def mixed_cap(self) -> int:
        return self.capacity - self.women_cap

    def level(self, load_factor: float) -> Level:
        # levels.json: upper bounds are exclusive. Areas use the whole-bus cutoffs for now.
        for name in ("SEATS_AVAILABLE", "STANDING", "CROWDED"):
            if load_factor < self.upper_bounds[name]:
                return name
        return "FULL"

    def contract(self) -> Vehicle:
        return Vehicle(
            vehicle_id=self.vehicle_id,
            bus_type=self.bus_type,
            layout_id=self.layout_id,
            tier=self.tier,
            simulated=True,
        )


class Registry:
    def __init__(self, raw: RegistryFile, levels: Levels, root: Path = ROOT):
        self.raw = raw
        self.bus_types: dict[str, BusTypeCapacity] = dict(levels.bus_types)
        for layout_id, layout in raw.layouts.items():
            if layout.profile is not None and not (root / layout.profile).exists():
                raise FileNotFoundError(f"layout {layout_id}: profile {layout.profile} not found")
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

    def vehicle(self, vehicle_id: str, model_id: str) -> SimVehicle:
        model = self.raw.bus_models[model_id]
        capacity = self.bus_types[model.bus_type]
        layout = self.raw.layouts[model.layout] if model.layout else None
        share = layout.women_area_share if layout else self.raw.default_women_area_share
        return SimVehicle(
            vehicle_id=vehicle_id,
            bus_model=model_id,
            bus_type=model.bus_type,
            layout_id=model.layout,
            tier=self.tier(model_id),
            capacity=capacity.capacity,
            women_cap=round(capacity.capacity * share),
            upper_bounds=dict(capacity.upper_bounds),
            cameras=layout.cameras if layout else self.raw.default_cameras,
            visibility=layout.visibility if layout else self.raw.default_visibility,
            profile=layout.profile if layout else None,
        )

    def new_vehicle(self, vehicle_id: str, route: str, rng: random.Random) -> SimVehicle:
        """A simulated bus for `route`, its model drawn from the route's fleet mix."""
        mix = self.raw.fleet_mix.routes.get(route, self.raw.fleet_mix.default)
        model_id = rng.choices(list(mix), weights=list(mix.values()))[0]
        return self.vehicle(vehicle_id, model_id)


@cache
def default_registry() -> Registry:
    return Registry.load()
