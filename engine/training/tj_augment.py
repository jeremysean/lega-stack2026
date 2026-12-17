"""TJ-style degradation for training frames: what public bus footage lacks next to a TJ cabin camera.

Our unseen-camera test (#6) showed the champion misses small far heads, blurred faces, fisheye views
and low-quality CCTV. Each step below copies one of those conditions. Boxes are normalised
(x1, y1, x2, y2) and are moved with the image where the geometry changes.

The build script ships this file inside the Kaggle dataset, so the notebook imports the same code
the tests check.
"""

from __future__ import annotations

import random

import cv2
import numpy as np


def blur_faces(img: np.ndarray, boxes: np.ndarray, rng: random.Random) -> np.ndarray:
    """Blur most heads, as in privacy-blurred footage (our TJ frames and several public sets)."""
    h, w = img.shape[:2]
    out = img.copy()
    for x1, y1, x2, y2 in boxes:
        if rng.random() > 0.8:
            continue
        a, b = max(0, int(x1 * w)), max(0, int(y1 * h))
        c, d = min(w, max(a + 1, int(x2 * w))), min(h, max(b + 1, int(y2 * h)))
        k = max(3, (min(c - a, d - b) // 3) | 1)
        out[b:d, a:c] = cv2.GaussianBlur(out[b:d, a:c], (k, k), 0)
    return out


def _distorted(xs: np.ndarray, ys: np.ndarray, k: float) -> tuple[np.ndarray, np.ndarray]:
    """Where each source point lands: solve r_s = r_d (1 + k r_d^2) for r_d by Newton steps."""
    rs = np.hypot(xs, ys)
    rd = rs.copy()
    for _ in range(8):
        rd = rd - (rd * (1 + k * rd**2) - rs) / (1 + 3 * k * rd**2)
    scale = np.divide(rd, rs, out=np.ones_like(rs), where=rs > 1e-9)
    return xs * scale, ys * scale


def barrel(img: np.ndarray, boxes: np.ndarray, k: float) -> tuple[np.ndarray, np.ndarray]:
    """Fisheye-like barrel distortion of strength k (0.1 to 0.4), boxes moved to match."""
    h, w = img.shape[:2]
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    xn, yn = (xs - w / 2) / (w / 2), (ys - h / 2) / (h / 2)
    f = 1 + k * (xn**2 + yn**2)
    map_x = (xn * f) * (w / 2) + w / 2
    map_y = (yn * f) * (h / 2) + h / 2
    out = cv2.remap(img, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    moved = []
    t = np.linspace(0, 1, 9)
    for x1, y1, x2, y2 in boxes:
        px = np.concatenate(
            [x1 + (x2 - x1) * t, x1 + (x2 - x1) * t, np.full(9, x1), np.full(9, x2)]
        )
        py = np.concatenate(
            [np.full(9, y1), np.full(9, y2), y1 + (y2 - y1) * t, y1 + (y2 - y1) * t]
        )
        dx, dy = _distorted(px * 2 - 1, py * 2 - 1, k)
        moved.append([dx.min(), dy.min(), dx.max(), dy.max()])
    nb = (np.clip(np.array(moved).reshape(-1, 4), -1, 1) + 1) / 2
    keep = ((nb[:, 2] - nb[:, 0]) * w >= 2) & ((nb[:, 3] - nb[:, 1]) * h >= 2)
    return out, nb[keep]


def cctv_quality(img: np.ndarray, rng: random.Random) -> np.ndarray:
    """Low resolution, JPEG artefacts, motion blur, dim cabin light and a timestamp overlay."""
    h, w = img.shape[:2]
    out = img
    if rng.random() < 0.4:
        s = rng.uniform(0.3, 0.6)
        small = cv2.resize(
            out, (max(8, int(w * s)), max(8, int(h * s))), interpolation=cv2.INTER_AREA
        )
        out = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
    if rng.random() < 0.2:
        n = rng.choice([5, 7, 9])
        kern = np.zeros((n, n), np.float32)
        kern[n // 2, :] = 1 / n
        out = cv2.filter2D(out, -1, kern)
    if rng.random() < 0.3:
        g = rng.uniform(1.3, 2.0)
        out = np.clip(255 * (out / 255.0) ** g, 0, 255).astype(np.uint8)
    if rng.random() < 0.4:
        text = f"{rng.randint(1, 28):02d}-12-2026 {rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}"
        scale = max(0.4, w / 900)
        org = (int(w * 0.02), int(h * 0.06) + 10)
        out = cv2.putText(out.copy(), text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3)
        out = cv2.putText(out, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 1)
    if rng.random() < 0.5:
        ok, enc = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, rng.randint(15, 50)])
        out = cv2.imdecode(enc, cv2.IMREAD_COLOR)
    return out


def degrade(
    img: np.ndarray, boxes: np.ndarray, rng: random.Random
) -> tuple[np.ndarray, np.ndarray]:
    """One TJ-style copy of a training frame. boxes: (n, 4) normalised x1, y1, x2, y2."""
    boxes = np.asarray(boxes, float).reshape(-1, 4)
    if rng.random() < 0.5:
        img = blur_faces(img, boxes, rng)
    if rng.random() < 0.3:
        img, boxes = barrel(img, boxes, rng.uniform(0.1, 0.4))
    return cctv_quality(img, rng), boxes
