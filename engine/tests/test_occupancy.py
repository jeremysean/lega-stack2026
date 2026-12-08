from pathlib import Path

import numpy as np

from lega_engine.detect import Head
from lega_engine.occupancy import Profile, estimate, fit_homography, to_floor

PROFILE = Path(__file__).resolve().parents[1] / "profiles" / "example_new_single.json"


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
