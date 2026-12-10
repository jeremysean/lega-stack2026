"""Benchmark head detectors on a point-annotated test set (default: XiamenBus test, 222 bus-cabin frames).

Metrics per weights x imgsz x conf (scored against the original head POINTS):
  count MAE / RMSE / bias / mean relative error, and precision / recall / F1 by point-in-box matching
  (lega_engine.evaluation.match). Predicts once at the lowest conf and thresholds afterwards.

Usage (repo root; get the data first with `python benchmarks/fetch_data.py xiamenbus`):
  python benchmarks/eval_points.py --weights bus scut base --name 2026-11-24_compare
  python benchmarks/eval_points.py --weights models/my_new.pt --confs 0.2 0.25 0.3 --name 2026-12-01_my_new
Writes benchmarks/results/<name>.json. Report the conf you would ship, chosen on a validation split,
not the best test number (see CONTRIBUTING.md).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".cache" / "yolo"))
sys.path.insert(0, str(ROOT / "src"))  # works without `pip install -e .`
from lega_engine.evaluation import load_points, score  # noqa: E402
from lega_engine.weights import resolve  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/xiamenbus/XiamenBus")
    ap.add_argument("--split", default="test")
    ap.add_argument(
        "--weights",
        nargs="+",
        default=["bus"],
        help="registry names (bus, scut, base) or .pt paths",
    )
    ap.add_argument("--imgsz", nargs="+", type=int, default=[640])
    ap.add_argument("--confs", nargs="+", type=float, default=[0.1, 0.15, 0.2, 0.25, 0.3, 0.4])
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--name", default=f"{date.today()}_eval")
    args = ap.parse_args()

    from ultralytics import YOLO

    data = ROOT / args.data
    sub = data / f"{args.split}_data"
    names = [
        line.strip()
        for line in (data / "splits" / f"{args.split}.txt").read_text().splitlines()
        if line.strip()
    ]
    gts = {n: load_points(sub / "ground_truth" / f"{Path(n).stem}.mat") for n in names}
    print(
        f"{args.data} [{args.split}]: {len(names)} images, {sum(len(p) for p in gts.values())} heads"
    )

    rows = []
    for w in args.weights:
        path = resolve(w)
        model = YOLO(str(path))
        for sz in args.imgsz:
            # Warm-up: a cold first batch can exceed Ultralytics' NMS time limit, which silently DROPS
            # boxes for that batch and inflates the error (seen: 1.91 instead of 1.32).
            model.predict(
                str(sub / "images" / names[0]), imgsz=sz, device=args.device, verbose=False
            )
            preds = {}
            for k in range(0, len(names), 16):
                batch = names[k : k + 16]
                res = model.predict(
                    [str(sub / "images" / n) for n in batch],
                    conf=min(args.confs),
                    imgsz=sz,
                    device=args.device,
                    verbose=False,
                )
                for n, r in zip(batch, res, strict=True):
                    preds[n] = (r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy())
            for c in args.confs:
                row = {"weights": path.name, "imgsz": sz, **score(preds, gts, c)}
                rows.append(row)
                print(row)

    out = ROOT / "benchmarks" / "results" / f"{args.name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "data": args.data,
                "split": args.split,
                "images": len(names),
                "heads": sum(len(p) for p in gts.values()),
                "rows": rows,
            },
            indent=2,
        )
    )
    print("wrote", out)


if __name__ == "__main__":
    main()
