import json
from pathlib import Path

import numpy as np
import pytest
from lega_engine.coverage import NEAR_P, RecallCurve, cell_chance, tj_level
from lega_engine.detect import Head
from lega_engine.occupancy import Profile, estimate, estimate_burst, fit_homography, to_floor

ENGINE = Path(__file__).resolve().parents[1]
PROFILE = ENGINE / "profiles" / "example_new_single.json"
CURVE = ENGINE / "benchmarks" / "results" / "2026-12-11_recall_by_size_xiamenbus_test.json"


def head_at(x, y, size=20):
    return Head(x - size / 2, y - size / 2, x + size / 2, y + size / 2, 0.9)


def test_homography_maps_calibration_points():
    img = [[160, 700], [1120, 700], [760, 260], [520, 260]]
    floor = [[0, 0], [0, 2.5], [6.5, 2.5], [6.5, 0]]
    H = fit_homography(img, floor)
    np.testing.assert_allclose(to_floor(H, img), floor, atol=1e-3)


def test_heads_land_in_owned_zones_and_are_not_double_counted():
    p = Profile.load(PROFILE)
    # Front camera: one head near the bottom (front of bus -> women's area), one mid-frame.
    front = [head_at(640, 690), head_at(640, 330)]
    # Rear camera: one head near the bottom (rear of bus -> mixed_rear),
    # one near the top that maps into the front camera's floor -> must be ignored.
    rear = [head_at(640, 690), head_at(640, 265)]
    r = estimate(p, {"front": front, "rear": rear})
    assert r["zones"]["women"]["heads"] == 1
    assert r["zones"]["mixed_front"]["heads"] == 1
    assert r["zones"]["mixed_rear"]["heads"] == 1
    assert r["unowned_heads"] == 1
    assert r["groups"]["mixed"]["heads"] == 2


def test_levels_rise_with_density():
    p = Profile.load(PROFILE)
    assert p.level(0.5) == "SEATS_AVAILABLE"
    assert p.level(2.0) == "STANDING"
    assert p.level(4.0) == "CROWDED"
    assert p.level(9.0) == "FULL"


def heads_on_floor(p, cam, floor_xy):
    inv = np.linalg.inv(p.homographies[cam])
    return [head_at(u, v) for u, v in to_floor(inv, [tuple(pt) for pt in floor_xy])]


def near_floor(p, zone, n):
    sf = p.seats_first
    c = cell_chance(sf.layout, RecallCurve.load(CURVE), sf.step)
    idx = np.flatnonzero((c["zone"] == zone) & (c["p"] >= NEAR_P) & (c["x"] - p.x_offset_m < 2.9))
    idx = idx[np.linspace(0, len(idx) - 1, n).astype(int)]
    return np.stack([c["x"][idx] - p.x_offset_m, c["y"][idx]], 1)


def test_profile_without_coverage_keeps_plain_head_counts(tmp_path):
    raw = json.loads(PROFILE.read_text(encoding="utf-8"))
    del raw["coverage"]
    path = tmp_path / "plain.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    r = estimate(Profile.load(path), {"front": [head_at(640, 690)]})
    assert "passengers" not in r["zones"]["women"]
    assert r["zones"]["women"]["persons_per_m2"] == round(1 / 2.5, 2)


def test_full_seats_near_the_camera_lift_the_level_to_standing():
    p = Profile.load(PROFILE)
    g = p.seats_first.zones["women"]
    n = int(g.near_seats * g.near_p) + 2
    r = estimate(p, {"front": heads_on_floor(p, "front", near_floor(p, "women", n))})
    women = r["zones"]["women"]
    assert women["heads"] == n
    assert women["seats_full"] and women["seated"] == pytest.approx(g.seats, abs=0.05)
    assert women["level"] != "SEATS_AVAILABLE"
    assert not r["zones"]["mixed_front"]["seats_full"]
    assert r["groups"]["mixed"]["level"] == "SEATS_AVAILABLE"


def test_burst_takes_the_median_and_needs_a_majority_for_full_seats():
    p = Profile.load(PROFILE)
    g = p.seats_first.zones["women"]
    full = {"front": heads_on_floor(p, "front", near_floor(p, "women", int(g.near_seats) + 2))}
    quiet = {"front": heads_on_floor(p, "front", near_floor(p, "women", 1))}
    one_of_three = estimate_burst(p, [full, quiet, quiet])["zones"]["women"]
    two_of_three = estimate_burst(p, [full, full, quiet])["zones"]["women"]
    assert not one_of_three["seats_full"] and one_of_three["heads"] == 1
    assert two_of_three["seats_full"] and two_of_three["heads"] == int(g.near_seats) + 2
    assert estimate_burst(p, [quiet]) == estimate(p, quiet)
    with pytest.raises(ValueError):
        estimate_burst(p, [])


def test_profile_zones_must_exist_in_the_layout(tmp_path):
    raw = json.loads(PROFILE.read_text(encoding="utf-8"))
    raw["coverage"]["layout"] = str(ENGINE / "layouts" / "new_single.json")
    raw["zones"]["galley"] = raw["zones"].pop("mixed_rear")
    raw["cameras"]["rear"]["owns"] = ["galley"]
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="galley"):
        Profile.load(path)


def test_tj_levels_follow_seats_grips_and_capacity():
    assert tj_level(5, 6, 8, 15, False) == "SEATS_AVAILABLE"
    assert tj_level(5, 6, 8, 15, True) == "STANDING"
    assert tj_level(9.9, 6, 8, 15, False) == "STANDING"
    assert tj_level(10, 6, 8, 15, False) == "CROWDED"
    assert tj_level(15, 6, 8, 15, False) == "FULL"


def test_zone_shares_add_up_to_the_tj_bus_type():
    p = Profile.load(PROFILE)
    geo = p.seats_first.zones.values()
    tj = p.seats_first.layout.tj
    assert sum(g.seats for g in geo) == pytest.approx(tj["seats"])
    assert sum(g.hand_grips for g in geo) == pytest.approx(tj["hand_grips"])
    assert sum(g.capacity for g in geo) == pytest.approx(tj["capacity"])
    r = estimate(p, {})
    assert r["groups"]["mixed"]["capacity"] == pytest.approx(
        r["zones"]["mixed_front"]["capacity"] + r["zones"]["mixed_rear"]["capacity"], abs=0.2
    )
    assert all(z["level"] == "SEATS_AVAILABLE" for z in r["zones"].values())
