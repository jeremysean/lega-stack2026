import json
from pathlib import Path

import numpy as np
import pytest
from lega_engine.coverage import (
    NEAR_P,
    Camera,
    Layout,
    RecallCurve,
    SeatsFirst,
    cell_chance,
    zone_coverage,
)

LAYOUTS = Path(__file__).resolve().parents[1] / "layouts"
BINS = [
    {"from": 24, "to": 32, "heads": 100, "recall": 0.7},
    {"from": 32, "to": 48, "heads": 100, "recall": 0.9},
    {"from": 48, "to": 80, "heads": 100, "recall": 1.0},
    {"from": 80, "to": 200, "heads": 10, "recall": 0.2},
]


def cam(**kw) -> Camera:
    base = {
        "name": "c",
        "x": 0.0,
        "y": 0.0,
        "z": 2.0,
        "yaw_deg": 0,
        "pitch_deg": 0,
        "hfov_deg": 90,
        "image": (1280, 720),
        "owns": ("a",),
    }
    return Camera(**{**base, **kw})


def test_point_on_axis_lands_in_image_centre():
    (uv,), (px,), (seen,) = cam().project(np.array([[5.0, 0.0, 2.0]]))
    assert seen
    assert uv == pytest.approx([640, 360])
    assert px == pytest.approx(640 * 0.22 / 5 * 640 / 1280)


def test_points_behind_or_outside_the_view_are_not_seen():
    _, _, seen = cam().project(np.array([[-3.0, 0.0, 2.0], [1.0, 5.0, 2.0]]))
    assert not seen.any()


def test_larger_detector_input_makes_heads_bigger():
    pt = np.array([[6.0, 0.0, 1.6]])
    assert cam(imgsz=1280).project(pt)[1][0] == pytest.approx(2 * cam().project(pt)[1][0])


def test_curve_fades_to_zero_and_skips_thin_bins():
    curve = RecallCurve(BINS)
    assert curve(np.array([4.0]))[0] == 0.0
    assert 0 < curve(np.array([16.0]))[0] < 0.7
    assert curve(np.array([500.0]))[0] == 1.0


@pytest.mark.parametrize("path", sorted(LAYOUTS.glob("*.json")), ids=lambda p: p.stem)
def test_layout_files_load_and_zones_cover_the_passenger_area(path):
    layout = Layout.load(path)
    spans = sorted(layout.zones.values())
    assert spans[0][0] == layout.area_x[0] and spans[-1][1] == layout.area_x[1]
    assert all(a[1] == b[0] for a, b in zip(spans, spans[1:], strict=False))
    owned = {z for c in layout.cameras for z in c.owns}
    assert owned == set(layout.zones)
    assert "source" in json.loads(path.read_text())
    assert {"type", "seats", "hand_grips", "capacity", "source"} <= set(layout.tj)


def test_far_cells_are_counted_less_than_near_ones():
    layout = Layout.load(LAYOUTS / "older_single.json")
    c = cell_chance(layout, RecallCurve(BINS))
    mid = np.abs(c["y"] - layout.width_m / 2) < 0.3
    near = c["p"][mid & (c["x"] > 3) & (c["x"] < 4)].mean()
    far = c["p"][mid & (c["x"] > 10)].mean()
    assert near > far


def test_zone_coverage_is_a_share_and_mount_overrides_apply():
    path = LAYOUTS / "older_articulated.json"
    curve = RecallCurve(BINS)
    base = zone_coverage(Layout.load(path), curve)
    big = zone_coverage(Layout.load(path, imgsz=1280), curve)
    for row in base.values():
        assert 0 <= row["all"] <= 1 and 0 <= row["blind_share"] <= 1
    assert big["mixed_rear"]["all"] > base["mixed_rear"]["all"]


def seats_first(name: str = "new_single") -> SeatsFirst:
    return SeatsFirst(Layout.load(LAYOUTS / f"{name}.json"), RecallCurve(BINS))


def near_points(sf: SeatsFirst, zone: str, n: int, kind: str | None = None) -> np.ndarray:
    c = cell_chance(sf.layout, RecallCurve(BINS), sf.step)
    sel = (c["zone"] == zone) & (c["p"] >= NEAR_P)
    if kind:
        sel &= c["kind"] == kind
    idx = np.flatnonzero(sel)[np.linspace(0, sel.sum() - 1, n).astype(int)]
    return np.stack([c["x"][idx], c["y"][idx]], 1)


def test_few_near_heads_use_the_visibility_factor():
    sf = seats_first()
    g = sf.zones["women"]
    est = sf.estimate(near_points(sf, "women", 2))["women"]
    assert est.method == "visibility" and not est.seats_full
    assert est.passengers == pytest.approx(2 / g.coverage)
    assert est.standing == 0


def test_near_heads_beyond_near_seats_fill_every_seat_and_extrapolate_standing():
    sf = seats_first()
    g = sf.zones["women"]
    n = int(g.near_seats * g.near_p) + 4
    est = sf.estimate(near_points(sf, "women", n))["women"]
    assert est.seats_full and est.method == "seats_full"
    assert est.seated == g.seats
    density = (n / g.near_p - g.near_seats) / g.near_standing_m2
    assert est.standing == pytest.approx(density * g.standing_m2)
    assert est.passengers == pytest.approx(g.seats + est.standing)


def test_crowded_mixed_zone_never_marks_the_womens_area_full():
    sf = seats_first()
    mixed = near_points(sf, "mixed_rear", 30)
    women = near_points(sf, "women", 1)
    out = sf.estimate(np.vstack([mixed, women]))
    assert out["mixed_rear"].seats_full
    assert not out["women"].seats_full
    assert out["women"].heads == 1


def test_zone_without_a_near_view_falls_back_to_visibility():
    sf = seats_first()
    assert sf.zones["mixed_front"].near_seats == 0
    x = sum(sf.layout.zones["mixed_front"]) / 2
    est = sf.estimate([[x, 1.25]] * 20)["mixed_front"]
    assert est.method == "visibility"
    assert est.seated == sf.zones["mixed_front"].seats


def test_heads_outside_the_passenger_area_are_dropped():
    sf = seats_first()
    out = sf.estimate([[0.1, 1.0], [5.0, -0.2], [20.0, 1.0]])
    assert all(e.heads == 0 for e in out.values())
