"""Builds bus_finetune.ipynb (Kaggle): fine-tune the head detector on XiamenBus pseudo-boxes.
Edit the cells HERE, never the .ipynb, then run: python training/make_bus_notebook.py
(tests/ checks that the committed notebook matches this generator.)

Local smoke test (CPU, 1 epoch, 8 images per split), from the repo root:
  LEGA_SMOKE=1 LEGA_DATA=data/xiamenbus_yolo LEGA_WEIGHTS=models python training/run_notebook_local.py training/bus_finetune.ipynb
"""

import argparse
import json
from pathlib import Path

cells = []


def md(text):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": text.strip("\n")})


def code(text):
    cells.append(
        {
            "cell_type": "code",
            "metadata": {},
            "execution_count": None,
            "outputs": [],
            "source": text.strip("\n"),
        }
    )


md(r"""
# Lega: fine-tune the head detector on real bus CCTV (XiamenBus, Kaggle)

**Why:** on XiamenBus test (real city-bus ceiling cameras, our viewpoint) both current models find under half the heads (recall ≈ 0.47, count MAE ≈ 6.2–6.5 of 13.8). The SCUT-HEAD fine-tune barely transferred. This run trains on bus frames themselves.

**Data:** `lega_xiamenbus_yolo.zip`, made locally by `training/make_xiamenbus_yolo.py` (see `training/README.md`). XiamenBus labels heads with *points*; the script turns them into *pseudo-boxes* (detector box where one matched, else a box sized by a fitted head-size-vs-position model). Splits: train 786 / val 100 (both from XiamenBus train) / test 222 (XiamenBus test, untouched).

**Protocol (keeps the test honest):** the confidence threshold and the count calibration `count = a·detections + b` are chosen on **val**; the numbers we report are on **test**, scored against the original head **points** (not the pseudo-boxes).

**Before you run (right panel):**
1. *Add Input*: your private Kaggle dataset made from `training/upload/lega_xiamenbus_yolo.zip` (57 MB), or a teammate's copy shared with you. **Keep it Private** (the imagery has no licence stated). Any dataset name works: the notebook finds it by its files.
2. *Accelerator:* **GPU T4** (one is enough). *Internet:* **On** (pip + the 5.6 MB CrowdHuman base model).
3. *Run All*. About 15–25 min for 60 epochs on a T4.

Outputs in `/kaggle/working/`: `lega_bus_best.pt`, `metrics.json`, `results.png`, `test_examples.png`.
""")

code(r"""
# 1. Settings + install
import os
EPOCHS = 60
IMGSZ = 640          # frames are 352x288; upscaling to 640 helps the tiny far-aisle heads
BATCH = 16
START = "lega"       # "lega" = SCUT fine-tune (lega_head_best.pt), "base" = CrowdHuman model
CONFS = [0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4]
# Optional: the folder of YOUR dataset, e.g. "/kaggle/input/<your-dataset-slug>".
# Leave None: every attached input under /kaggle/input is searched for data.yaml + points_test.json.
DATA_DIR = None

SMOKE = os.environ.get("LEGA_SMOKE") == "1"          # local CPU smoke test only
if SMOKE:
    EPOCHS, BATCH = 1, 4
else:
    !pip -q install "ultralytics>=8.4.211" huggingface_hub

import random, shutil, json, zipfile
from pathlib import Path
import numpy as np
import torch
DEVICE = 0 if torch.cuda.is_available() else "cpu"
print("device:", torch.cuda.get_device_name(0) if DEVICE == 0 else "CPU (turn on the GPU accelerator on Kaggle!)")
ON_KAGGLE = Path("/kaggle/input").exists()
WORK = Path("/kaggle/working") if ON_KAGGLE else Path("runs/bus_ft_smoke")
TMP = Path("/kaggle/temp") if ON_KAGGLE else WORK / "tmp"
WORK.mkdir(parents=True, exist_ok=True); TMP.mkdir(parents=True, exist_ok=True)
""")

code(r"""
# 2. Find the uploaded dataset (Kaggle may unpack the zip or keep it) and copy it somewhere writable
INPUT = Path(os.environ.get("LEGA_DATA") or (DATA_DIR if DATA_DIR and Path(DATA_DIR).exists() else "/kaggle/input"))
print("searching for the dataset in:", INPUT)
yamls = [p for p in INPUT.rglob("data.yaml") if (p.parent / "points_test.json").exists()]
if not yamls:
    for z in INPUT.rglob("*.zip"):
        print("unzipping", z)
        zipfile.ZipFile(z).extractall(TMP / "unzipped")
    yamls = [p for p in (TMP / "unzipped").rglob("data.yaml") if (p.parent / "points_test.json").exists()]
assert yamls, "lega_xiamenbus_yolo not found: attach it via Add Input"
SRC = yamls[0].parent
DS = TMP / "xiamenbus_yolo"
if DS.resolve() != SRC.resolve():
    shutil.rmtree(DS, ignore_errors=True)
    shutil.copytree(SRC, DS)
if SMOKE:   # keep a handful of images per split
    for s in ("train", "val", "test"):
        for p in sorted((DS / "images" / s).iterdir())[8:]:
            p.unlink(); (DS / "labels" / s / f"{p.stem}.txt").unlink(missing_ok=True)
(DS / "data.yaml").write_text(f"path: {DS.resolve()}\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n  0: head\n")
POINTS = {s: {k: np.array(v, float).reshape(-1, 2) for k, v in json.loads((DS / f"points_{s}.json").read_text()).items()
              if (DS / "images" / s / k).exists()}
          for s in ("val", "test")}
print(json.loads((DS / "pseudo_boxes.json").read_text())["splits"])

search = [INPUT, Path(os.environ.get("LEGA_WEIGHTS", "/nonexistent")), TMP / "unzipped"]
LEGA = next((str(p) for d in search if d.exists() for p in d.rglob("lega_head_best.pt")), None)
from huggingface_hub import hf_hub_download
BASE = hf_hub_download("wesjos/YOLO26n-Crowdhuman-Head-Detection", "best.pt", local_dir=TMP / "base")
print("lega weights:", LEGA, "| base:", BASE)
assert LEGA or START == "base", "lega_head_best.pt not found in the input; set START = 'base'"
""")

code(r"""
# 3. Sanity check: pseudo-boxes (green) and original head points (red) on 3 training images
import cv2, matplotlib.pyplot as plt
samples = random.Random(1).sample(sorted((DS / "images" / "train").iterdir()), 3)
pts_train = json.loads((DS / "points_train.json").read_text())
fig, axes = plt.subplots(1, 3, figsize=(18, 5))
for ax, p in zip(axes, samples):
    im = cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2RGB); h, w = im.shape[:2]
    for line in (DS / "labels" / "train" / f"{p.stem}.txt").read_text().splitlines():
        _, cx, cy, bw, bh = map(float, line.split())
        cv2.rectangle(im, (int((cx-bw/2)*w), int((cy-bh/2)*h)), (int((cx+bw/2)*w), int((cy+bh/2)*h)), (0, 255, 0), 1)
    for x, y in pts_train.get(p.name, []):
        cv2.circle(im, (int(x), int(y)), 2, (255, 0, 0), -1)
    ax.imshow(im); ax.set_title(p.name); ax.axis("off")
plt.show()
""")

md(r"""
## Metrics (all scored against the original head points)
- **count MAE**: mean |predicted − true| heads per image. The number Lega uses.
- **calibrated MAE**: after `count = a·detections + b`, with a, b fitted on val.
- **precision / recall**: a box is correct if it contains an unclaimed head point (highest-confidence box first).
- **mAP50 (pseudo)**: Ultralytics mAP against the *pseudo-boxes*; only a rough guide.
""")

code(r"""
# 4. Evaluation helpers
from ultralytics import YOLO

def predict(m, split):
    names = sorted(POINTS[split])
    out = {}
    for i in range(0, len(names), 32):
        b = names[i:i+32]
        for n, r in zip(b, m.predict([str(DS / "images" / split / n) for n in b], conf=min(CONFS),
                                      imgsz=IMGSZ, device=DEVICE, verbose=False)):
            out[n] = (r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy())
    return out

def match(boxes, confs, pts):   # same rule as lega_engine.evaluation.match
    used = np.zeros(len(pts), bool); tp = 0
    for i in np.argsort(-confs):
        x1, y1, x2, y2 = boxes[i]
        inside = (~used) & (pts[:, 0] >= x1) & (pts[:, 0] <= x2) & (pts[:, 1] >= y1) & (pts[:, 1] <= y2)
        if inside.any():
            idx = np.where(inside)[0]
            c = ((x1 + x2) / 2, (y1 + y2) / 2)
            used[idx[np.argmin((pts[idx, 0] - c[0]) ** 2 + (pts[idx, 1] - c[1]) ** 2)]] = True; tp += 1
    return tp, len(boxes) - tp, len(pts) - tp

def score(preds, split, conf, ab=None):
    gt, pr, TP, FP, FN = [], [], 0, 0, 0
    for n, (b, s) in preds.items():
        k = s >= conf; p = POINTS[split][n]
        tp, fp, fn = match(b[k], s[k], p); TP += tp; FP += fp; FN += fn
        gt.append(len(p)); pr.append(int(k.sum()))
    gt, pr = np.array(gt), np.array(pr)
    P, R = TP / max(TP + FP, 1), TP / max(TP + FN, 1)
    res = {"conf": conf, "count_MAE": round(float(np.abs(pr - gt).mean()), 2), "bias": round(float((pr - gt).mean()), 2),
           "rel_err": round(float(np.mean(np.abs(pr - gt) / np.maximum(gt, 1))), 3),
           "precision": round(P, 3), "recall": round(R, 3), "F1": round(2 * P * R / max(P + R, 1e-9), 3)}
    if ab is not None:
        cal = ab[0] * pr + ab[1]
        res["calibrated_MAE"] = round(float(np.abs(cal - gt).mean()), 2)
        res["calibrated_rel_err"] = round(float(np.mean(np.abs(cal - gt) / np.maximum(gt, 1))), 3)
    return res, gt, pr

def evaluate(weights, name):
    m = YOLO(weights)
    pv, pt = predict(m, "val"), predict(m, "test")
    val_rows = [score(pv, "val", c)[0] for c in CONFS]
    best = min(val_rows, key=lambda r: r["count_MAE"])["conf"]        # chosen on VAL
    _, gv, prv = score(pv, "val", best)
    ab = tuple(np.polyfit(prv, gv, 1)) if len(set(prv)) > 1 else (1.0, 0.0)  # calibration fitted on VAL
    test, _, _ = score(pt, "test", best, ab)
    v = m.val(data=str(DS / "data.yaml"), split="test", imgsz=IMGSZ, batch=BATCH, device=DEVICE, verbose=False, plots=False)
    test.update({"mAP50_pseudo": round(float(v.box.map50), 3), "calib_a_b": [round(float(x), 3) for x in ab],
                 "test_images": len(pt), "test_heads": int(sum(len(p) for p in POINTS["test"].values()))})
    print(f"{name}: {test}")
    return test

before = {"base": evaluate(BASE, "base (CrowdHuman)")}
if LEGA:
    before["lega_scut"] = evaluate(LEGA, "lega_head_best (SCUT)")
""")

code(r"""
# 5. Fine-tune on XiamenBus pseudo-boxes
start = LEGA if (START == "lega" and LEGA) else BASE
print("start weights:", start)
model = YOLO(start)
model.train(data=str(DS / "data.yaml"), epochs=EPOCHS, imgsz=IMGSZ, batch=BATCH, device=DEVICE,
            project=str((TMP / "runs").resolve()), name="bus_ft", exist_ok=True, patience=15, plots=True,
            workers=0 if SMOKE else 4)
BEST = TMP / "runs" / "bus_ft" / "weights" / "best.pt"
""")

code(r"""
# 6. Evaluate, compare, save outputs
after = evaluate(str(BEST), "AFTER (bus fine-tune)")
print("\nBEFORE:", json.dumps(before, indent=1)); print("AFTER: ", json.dumps(after, indent=1))
shutil.copy(BEST, WORK / "lega_bus_best.pt")
res = TMP / "runs" / "bus_ft" / "results.png"
if res.exists():
    shutil.copy(res, WORK / "results.png")
json.dump({"before": before, "after": after, "start": START, "epochs": EPOCHS, "imgsz": IMGSZ,
           "train_data": "XiamenBus train (786) pseudo-boxes, val 100", "eval": "XiamenBus test (222) vs head points",
           "protocol": "conf + calibration chosen on val"}, open(WORK / "metrics.json", "w"), indent=2)

# 3 test images: predictions (green) vs true head points (red)
m = YOLO(str(BEST))
names = random.Random(2).sample(sorted(POINTS["test"]), 3)
fig, axes = plt.subplots(1, 3, figsize=(18, 5))
for ax, n in zip(axes, names):
    im = cv2.cvtColor(cv2.imread(str(DS / "images" / "test" / n)), cv2.COLOR_BGR2RGB)
    r = m.predict(im, conf=after["conf"], imgsz=IMGSZ, device=DEVICE, verbose=False)[0]
    for x1, y1, x2, y2 in r.boxes.xyxy.cpu().numpy():
        cv2.rectangle(im, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 1)
    for x, y in POINTS["test"][n]:
        cv2.circle(im, (int(x), int(y)), 2, (255, 0, 0), -1)
    ax.imshow(im); ax.set_title(f"{n}: true {len(POINTS['test'][n])}, found {len(r.boxes)}"); ax.axis("off")
plt.savefig(WORK / "test_examples.png", bbox_inches="tight"); plt.show()
print("Saved to", WORK, ": lega_bus_best.pt, metrics.json, results.png, test_examples.png")
""")

md(r"""
## After the run
1. Output panel → download `lega_bus_best.pt`, `metrics.json`, `results.png`, `test_examples.png`.
2. Put the weights in `models/` of the lega-engine repo, then check locally:
   `python benchmarks/eval_points.py --weights models/lega_bus_best.pt --name <date>_<name>`
3. Save `metrics.json` + `results.png` to `benchmarks/results/<date>_<name>/` and add a row to `benchmarks/LEADERBOARD.md`. Caveat for the proposal: XiamenBus train and test come from the same buses/cameras, so the gain will be smaller on Transjakarta cameras; the hand-labelled TJ-like set is still the final test.
""")

nb = {
    "cells": cells,
    "metadata": {
        "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
        "language_info": {"name": "python"},
        "kaggle": {"accelerator": "gpu", "isInternetEnabled": True},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=str(Path(__file__).with_name("bus_finetune.ipynb")))
out = Path(ap.parse_args().out)
out.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("wrote", out)
