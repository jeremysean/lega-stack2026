"""Early test on hand-labelled Transjakarta-like frames: crowding level accuracy and count error.

Folder layout (inside data/, which git ignores):
  data/tj_like/images/     the frames (jpg/png/webp), never committed
  data/tj_like/labels.csv  one row per frame; start from benchmarks/tj_like_labels_template.csv
Label columns:
  file         image file name
  source       URL or "TJ Instagram 2026-11-12", for the proposal's third-party list
  bus_type     single_old | single_new | articulated | other
  view         cabin_cctv | phone | press   (cabin_cctv is closest to what Lega will see)
  level_a      L1-L4 by labeller A   (scale: L1 empty seats visible · L2 seats full, aisle passable ·
  level_b      L1-L4 by labeller B    L3 aisle full, shoulder to shoulder · L4 full)
  level_final  agreed level where A and B differ (leave blank when they agree)
  heads_hand   optional: heads you can count by hand, for count error
  note         free text
Label each frame without looking at the other labeller's answer or the detector's count.

Usage (repo root):
  python benchmarks/eval_levels.py                         # champion weights, conf 0.25
  python benchmarks/eval_levels.py --weights bus base --name 2026-11-28_tj_like
Writes benchmarks/results/<name>.json and prints a summary for proposal §6.1.
The level is predicted from the head count with cut points fitted leave-one-out (lega_engine.level_eval);
this stands in for floor mapping until a real camera profile exists, so say so when reporting it.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".cache" / "yolo"))
sys.path.insert(0, str(ROOT / "src"))  # works without `pip install -e .`
from lega_engine.level_eval import (  # noqa: E402 (needs the sys.path line above)
    cohen_kappa,
    confusion,
    fit_cuts,
    loo_predict,  # noqa: E402
    parse_level,
    within_one,
)


def load_labels(path: Path, keep_unlevelled: bool = False) -> tuple[list[dict], dict]:
    """keep_unlevelled keeps frames with no agreed level (level None), for count-only slices."""
    rows, skipped = [], defaultdict(list)
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if not (r.get("file") or "").strip():
                continue
            a, b, final = (parse_level(r.get(k, "")) for k in ("level_a", "level_b", "level_final"))
            if final is None and a is not None and (b is None or a == b):
                final = a
            if final is None and (a is not None or b is not None or not keep_unlevelled):
                skipped["no agreed level"].append(r["file"])
            if final is None and not keep_unlevelled:
                continue
            hand = (r.get("heads_hand") or "").strip()
            rows.append(
                {
                    "file": r["file"].strip(),
                    "bus_type": (r.get("bus_type") or "other").strip(),
                    "view": (r.get("view") or "").strip(),
                    "a": a,
                    "b": b,
                    "level": final,
                    "heads_hand": int(hand) if hand else None,
                }
            )
    return rows, dict(skipped)


def evaluate(rows: list[dict], counts: dict[str, int]) -> dict:
    true = [r["level"] for r in rows]
    cnt = [counts[r["file"]] for r in rows]
    pred = loo_predict(cnt, true)
    out = {
        "n": len(rows),
        "level_accuracy": round(
            sum(p == t for p, t in zip(pred, true, strict=True)) / len(rows), 3
        ),
        "within_one_level": round(within_one(true, pred), 3),
        "confusion_rows_true_cols_pred": confusion(true, pred),
        "cuts_on_all_frames": fit_cuts(cnt, true),
        "by_bus_type": {},
        "by_view": {},
    }
    for key, field in (("by_bus_type", "bus_type"), ("by_view", "view")):
        groups = defaultdict(list)
        for r, p in zip(rows, pred, strict=True):
            groups[r[field]].append(p == r["level"])
        out[key] = {
            g: {"n": len(v), "accuracy": round(sum(v) / len(v), 3)}
            for g, v in sorted(groups.items())
        }
    hand = [(counts[r["file"]], r["heads_hand"]) for r in rows if r["heads_hand"] is not None]
    if hand:
        err = [c - h for c, h in hand]
        out["count"] = {
            "n": len(hand),
            "MAE": round(sum(map(abs, err)) / len(err), 2),
            "bias": round(sum(err) / len(err), 2),
        }
    out["frames"] = [
        {"file": r["file"], "level": r["level"], "pred": p, "heads": counts[r["file"]]}
        for r, p in zip(rows, pred, strict=True)
    ]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/tj_like")
    ap.add_argument(
        "--weights", nargs="+", default=[None], help="registry names (bus, scut, base) or .pt paths"
    )
    ap.add_argument("--conf", type=float, default=None, help="default: the detector's shipped conf")
    ap.add_argument("--name", default=f"{date.today()}_tj_like")
    args = ap.parse_args()

    import cv2
    from lega_engine.detect import DEFAULT_CONF, HeadDetector

    data = ROOT / args.data
    rows, skipped = load_labels(data / "labels.csv")
    missing = [r["file"] for r in rows if not (data / "images" / r["file"]).exists()]
    if missing:
        raise SystemExit(f"{len(missing)} labelled files not in {data / 'images'}: {missing[:5]}")
    if len(rows) < 10:
        raise SystemExit(f"only {len(rows)} usable frames; label at least 10 (target 50-100)")
    both = [r for r in rows if r["a"] is not None and r["b"] is not None]
    agreement = (
        {
            "n": len(both),
            "exact": round(sum(r["a"] == r["b"] for r in both) / len(both), 3),
            "kappa": round(cohen_kappa([r["a"] for r in both], [r["b"] for r in both]), 3),
        }
        if both
        else None
    )

    report = {
        "date": str(date.today()),
        "data": args.data,
        "skipped": skipped,
        "labeller_agreement": agreement,
        "level_counts": {f"L{k}": sum(r["level"] == k for r in rows) for k in (1, 2, 3, 4)},
        "results": [],
    }
    for w in args.weights:
        det = HeadDetector(w, conf=args.conf if args.conf is not None else DEFAULT_CONF)
        first = cv2.imread(str(data / "images" / rows[0]["file"]))
        det.detect(first)  # warm-up: a cold first call can hit the NMS time limit and drop boxes
        counts = {}
        for r in rows:
            img = cv2.imread(str(data / "images" / r["file"]))
            if img is None:
                raise SystemExit(f"cannot read {r['file']}")
            counts[r["file"]] = len(det.detect(img))
        res = {"weights": det.weights.name, "conf": det.conf, **evaluate(rows, counts)}
        report["results"].append(res)
        line = (
            f"{det.weights.name} conf {det.conf}: level accuracy {res['level_accuracy']:.0%} "
            f"(within one level {res['within_one_level']:.0%}) on {res['n']} frames"
        )
        if "count" in res:
            line += f"; count MAE {res['count']['MAE']} on {res['count']['n']} hand-counted frames"
        print(line)
        print(
            "  confusion (rows true L1-L4, cols predicted):", res["confusion_rows_true_cols_pred"]
        )
    if agreement:
        print(
            f"labellers: {agreement['exact']:.0%} identical, kappa {agreement['kappa']} on {agreement['n']} frames"
        )
    if skipped:
        print("skipped:", {k: len(v) for k, v in skipped.items()})
    out = ROOT / "benchmarks" / "results" / f"{args.name}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
