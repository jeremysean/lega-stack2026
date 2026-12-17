import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
import tj_augment  # noqa: E402


def _frame() -> np.ndarray:
    rng = np.random.default_rng(0)
    return rng.integers(0, 255, (240, 320, 3), dtype=np.uint8)


def test_barrel_keeps_a_centred_box_centred_and_pulls_corners_inward():
    boxes = np.array([[0.45, 0.45, 0.55, 0.55], [0.0, 0.0, 0.2, 0.2]])
    out, moved = tj_augment.barrel(_frame(), boxes, 0.3)
    assert out.shape == (240, 320, 3)
    assert np.allclose(moved[0, [0, 2]].mean(), 0.5, atol=1e-3)
    assert moved[0, 2] - moved[0, 0] < 0.1  # barrel shrinks towards the centre
    assert moved[1, 0] > 0.0 and moved[1, 1] > 0.0  # the corner box moves inward


def test_barrel_box_follows_a_bright_patch():
    img = np.zeros((200, 200, 3), np.uint8)
    img[20:40, 30:50] = 255
    box = np.array([[30 / 200, 20 / 200, 50 / 200, 40 / 200]])
    out, moved = tj_augment.barrel(img, box, 0.35)
    ys, xs = np.nonzero(out[..., 0] > 128)
    x1, y1, x2, y2 = moved[0] * 200
    assert x1 - 2 <= xs.min() and xs.max() <= x2 + 2
    assert y1 - 2 <= ys.min() and ys.max() <= y2 + 2


def test_degrade_keeps_shape_and_box_count_without_geometry():
    boxes = np.array([[0.1, 0.1, 0.3, 0.3], [0.5, 0.5, 0.7, 0.7]])
    for seed in range(20):
        out, nb = tj_augment.degrade(_frame(), boxes, random.Random(seed))
        assert out.shape == (240, 320, 3) and out.dtype == np.uint8
        assert len(nb) == 2
        assert ((nb >= 0) & (nb <= 1)).all()
