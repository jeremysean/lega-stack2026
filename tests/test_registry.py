import json
import random
from collections import Counter

import pytest

from lega.models import Levels
from lega.registry import LEVELS, REGISTRY, Registry, RegistryFile, default_registry


def _registry(change) -> Registry:
    raw = json.loads(REGISTRY.read_text(encoding="utf-8"))
    change(raw)
    return Registry(
        RegistryFile.model_validate(raw),
        Levels.model_validate_json(LEVELS.read_text(encoding="utf-8")),
    )


def test_seed_has_the_three_demo_layouts():
    reg = default_registry()
    assert {k: v.bus_type for k, v in reg.raw.layouts.items()} == {
        "older_single": "SB",
        "new_single": "SB",
        "older_articulated": "AB",
    }


def test_tier_follows_calibration():
    reg = default_registry()
    assert reg.tier("skywell_njl6126bev") == "T3"
    assert reg.tier("zhongtong_lck6180gc") == "T2"
    assert reg.tier("mb_oc500") == "T2"


def test_vehicle_takes_capacity_and_cutoffs_from_tj_table():
    v = default_registry().vehicle("1-R07-001", "zhongtong_lck6180gc")
    assert (v.bus_type, v.capacity, v.women_cap, v.mixed_cap) == ("AB", 115, 34, 81)
    assert v.contract().model_dump() == {
        "vehicle_id": "1-R07-001",
        "bus_type": "AB",
        "layout_id": "older_articulated",
        "tier": "T2",
        "simulated": True,
    }


def test_level_cutoffs_are_exclusive():
    v = default_registry().vehicle("x", "mb_oh1626")  # SB: 29 seats, 36 hand grips, capacity 65
    assert v.level(0.0) == "SEATS_AVAILABLE"
    assert v.level(28 / 65) == "SEATS_AVAILABLE"
    assert v.level(29 / 65) == "STANDING"
    assert v.level(46 / 65) == "STANDING"
    assert v.level(47 / 65) == "CROWDED"
    assert v.level(1.0) == "FULL"


def test_route_1_draws_from_its_own_mix():
    reg = default_registry()
    rng = random.Random(0)
    models = Counter(reg.new_vehicle(str(i), "1", rng).bus_model for i in range(500))
    assert set(models) == set(reg.raw.fleet_mix.routes["1"])
    other = {reg.new_vehicle(str(i), "9", rng).bus_model for i in range(200)}
    assert other == set(reg.raw.fleet_mix.default)


def test_model_on_a_layout_of_another_type_is_rejected():
    def change(raw):
        raw["bus_models"]["mb_oc500"]["layout"] = "older_articulated"

    with pytest.raises(ValueError, match="another bus type"):
        _registry(change)


def test_unknown_model_in_fleet_mix_is_rejected():
    def change(raw):
        raw["fleet_mix"]["routes"]["1"]["ghost_bus"] = 1

    with pytest.raises(ValueError, match="ghost_bus"):
        _registry(change)


def test_seeded_profiles_exist_in_the_repo():
    for layout in default_registry().raw.layouts.values():
        if layout.profile is not None:
            assert (REGISTRY.parents[1] / layout.profile).is_file()


def test_zero_weight_in_fleet_mix_is_rejected():
    def change(raw):
        raw["fleet_mix"]["routes"]["1"] = {"mb_oh1626": 0}

    with pytest.raises(ValueError, match="greater than 0"):
        _registry(change)
