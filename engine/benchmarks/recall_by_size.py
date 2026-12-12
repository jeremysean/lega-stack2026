"""Measure how detection recall falls as heads get smaller in the image.

Runs the detector on a YOLO-format test split, matches each true head box to
a prediction, and reports recall per bin of true head height, both in pixels
at the detector input and as a share of image height. XiamenBus test boxes
come from a size-by-position model (training/make_xiamenbus_yolo.py), not
from hand-drawn boxes. The coverage model uses this curve to turn "this seat is
far from the camera" into "a head there is counted with probability p".

Usage:
    python benchmarks/recall_by_size.py --images data/xiamenbus_yolo/images/test \
        --labels data/xiamenbus_yolo/labels/test --weights models/lega_bus_best.pt \
        --out benchmarks/results/recall_by_size_xiamenbus_test.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path

import numpy as np

# Bin edges for true head height in pixels at the detector input (after the
# resize to imgsz). This is what carries over between cameras of different
# resolution. Share of image height is kept for reading the frames.
EDGES = [0.0, 0.03, 0.045, 0.06, 0.08, 0.10, 0.13, 0.17, 1.0]
EDGES_PX = [0, 16, 24, 28, 32, 40, 50, 60, 80, 200]


def iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """IoU between one box a (x1, y1, x2, y2) and boxes b (n, 4)."""
    x1 = np.maximum(a[0], b[:, 0])
    y1 = np.maximum(a[1], b[:, 1])
    x2 = np.minimum(a[2], b[:, 2])
    y2 = np.minimum(a[3], b[:, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area = lambda r: (r[..., 2] - r[..., 0]) * (r[..., 3] - r[..., 1])  # noqa: E731
    return inter / (area(a) + area(b) - inter + 1e-9)


def match(truth: np.ndarray, pred: np.ndarray, thr: float) -> np.ndarray:
    """Greedy one-to-one match, largest IoU first. Returns a hit flag per true box."""
    hit = np.zeros(len(truth), bool)
    if len(truth) == 0 or len(pred) == 0:
        return hit
    m = np.stack([iou(t, pred) for t in truth])
    while True:
        i, j = np.unravel_index(np.argmax(m), m.shape)
        if m[i, j] < thr:
            return hit
        hit[i] = True
        m[i, :] = -1
        m[:, j] = -1


def read_labels(path: Path, w: int, h: int) -> np.ndarray:
    rows = [r.split() for r in path.read_text().splitlines() if r.strip()] if path.exists() else []
    out = []
    for _, cx, cy, bw, bh in (map(float, r[:5]) for r in rows):
        out.append([(cx - bw / 2) * w, (cy - bh / 2) * h, (cx + bw / 2) * w, (cy + bh / 2) * h])
    return np.array(out, float).reshape(-1, 4)


def recall_curve(sizes: np.ndarray, hits: np.ndarray, edges: list[float]) -> list[dict]:
    bins = []
    for lo, hi in zip(edges[:-1], edges[1:], strict=True):
        sel = (sizes >= lo) & (sizes < hi)
        n = int(sel.sum())
        bins.append(
            {
                "from": lo,
                "to": hi,
                "heads": n,
                "recall": round(float(hits[sel].mean()), 3) if n else None,
            }
        )
    return bins


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--images", required=True, type=Path)
    ap.add_argument("--labels", required=True, type=Path)
    ap.add_argument("--weights", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument(
        "--iou", type=float, default=0.3, help="match threshold (small heads need a loose one)"
    )
    args = ap.parse_args()

    from ultralytics import YOLO  # heavy import, only when run

    model = YOLO(str(args.weights))
    sizes, hits, ys, px = [], [], [], []
    files = sorted(args.images.glob("*.jpg"))
    for f in files:
        r = model.predict(str(f), conf=args.conf, imgsz=args.imgsz, verbose=False)[0]
        h, w = r.orig_shape
        truth = read_labels(args.labels / (f.stem + ".txt"), w, h)
        pred = r.boxes.xyxy.cpu().numpy() if len(r.boxes) else np.zeros((0, 4))
        hit = match(truth, pred, args.iou)
        sizes += list((truth[:, 3] - truth[:, 1]) / h)
        px += list((truth[:, 3] - truth[:, 1]) * args.imgsz / max(w, h))
        ys += list((truth[:, 1] + truth[:, 3]) / 2 / h)
        hits += list(hit)
    sizes, hits, ys, px = np.array(sizes), np.array(hits), np.array(ys), np.array(px)

    result = {
        "date": date.today().isoformat(),
        "weights": args.weights.name,
        "weights_sha256": hashlib.sha256(args.weights.read_bytes()).hexdigest(),
        "images": len(files),
        "true_heads": int(len(hits)),
        "recall_overall": round(float(hits.mean()), 3),
        "conf": args.conf,
        "imgsz": args.imgsz,
        "match_iou": args.iou,
        "by_height_share": recall_curve(sizes, hits, EDGES),
        "by_input_px": recall_curve(px, hits, EDGES_PX),
        "by_image_row": recall_curve(ys, hits, [0.0, 0.2, 0.35, 0.5, 0.65, 0.8, 1.0]),
    }
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("images", "true_heads", "recall_overall")}))
    for b in result["by_input_px"]:
        print(f"  {b['from']:>4}-{b['to']:<4} px  n={b['heads']:4}  recall={b['recall']}")


if __name__ == "__main__":
    main()
