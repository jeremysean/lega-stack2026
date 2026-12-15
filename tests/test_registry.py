import json
import math
import random
from collections import Counter

import pytest

from lega.models import Levels
from lega.registry import LEVELS, REGISTRY, Registry, RegistryFile, default_registry
from lega.sim import Corridor, load_config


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


def test_a_bus_model_with_only_its_type_reads_as_one_level_for_the_whole_bus():
    # The registry alone makes the change: no code knows this model.
    def only_its_type(raw):
        raw["bus_models"]["type_only"] = {"name": "Type only", "bus_type": "MB", "layout": None}
        raw["fleet_mix"]["default"] = {"type_only": 1}
        raw["fleet_mix"]["routes"] = {}

    c = Corridor(load_config(), seed=2, registry=_registry(only_its_type))
    c.run(3600)
    rows = c.fleet()
    assert rows and {r["tier"] for r in rows} == {"T2"}
    arrivals = c.arrivals("G00034")
    assert arrivals
    for a in arrivals:
        assert a["tier"] == "T2"
        assert a["levels"]["women"] == a["levels"]["mixed"] == a["levels"]["bus"]


def test_vehicle_takes_capacity_and_cutoffs_from_tj_table():
    v = default_registry().vehicle("1-R07-001", "zhongtong_lck6180gc")
    assert (v.bus_type, v.capacity, v.women_cap, v.mixed_cap) == ("AB", 115, 48, 68)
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


def _levels(vehicle, area, counts):
    return [vehicle.area_level(area, n) for n in counts]


def test_a_small_area_reaches_standing_at_its_own_cutoff():
    # SB women's area (older_single): 6.45 seats, 8.37 hand grips, 14.83 places. The whole-bus
    # cutoffs on 20 places showed STANDING only from 9 women.
    v = default_registry().vehicle("x", "mb_oh1626")
    assert _levels(v, "women", [0, 6, 7, 10, 11, 14, 15]) == [
        "SEATS_AVAILABLE",
        "SEATS_AVAILABLE",
        "STANDING",
        "STANDING",
        "CROWDED",
        "CROWDED",
        "FULL",
    ]
    assert v.women_cap == 15


def test_a_large_area_has_larger_cutoffs():
    # AB mixed area (older_articulated): 23.3 seats, 44.18 hand grips, 67.48 places.
    v = default_registry().vehicle("x", "scania_k320ia")
    assert _levels(v, "mixed", [23, 24, 45, 46, 67, 68]) == [
        "SEATS_AVAILABLE",
        "STANDING",
        "STANDING",
        "CROWDED",
        "CROWDED",
        "FULL",
    ]


def test_each_area_reaches_full_at_its_cap():
    reg = default_registry()
    for model in reg.raw.bus_models:
        v = reg.vehicle("x", model)
        assert v.area_level("women", v.women_cap) == "FULL"
        assert v.area_level("mixed", v.mixed_cap) == "FULL"
        assert v.area_level("women", v.women_cap - 1) != "FULL"
        assert v.area_level("mixed", v.mixed_cap - 1) != "FULL"


def test_areas_that_do_not_add_up_to_the_bus_type_are_rejected():
    def change(raw):
        raw["layouts"]["older_single"]["areas"]["women"]["capacity"] = 20

    with pytest.raises(ValueError, match="do not add up"):
        _registry(change)


def test_a_bus_without_a_layout_splits_the_type_by_the_default_share():
    # MAXI has no layout, so each area keeps the whole-bus cutoffs on its share of the places.
    v = default_registry().vehicle("x", "mb_oc500")
    for area in ("women", "mixed"):
        a = getattr(v.areas, area)
        for n in range(math.ceil(a.capacity) + 2):
            assert v.area_level(area, n) == v.type_capacity.level(n / a.capacity)
    # Each cap rounds up so its area can read FULL. Boarding still stops at the bus capacity.
    assert 0 <= v.women_cap + v.mixed_cap - v.capacity <= 1


def test_area_levels_equal_the_engines_for_every_count():
    pytest.importorskip("lega_engine")
    from lega_engine.coverage import Layout, RecallCurve, SeatsFirst, tj_level

    root = REGISTRY.parents[1]
    curve = RecallCurve.load(
        root / "engine/benchmarks/results/2026-12-11_recall_by_size_xiamenbus_test.json"
    )
    reg = default_registry()
    for name, layout in reg.raw.layouts.items():
        zones = SeatsFirst(Layout.load(root / "engine/layouts" / f"{name}.json"), curve).zones
        for area, stored in (("women", layout.areas.women), ("mixed", layout.areas.mixed)):
            parts = [z for key, z in zones.items() if (key == "women") == (area == "women")]
            seats = sum(z.seats for z in parts)
            grips = sum(z.hand_grips for z in parts)
            cap = sum(z.capacity for z in parts)
            assert (stored.seats, stored.hand_grips, stored.capacity) == (
                pytest.approx(seats, abs=0.005),
                pytest.approx(grips, abs=0.005),
                pytest.approx(cap, abs=0.005),
            )
            for n in range(math.ceil(cap) + 3):
                assert stored.level(n) == tj_level(n, seats, grips, cap, False), (name, area, n)
