import pytest

from lega.api import TICK_REAL_S
from lega.registry import default_registry
from lega.sim import LEVELS, Corridor, load_config

# GTFS platform IDs toward Kota (trip 1-R07).
BUNDARAN_HI = "G00034"
TOSARI = "G00027"


def make(seed: int = 3) -> Corridor:
    c = Corridor(load_config(), seed=seed)
    c.run(3600)
    return c


def test_capacity_never_exceeded():
    c = Corridor(load_config(), seed=1)
    for _ in range(7200):
        c.step()
        for b in c.buses:
            assert 0 <= b.women <= b.vehicle.women_cap
            assert 0 <= b.mixed <= b.vehicle.mixed_cap


def test_arrivals_sorted_and_upstream_only():
    c = make()
    target = c.stop_index(BUNDARAN_HI)
    arr = c.arrivals(BUNDARAN_HI)
    assert arr, "expected buses approaching Bundaran HI after warm-up"
    assert [a["eta_min"] for a in arr] == sorted(a["eta_min"] for a in arr)
    for a in arr:
        assert 1 <= a["stops_away"] <= target
        assert a["simulated"] is True
        assert set(a["levels"]) == {"women", "mixed", "bus"}
        assert all(v in LEVELS for v in a["levels"].values())


def test_same_seed_is_repeatable():
    assert make(5).arrivals(TOSARI) == make(5).arrivals(TOSARI)


def test_every_bus_has_a_type_and_a_tier():
    c = make()
    rows = c.fleet()
    assert rows
    for row in rows:
        assert row["bus_type"] in {"SB", "AB", "MAXI"}
        assert row["tier"] in {"T2", "T3"}
    for a in c.arrivals(BUNDARAN_HI):
        assert a["tier"] in {"T2", "T3"}


@pytest.mark.parametrize("speed", [1, 5])
def test_simulated_time_follows_lega_speed(speed):
    # 20 real seconds of API ticks run 20 x speed simulated seconds.
    c = Corridor(load_config(), seed=3)
    for _ in range(round(20 / TICK_REAL_S)):
        c.run(speed * TICK_REAL_S)
    assert c.time_s == 20 * speed


def test_reading_levels_use_the_area_cutoffs():
    c = Corridor(load_config(), seed=1)
    c.run(60)
    bus = c.buses[0]
    bus.vehicle = default_registry().vehicle("x", "skywell_njl6126bev")
    bus.women, bus.mixed = 7, 7
    # 7 of the 15 places in the SB women's area is STANDING. The same 7 in the 50-place mixed area is
    # still SEATS_AVAILABLE. Only a T3 bus has a level per area.
    assert c.make_reading(bus).levels["women"] == "STANDING"
    assert c.make_reading(bus).levels["mixed"] == "SEATS_AVAILABLE"
