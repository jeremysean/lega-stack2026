"""Turn XiamenBus head *points* into a YOLO *box* dataset (pseudo-boxes) for fine-tuning on Kaggle.

Why: XiamenBus (github.com/AIOTGzg/PA-CAE) is real city-bus ceiling CCTV, our exact viewpoint, but it
labels each head with a point. A detector needs boxes. Head size depends mostly on where the head is
in the frame (far end of the aisle = small, near the camera = big), so:

1. Run the current detectors on the TRAIN images; keep confident boxes that contain exactly one
   annotated point (reliable examples of "a head at (x, y) is this big").
2. Fit log(width) and log(height) as a quadratic in (y, |x - centre|), plus the mean point->box offset.
3. Label every annotated head: use the matched detector box when there is one, else a box of the
   predicted size around the point. Boxes are clipped to the image.

Splits: XiamenBus train (886) -> train / val (VAL_N held out, fixed seed). XiamenBus test (222) is never
used for fitting; it gets pseudo-boxes too (only for Ultralytics' val loop) plus the raw points,
which are the real ground truth for the count / precision / recall numbers.

Usage (from the repo root, after `python benchmarks/fetch_data.py xiamenbus`):
  python training/make_xiamenbus_yolo.py
Then zip the output folder together with models/lega_head_best.pt and upload as one private Kaggle dataset
(the script does this: training/upload/lega_xiamenbus_yolo.zip).
"""

from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import sys
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".cache" / "yolo"))
sys.path.insert(0, str(ROOT / "src"))  # works without `pip install -e .`
from lega_engine.evaluation import load_points  # noqa: E402
from lega_engine.weights import resolve  # noqa: E402

VAL_N = 100
FIT_CONF = 0.3


def features(x, y, W, H):
    yn = np.asarray(y) / H
    xo = np.abs(np.asarray(x) / W - 0.5)
    return np.stack([np.ones_like(yn), yn, yn**2, xo, xo**2, yn * xo], 1)


def collect_matches(models, img_dir, names, pts_by_name):
    """(x, y, w, h, dx, dy) for detector boxes containing exactly one annotated point; plus per-image matched boxes."""
    rows, matched = [], {}
    for m in models:
        for k in range(0, len(names), 16):
            batch = names[k : k + 16]
            res = m.predict(
                [str(img_dir / n) for n in batch],
                conf=FIT_CONF,
                imgsz=640,
                device="cpu",
                verbose=False,
            )
            for n, r in zip(batch, res, strict=True):
                pts = pts_by_name[n]
                for x1, y1, x2, y2 in r.boxes.xyxy.numpy():
                    inside = (
                        (pts[:, 0] >= x1)
                        & (pts[:, 0] <= x2)
                        & (pts[:, 1] >= y1)
                        & (pts[:, 1] <= y2)
                    )
                    if inside.sum() != 1:
                        continue
                    j = int(np.where(inside)[0][0])
                    px, py = pts[j]
                    w, h = x2 - x1, y2 - y1
                    rows.append((px, py, w, h, ((x1 + x2) / 2 - px) / w, ((y1 + y2) / 2 - py) / h))
                    # keep the first model's box per point (models are given best-first)
                    matched.setdefault(n, {}).setdefault(j, (x1, y1, x2, y2))
    return np.array(rows), matched


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/xiamenbus/XiamenBus")
    ap.add_argument("--out", default="data/xiamenbus_yolo")
    ap.add_argument(
        "--weights",
        nargs="+",
        default=["scut", "base"],
        help="registry names or paths, best first (used only to size the boxes)",
    )
    ap.add_argument("--zip", default="training/upload/lega_xiamenbus_yolo.zip")
    args = ap.parse_args()

    from PIL import Image
    from ultralytics import YOLO

    src, out = ROOT / args.src, ROOT / args.out
    split_names = {
        s: [
            line.strip()
            for line in (src / "splits" / f"{s}.txt").read_text().splitlines()
            if line.strip()
        ]
        for s in ("train", "test")
    }
    pts = {
        s: {
            n: load_points(src / f"{s}_data" / "ground_truth" / f"{Path(n).stem}.mat")
            for n in names
        }
        for s, names in split_names.items()
    }
    W, H = Image.open(src / "train_data" / "images" / split_names["train"][0]).size

    # 1-2. size model from TRAIN only
    models = [YOLO(str(resolve(w))) for w in args.weights]
    rows, matched_train = collect_matches(
        models, src / "train_data" / "images", split_names["train"], pts["train"]
    )
    X = features(rows[:, 0], rows[:, 1], W, H)
    cw, *_ = np.linalg.lstsq(X, np.log(rows[:, 2]), rcond=None)
    ch, *_ = np.linalg.lstsq(X, np.log(rows[:, 3]), rcond=None)
    dx, dy = float(np.median(rows[:, 4])), float(np.median(rows[:, 5]))
    pred_w, pred_h = np.exp(X @ cw), np.exp(X @ ch)
    fit = {
        "image_size": [W, H],
        "fit_conf": FIT_CONF,
        "n_examples": int(len(rows)),
        "coef_log_w": cw.round(4).tolist(),
        "coef_log_h": ch.round(4).tolist(),
        "median_offset_dx_dy": [round(dx, 3), round(dy, 3)],
        "width_rel_err_median": round(
            float(np.median(np.abs(pred_w - rows[:, 2]) / rows[:, 2])), 3
        ),
        "height_rel_err_median": round(
            float(np.median(np.abs(pred_h - rows[:, 3]) / rows[:, 3])), 3
        ),
    }
    print("size model:", fit)

    def box_lines(name, split, matched):
        lines, n_det = [], 0
        p = pts[split][name]
        if len(p) == 0:
            return lines, 0
        F = features(p[:, 0], p[:, 1], W, H)
        ws, hs = np.exp(F @ cw), np.exp(F @ ch)
        for j, (px, py) in enumerate(p):
            if j in matched.get(name, {}):
                x1, y1, x2, y2 = matched[name][j]
                n_det += 1
            else:
                cx, cy = px + dx * ws[j], py + dy * hs[j]
                x1, y1, x2, y2 = cx - ws[j] / 2, cy - hs[j] / 2, cx + ws[j] / 2, cy + hs[j] / 2
            x1, y1, x2, y2 = max(0, x1), max(0, y1), min(W, x2), min(H, y2)
            if x2 - x1 < 1 or y2 - y1 < 1:
                continue
            lines.append(
                f"0 {(x1 + x2) / 2 / W:.6f} {(y1 + y2) / 2 / H:.6f} {(x2 - x1) / W:.6f} {(y2 - y1) / H:.6f}"
            )
        return lines, n_det

    # 3. write dataset
    shutil.rmtree(out, ignore_errors=True)
    names_train = split_names["train"][:]
    random.Random(0).shuffle(names_train)
    plan = {
        "val": ("train", sorted(names_train[:VAL_N]), matched_train),
        "train": ("train", sorted(names_train[VAL_N:]), matched_train),
        "test": ("test", split_names["test"], {}),
    }  # test: never use detector boxes, only the size model
    stats = {}
    for target, (split, names, matched) in plan.items():
        (out / "images" / target).mkdir(parents=True, exist_ok=True)
        (out / "labels" / target).mkdir(parents=True, exist_ok=True)
        n_heads = n_det = 0
        for n in names:
            shutil.copy(src / f"{split}_data" / "images" / n, out / "images" / target / n)
            lines, nd = box_lines(n, split, matched)
            (out / "labels" / target / f"{Path(n).stem}.txt").write_text("\n".join(lines))
            n_heads += len(lines)
            n_det += nd
        stats[target] = {"images": len(names), "heads": n_heads, "boxes_from_detector": n_det}
        (out / f"points_{target}.json").write_text(
            json.dumps({n: pts[split][n].round(2).tolist() for n in names})
        )
    print("splits:", stats)

    (out / "data.yaml").write_text(
        "path: .\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n  0: head\n"
    )
    (out / "pseudo_boxes.json").write_text(
        json.dumps(
            {
                "size_model": fit,
                "splits": stats,
                "source": "github.com/AIOTGzg/PA-CAE release v1.0.0",
            },
            indent=2,
        )
    )
    (out / "README.txt").write_text(
        "XiamenBus (github.com/AIOTGzg/PA-CAE) converted to YOLO with pseudo-boxes from head points.\n"
        "Imagery has no licence stated: research/competition use only, keep the Kaggle dataset PRIVATE.\n"
        "points_<split>.json = original head points (true ground truth for counting).\n"
        "lega_head_best.pt = Lega's SCUT-HEAD fine-tune (start weights).\n"
    )

    if args.zip:
        z = ROOT / args.zip
        z.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in out.rglob("*"):
                if f.is_file():
                    zf.write(f, Path("xiamenbus_yolo") / f.relative_to(out))
            zf.write(resolve("scut"), "lega_head_best.pt")
        print(f"wrote {z} ({z.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
