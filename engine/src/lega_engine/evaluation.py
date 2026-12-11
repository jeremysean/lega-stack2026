"""Scoring head detectors against point-annotated crowd images (ShanghaiTech-style .mat, e.g. XiamenBus).

Used by benchmarks/eval_points.py and training/make_xiamenbus_yolo.py. The Kaggle notebooks carry a copy of
match() so they run without this package; keep them in sync if you change the rule.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np


def load_points(mat_path: str | Path) -> np.ndarray:
    """Head points (N, 2) in pixels from a ShanghaiTech-style .mat (image_info.location)."""
    import scipy.io as sio

    info = sio.loadmat(mat_path)["image_info"][0, 0]
    return np.asarray(info["location"][0, 0], dtype=float).reshape(-1, 2)


def match(boxes: np.ndarray, confs: np.ndarray, pts: np.ndarray) -> tuple[int, int, int]:
    """(TP, FP, FN). Boxes in confidence order each claim the nearest unclaimed point inside them."""
    used = np.zeros(len(pts), bool)
    tp = 0
    for i in np.argsort(-confs):
        x1, y1, x2, y2 = boxes[i]
        inside = (
            (~used) & (pts[:, 0] >= x1) & (pts[:, 0] <= x2) & (pts[:, 1] >= y1) & (pts[:, 1] <= y2)
        )
        if inside.any():
            cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
            idx = np.where(inside)[0]
            used[idx[np.argmin((pts[idx, 0] - cx) ** 2 + (pts[idx, 1] - cy) ** 2)]] = True
            tp += 1
    return tp, len(boxes) - tp, len(pts) - tp


def recall_above(
    boxes: np.ndarray, confs: np.ndarray, pts: np.ndarray, y_max: float
) -> tuple[int, int]:
    """(found, total) for head points above y_max: the far end of the cabin under a ceiling camera."""
    far = pts[pts[:, 1] < y_max]
    return match(boxes, confs, far)[0], len(far)


def score(preds: dict, points: dict, conf: float) -> dict:
    """preds: name -> (boxes xyxy, confs); points: name -> (N, 2). Count error + point-matching P/R."""
    err, rel, TP, FP, FN = [], [], 0, 0, 0
    for n, (b, s) in preds.items():
        keep = s >= conf
        b, s, p = b[keep], s[keep], points[n]
        err.append(len(b) - len(p))
        rel.append(abs(len(b) - len(p)) / max(len(p), 1))
        tp, fp, fn = match(b, s, p)
        TP, FP, FN = TP + tp, FP + fp, FN + fn
    err = np.array(err)
    prec, rec = TP / max(TP + FP, 1), TP / max(TP + FN, 1)
    return {
        "conf": conf,
        "count_MAE": round(float(np.abs(err).mean()), 2),
        "count_RMSE": round(float(np.sqrt((err**2).mean())), 2),
        "bias": round(float(err.mean()), 2),
        "rel_err": round(float(np.mean(rel)), 3),
        "precision": round(prec, 3),
        "recall": round(rec, 3),
        "F1": round(2 * prec * rec / max(prec + rec, 1e-9), 3),
    }
