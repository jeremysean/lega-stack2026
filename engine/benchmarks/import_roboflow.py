"""Turn a Roboflow YOLO export (head boxes only) into one eval_slices.py slice (#6).

Writes data/unseen/<slice>/images/, labels.csv (heads_hand, no level) and points.json (box
centres in pixels). Polygons become their bounding box. A polygon that overlaps a box or an earlier
polygon by IoU 0.3 or more is the same head labelled twice and is dropped. Classes not in --head-classes are dropped
(bus-head-detector also labels whole frames as "train"). Frames listed in
benchmarks/unseen_exclude/<slice>.txt are left out: they show passengers but have no labels, so
they would count as empty buses.

Usage (engine/):
  python benchmarks/import_roboflow.py data/roboflow/test_bus-head-detector standing_area \
      --match "^hiv00400_" --view standing_area
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]


def iou(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union else 0.0


def heads(label: Path, classes: set[str]) -> list[tuple[float, ...]]:
    """Head boxes (x1, y1, x2, y2), normalised, from one YOLO label file."""
    boxes, polys = [], []
    for line in label.read_text("utf-8").splitlines():
        p = line.split()
        if not p or p[0] not in classes:
            continue
        v = [float(x) for x in p[1:]]
        if len(v) == 4:
            x, y, w, h = v
            boxes.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))
        else:
            xs, ys = v[0::2], v[1::2]
            polys.append((min(xs), min(ys), max(xs), max(ys)))
    for q in polys:
        if all(iou(q, b) < 0.3 for b in boxes):
            boxes.append(q)
    return boxes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("export", help="Roboflow yolov8 export folder (has data.yaml)")
    ap.add_argument("slice", help="slice name under data/unseen/")
    ap.add_argument("--match", default="", help="regex a file name must match")
    ap.add_argument("--head-classes", default="0", help="comma-separated class ids that are heads")
    ap.add_argument("--bus-type", default="other")
    ap.add_argument("--view", default="")
    args = ap.parse_args()

    export = ROOT / args.export
    meta = (export / "data.yaml").read_text("utf-8")
    url = re.search(r"url:\s*(\S+)", meta)
    source = url.group(1) if url else str(args.export)
    classes = set(args.head_classes.split(","))
    skip_file = ROOT / "benchmarks" / "unseen_exclude" / f"{args.slice}.txt"
    skip = (
        {ln for ln in skip_file.read_text("utf-8").splitlines() if ln and not ln.startswith("#")}
        if skip_file.exists()
        else set()
    )
    out = ROOT / "data" / "unseen" / args.slice
    if out.exists():
        raise SystemExit(f"{out} exists, remove it first")
    (out / "images").mkdir(parents=True)

    rows, points = [], {}
    images = sorted(
        f for f in export.glob("*/images/*") if f.suffix.lower() in {".jpg", ".jpeg", ".png"}
    )
    for image in images:
        if not re.search(args.match, image.name) or image.name in skip:
            continue
        label = image.parent.parent / "labels" / f"{image.stem}.txt"
        if not label.exists():
            raise SystemExit(f"no label for {image}")
        frame = cv2.imread(str(image))
        if frame is None:
            raise SystemExit(f"cannot read {image}")
        h, w = frame.shape[:2]
        found = heads(label, classes)
        shutil.copy2(image, out / "images" / image.name)
        points[image.name] = [
            [round((b[0] + b[2]) / 2 * w, 1), round((b[1] + b[3]) / 2 * h, 1)] for b in found
        ]
        rows.append([image.name, source, args.bus_type, args.view, "", "", "", len(found), ""])
    if not rows:
        raise SystemExit("no image matched")
    with open(out / "labels.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "file",
                "source",
                "bus_type",
                "view",
                "level_a",
                "level_b",
                "level_final",
                "heads_hand",
                "note",
            ]
        )
        writer.writerows(rows)
    (out / "points.json").write_text(json.dumps(points) + "\n", encoding="utf-8")
    print(f"{args.slice}: {len(rows)} frames, {sum(len(p) for p in points.values())} heads")


if __name__ == "__main__":
    main()
