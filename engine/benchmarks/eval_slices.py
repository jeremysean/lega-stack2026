"""Detector on camera views it never trained on, one result per slice (plan item 12, #6).

Folder layout (inside data/, which git ignores):
  data/unseen/<slice>/images/       the frames, never committed
  data/unseen/<slice>/labels.csv    same columns as benchmarks/tj_like_labels_template.csv
  data/unseen/<slice>/points.json   optional: {"file.jpg": [[x, y], ...]} head points
Planned slices: phd_carriage (100), passengerhead_door (50), tj_like (30 to 50, kept outside the
repo), empty_bus (20), blocked_aisle (20). Any folder under data/unseen/ is scored as a slice.

Per slice: labeller kappa, level accuracy and within-one-level rate, count MAE and bias (from
heads_hand or points), false heads per empty frame (heads_hand 0 or no points), recall and recall
in the top quarter of the frame (needs points). Slices are never merged into one number.

The level comes from the head count with cut points fitted leave-one-out over every labelled frame
(lega_engine.level_eval), as in eval_levels.py. It stands in for floor mapping, so say so.

Usage (engine/):
  python benchmarks/eval_slices.py --name 2026-12-15_unseen
Writes benchmarks/results/<name>.json and prints rows for LEADERBOARD.md.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".cache" / "yolo"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "benchmarks"))
from eval_levels import load_labels  # noqa: E402
from lega_engine.evaluation import match, recall_above  # noqa: E402
from lega_engine.level_eval import cohen_kappa, loo_predict, within_one  # noqa: E402


def slice_report(rows: list[dict], pred: list[int], dets: dict, points: dict) -> dict:
    """rows: labelled frames of one slice. dets: file -> (boxes, confs, image height)."""
    true = [r["level"] for r in rows]
    both = [r for r in rows if r["a"] is not None and r["b"] is not None]
    out = {
        "n": len(rows),
        "kappa": round(cohen_kappa([r["a"] for r in both], [r["b"] for r in both]), 3)
        if both
        else None,
        "level_accuracy": round(
            sum(p == t for p, t in zip(pred, true, strict=True)) / len(rows), 3
        ),
        "within_one_level": round(within_one(true, pred), 3),
    }
    truth = {
        r["file"]: len(points[r["file"]]) if r["file"] in points else r["heads_hand"]
        for r in rows
        if r["file"] in points or r["heads_hand"] is not None
    }
    if truth:
        err = [len(dets[f][0]) - n for f, n in truth.items()]
        out["count"] = {
            "n": len(err),
            "MAE": round(float(np.mean(np.abs(err))), 2),
            "bias": round(float(np.mean(err)), 2),
        }
    empty = [f for f, n in truth.items() if n == 0]
    if empty:
        out["false_heads_per_empty_frame"] = round(
            float(np.mean([len(dets[f][0]) for f in empty])), 2
        )
    pts = [r["file"] for r in rows if r["file"] in points]
    if pts:
        tp = total = far_tp = far_total = 0
        for f in pts:
            boxes, confs, height = dets[f]
            p = np.asarray(points[f], dtype=float).reshape(-1, 2)
            tp += match(boxes, confs, p)[0]
            total += len(p)
            found, n = recall_above(boxes, confs, p, height / 4)
            far_tp += found
            far_total += n
        out["recall"] = round(tp / total, 3) if total else None
        out["recall_top_quarter"] = round(far_tp / far_total, 3) if far_total else None
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/unseen")
    ap.add_argument("--weights", default=None, help="registry name or .pt path (default champion)")
    ap.add_argument("--name", default=f"{date.today()}_unseen")
    args = ap.parse_args()

    import cv2
    from lega_engine.detect import HeadDetector

    base = ROOT / args.data
    slices = (
        sorted(p.name for p in base.iterdir() if (p / "labels.csv").exists())
        if base.exists()
        else []
    )
    if not slices:
        raise SystemExit(f"no slices with labels.csv under {base}")
    det = HeadDetector(args.weights)
    labelled, dets, points = [], {}, {}
    for s in slices:
        rows, skipped = load_labels(base / s / "labels.csv")
        if skipped:
            print(f"{s}: skipped { ({k: len(v) for k, v in skipped.items()}) }")
        pfile = base / s / "points.json"
        spoints = json.loads(pfile.read_text("utf-8")) if pfile.exists() else {}
        for r in rows:
            image = cv2.imread(str(base / s / "images" / r["file"]))
            if image is None:
                raise SystemExit(f"cannot read {s}/images/{r['file']}")
            heads = det.detect(image)
            key = f"{s}/{r['file']}"
            dets[key] = (
                np.array([[h.x1, h.y1, h.x2, h.y2] for h in heads]).reshape(-1, 4),
                np.array([h.conf for h in heads]),
                image.shape[0],
            )
            if r["file"] in spoints:
                points[key] = spoints[r["file"]]
            labelled.append({**r, "file": key, "slice": s})
    pred = loo_predict([len(dets[r["file"]][0]) for r in labelled], [r["level"] for r in labelled])
    report = {
        "date": str(date.today()),
        "weights": det.weights.name,
        "conf": det.conf,
        "slices": {},
    }
    for s in slices:
        idx = [i for i, r in enumerate(labelled) if r["slice"] == s]
        report["slices"][s] = slice_report(
            [labelled[i] for i in idx], [pred[i] for i in idx], dets, points
        )
    out = ROOT / "benchmarks" / "results" / f"{args.name}.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        "| Slice | n | Kappa | Level acc. | Within one | Count MAE (bias) | False heads per empty frame | Recall | Recall top quarter |"
    )
    print("|---|---|---|---|---|---|---|---|---|")
    for s, m in report["slices"].items():
        c = m.get("count")
        cells = [
            s,
            m["n"],
            m["kappa"],
            m["level_accuracy"],
            m["within_one_level"],
            f"{c['MAE']} ({c['bias']:+})" if c else "",
            m.get("false_heads_per_empty_frame", ""),
            m.get("recall", ""),
            m.get("recall_top_quarter", ""),
        ]
        print("| " + " | ".join("" if v is None else str(v) for v in cells) + " |")
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
