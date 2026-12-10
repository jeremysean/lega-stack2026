import json
from pathlib import Path

import numpy as np
import pytest
from lega_engine.coverage import Camera, Layout, RecallCurve, cell_chance, zone_coverage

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
