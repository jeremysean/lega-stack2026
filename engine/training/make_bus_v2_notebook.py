"""Builds bus_v2_publicmix.ipynb (Kaggle): train the head detector on the public bus mix (#6), run 4.
Edit the cells HERE, never the .ipynb, then run: python training/make_bus_v2_notebook.py
(tests/ checks that the committed notebook matches this generator.)

Local smoke test (CPU, 1 epoch, 8 images per split), from engine/:
  LEGA_SMOKE=1 LEGA_DATA=data/publicmix_yolo python training/run_notebook_local.py training/bus_v2_publicmix.ipynb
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
# Lega: bus run 4, train the head detector with a val from unseen cameras (Kaggle)

**Why:** run 3 (14 Dec) kept improving on val while recall on new bus cameras fell, because that val came from the same cameras as training. Picking the best epoch and conf on such a val rewards learning the training cameras. Run 4 repeats run 2, the recipe behind the champion `lega_bus_v3.pt` (`bus_v1` start, 640 px, 80 epochs), with one change: val now holds only cameras that training never sees. So any gain on the unseen test slices comes from the split.

**Leakage:** val and train share no camera, and the build stops if any val or test frame is a near-duplicate of a training frame (closest val frame: 0.84, near-duplicates score above 0.95). `bus_v1` never saw Mono or bus-counter. The champion `lega_bus_v3.pt` did train on the val cameras, so its val score here is too good: it is scored at its own conf (0.3), and the runs are compared on the test slices only.

**Data:** `lega_publicmix_yolo.zip`, made locally by `training/make_publicmix_yolo.py` (see `training/README.md`).
- train: XiamenBus 886 (its train and val), Mono fisheye aisle 914, PassengerHead door 1,646, bus-counter door 2,068 (front and middle cameras), synthetic renders 313, TJ bus stop CCTV 1,000
- val, cameras never trained on: Mono buses 16-8335BUS and 018270245215 (260), bus-counter rear camera (230)
- tests, never trained on, scored against head points: XiamenBus test 222, aisle_fisheye 21, standing_area 36, door_view 82

**TJ-style copies:** `tj_augment.py` (shipped in the zip) adds blurred faces, fisheye distortion, low resolution, JPEG artefacts, motion blur, dim light and timestamp overlays.

**Before you run (right panel):**
1. *Add Input*: your private Kaggle dataset made from `training/upload/lega_publicmix_yolo.zip` (about 470 MB, it carries `lega_bus_best.pt` and `lega_bus_v3.pt`). **Keep it Private**: XiamenBus states no licence.
2. *Accelerator:* **GPU T4**. *Internet:* **On** (pip and the CrowdHuman base model).
3. **Save Version → Save & Run All (Commit)**: a commit keeps running with the browser closed. About 2 to 3 hours on a T4, like run 2.

Outputs in the version's Output tab: `lega_bus_v5.pt`, `metrics.json`, `results.png`.
""")

code(r"""
# 1. Settings + install
import os
EPOCHS = 80
TRAIN_HOURS = None   # hours; when set, it ends training before EPOCHS and sets the learning-rate schedule
IMGSZ = 640
BATCH = 16
AUG_COPIES = 1       # TJ-style degraded copies per training frame
START = "bus_v1"     # "bus_v1" = lega_bus_best.pt (never saw the val cameras), "base" = CrowdHuman model.
                     # Not the champion lega_bus_v3.pt: it trained on the val cameras
CONFS = [0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4]
# Optional: the folder of YOUR dataset, e.g. "/kaggle/input/<your-dataset-slug>".
DATA_DIR = None

SMOKE = os.environ.get("LEGA_SMOKE") == "1"          # local CPU smoke test only
if SMOKE:
    EPOCHS, BATCH, TRAIN_HOURS = 1, 4, None
else:
    !pip -q install "ultralytics>=8.4.211" huggingface_hub

import random, shutil, json, zipfile, sys
from pathlib import Path
import numpy as np
import torch
DEVICE = 0 if torch.cuda.is_available() else "cpu"
print("device:", torch.cuda.get_device_name(0) if DEVICE == 0 else "CPU (turn on the GPU accelerator on Kaggle!)")
ON_KAGGLE = Path("/kaggle/input").exists()
WORK = Path("/kaggle/working") if ON_KAGGLE else Path("runs/bus_v2_smoke")
TMP = Path("/kaggle/temp") if ON_KAGGLE else WORK / "tmp"
WORK.mkdir(parents=True, exist_ok=True); TMP.mkdir(parents=True, exist_ok=True)
""")

code(r"""
# 2. Find the uploaded dataset (unpacked or zip) and copy it somewhere writable
INPUT = Path(os.environ.get("LEGA_DATA") or (DATA_DIR if DATA_DIR and Path(DATA_DIR).exists() else "/kaggle/input"))
print("searching for the dataset in:", INPUT)
found = [p.parent for p in INPUT.rglob("manifest.json") if (p.parent / "tj_augment.py").exists()]
if not found:
    for z in INPUT.rglob("*.zip"):
        print("unzipping", z)
        zipfile.ZipFile(z).extractall(TMP / "unzipped")
    found = [p.parent for p in (TMP / "unzipped").rglob("manifest.json") if (p.parent / "tj_augment.py").exists()]
assert found, "lega_publicmix_yolo not found: attach it via Add Input"
SRC = found[0]
DS = TMP / "publicmix_yolo"
if DS.resolve() != SRC.resolve():
    shutil.rmtree(DS, ignore_errors=True)
    shutil.copytree(SRC, DS)
if SMOKE:   # keep a handful of images per split and per test set
    for d in [DS / "images" / "train", DS / "images" / "val", *[(t / "images") for t in (DS / "tests").iterdir()]]:
        for p in sorted(d.iterdir())[8:]:
            p.unlink()
    for s in ("train", "val"):
        keep = {p.stem for p in (DS / "images" / s).iterdir()}
        for lab in (DS / "labels" / s).iterdir():
            if lab.stem not in keep:
                lab.unlink()
(DS / "data.yaml").write_text(f"path: {DS.resolve()}\ntrain: images/train\nval: images/val\nnames:\n  0: head\n")
print(json.loads((DS / "manifest.json").read_text())["counts"])
sys.path.insert(0, str(DS))
import tj_augment

CHAMPION = str(DS / "lega_bus_v3.pt")
BUS_V1 = str(DS / "lega_bus_best.pt")
from huggingface_hub import hf_hub_download
BASE = hf_hub_download("wesjos/YOLO26n-Crowdhuman-Head-Detection", "best.pt", local_dir=TMP / "base")
""")

code(r"""
# 3. TJ-style degraded copies of every training frame
import cv2
rng = random.Random(0)
train_imgs = sorted(p for p in (DS / "images" / "train").iterdir() if not p.name.startswith("aug"))
for copy in range(AUG_COPIES):
    for p in train_imgs:
        im = cv2.imread(str(p)); lab = DS / "labels" / "train" / f"{p.stem}.txt"
        rows = [list(map(float, l.split()[1:])) for l in lab.read_text().splitlines() if l.strip()]
        boxes = np.array([[x - w / 2, y - h / 2, x + w / 2, y + h / 2] for x, y, w, h in rows]).reshape(-1, 4)
        out, nb = tj_augment.degrade(im, boxes, rng)
        name = f"aug{copy}__{p.stem}"
        cv2.imwrite(str(DS / "images" / "train" / f"{name}.jpg"), out)
        (DS / "labels" / "train" / f"{name}.txt").write_text("".join(
            f"0 {(a + c) / 2:.6f} {(b + d) / 2:.6f} {c - a:.6f} {d - b:.6f}\n" for a, b, c, d in nb))
print("training frames:", len(list((DS / "images" / "train").iterdir())))

# sanity check: 3 degraded frames with their boxes
import matplotlib.pyplot as plt
fig, axes = plt.subplots(1, 3, figsize=(18, 5))
for ax, p in zip(axes, random.Random(1).sample(sorted((DS / "images" / "train").glob("aug0__*")), 3)):
    im = cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2RGB); h, w = im.shape[:2]
    for line in (DS / "labels" / "train" / f"{p.stem}.txt").read_text().splitlines():
        _, cx, cy, bw, bh = map(float, line.split())
        cv2.rectangle(im, (int((cx - bw / 2) * w), int((cy - bh / 2) * h)), (int((cx + bw / 2) * w), int((cy + bh / 2) * h)), (0, 255, 0), 1)
    ax.imshow(im); ax.set_title(p.name[:40]); ax.axis("off")
plt.show()
""")

md(r"""
## Metrics (scored against head points)
- **count MAE / bias**: mean |predicted − true| and mean (predicted − true) heads per image.
- **recall / precision**: a box is correct if it contains an unclaimed head point (highest confidence first).
- conf is chosen on **val** (box centres as points), then every test set is scored at that conf.
""")

code(r"""
# 4. Evaluation helpers
from ultralytics import YOLO

def val_points():
    out = {}
    for p in sorted((DS / "images" / "val").iterdir()):
        h, w = cv2.imread(str(p)).shape[:2]
        rows = [list(map(float, l.split()[1:])) for l in (DS / "labels" / "val" / f"{p.stem}.txt").read_text().splitlines() if l.strip()]
        out[p] = np.array([[x * w, y * h] for x, y, _, _ in rows]).reshape(-1, 2)
    return out

SETS = {"val": val_points()}
for t in sorted((DS / "tests").iterdir()):
    pts = json.loads((t / "points.json").read_text())
    SETS[t.name] = {t / "images" / k: np.array(v, float).reshape(-1, 2) for k, v in pts.items() if (t / "images" / k).exists()}

def predict(m, images, imgsz):
    out = {}
    for i in range(0, len(images), 32):
        b = images[i:i + 32]
        for p, r in zip(b, m.predict([str(x) for x in b], conf=min(CONFS), imgsz=imgsz, device=DEVICE, verbose=False)):
            out[p] = (r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy())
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

def score(preds, points, conf):
    gt, pr, TP, FP, FN = [], [], 0, 0, 0
    for k, (b, s) in preds.items():
        keep = s >= conf; p = points[k]
        tp, fp, fn = match(b[keep], s[keep], p); TP += tp; FP += fp; FN += fn
        gt.append(len(p)); pr.append(int(keep.sum()))
    gt, pr = np.array(gt), np.array(pr)
    return {"conf": conf, "n": len(gt), "count_MAE": round(float(np.abs(pr - gt).mean()), 2),
            "bias": round(float((pr - gt).mean()), 2),
            "precision": round(TP / max(TP + FP, 1), 3), "recall": round(TP / max(TP + FN, 1), 3)}

def evaluate(weights, name, imgsz, conf=None):
    m = YOLO(weights)
    preds = {s: predict(m, sorted(pts), imgsz) for s, pts in SETS.items()}
    if conf is None:
        conf = min((score(preds["val"], SETS["val"], c) for c in CONFS), key=lambda r: r["count_MAE"])["conf"]
    res = {s: score(preds[s], SETS[s], conf) for s in SETS}
    print(name)
    for s, r in res.items():
        print(f"  {s:14s} recall {r['recall']:.2f}  MAE {r['count_MAE']:.2f}  bias {r['bias']:+.2f}  (conf {conf}, {imgsz} px)")
    return res

# The champion trained on the val cameras, so it keeps its own conf; compare on the test slices.
before = evaluate(CHAMPION, "BEFORE: champion lega_bus_v3.pt (conf from run 2)", 640, conf=0.3)
""")

code(r"""
# 5. Train on the public mix + TJ-style copies
start = {"bus_v1": BUS_V1, "base": BASE}[START]
print("start weights:", start)
model = YOLO(start)
model.train(data=str(DS / "data.yaml"), epochs=EPOCHS, time=TRAIN_HOURS, imgsz=IMGSZ, batch=BATCH, device=DEVICE,
            project=str((TMP / "runs").resolve()), name="bus_v5", exist_ok=True, patience=20, plots=True,
            workers=0 if SMOKE else 4)
BEST = TMP / "runs" / "bus_v5" / "weights" / "best.pt"
""")

code(r"""
# 6. Evaluate, compare, save outputs
after = evaluate(str(BEST), f"AFTER: run 4 at {IMGSZ} px", IMGSZ)
after_640 = after if IMGSZ == 640 else evaluate(str(BEST), "AFTER: run 4 at 640 px (CPU cost of the champion)", 640)
unseen = [s for s in SETS if s not in ("val", "xiamenbus")]
gain = {s: round(after[s]["recall"] - before[s]["recall"], 3) for s in unseen}
xb_drop = round(before["xiamenbus"]["count_MAE"] - after["xiamenbus"]["count_MAE"], 2)
print("recall gain on unseen cameras:", gain, "| XiamenBus MAE change (positive = better):", xb_drop)
shutil.copy(BEST, WORK / "lega_bus_v5.pt")
res = TMP / "runs" / "bus_v5" / "results.png"
if res.exists():
    shutil.copy(res, WORK / "results.png")
json.dump({"before": before, "after": after, "after_640": after_640, "recall_gain_unseen": gain, "start": START,
           "epochs": EPOCHS, "train_hours": TRAIN_HOURS,
           "imgsz": IMGSZ, "aug_copies": AUG_COPIES, "manifest": json.loads((DS / "manifest.json").read_text()),
           "protocol": "conf chosen on val; tests scored against head points"},
          open(WORK / "metrics.json", "w"), indent=2)
print("Saved to", WORK, ": lega_bus_v5.pt, metrics.json, results.png")
""")

md(r"""
## After the run
1. Output tab → download `lega_bus_v5.pt`, `metrics.json`, `results.png` into `training/output/<run>/` (git-ignored).
2. Weights → `models/`. Check on CPU: `python benchmarks/eval_slices.py --weights models/lega_bus_v5.pt --name <date>_unseen_v5` and `python benchmarks/eval_points.py --weights models/lega_bus_v5.pt --name <date>_xiamenbus_v5`.
3. `metrics.json` + `results.png` → `benchmarks/results/<date>_bus_v5/`, and a row in `benchmarks/LEADERBOARD.md`.
4. Promote to champion only if recall rises on the unseen slices and XiamenBus test holds (plan section 6). At 960 px, also rerun `benchmarks/load_test.py`: inference costs about 2.25 times more CPU than at 640. Comparing runs on the unseen slices makes them a selection set, so the hand-labelled TJ frames stay untouched until one run is chosen, and are scored once as the final test.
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
ap.add_argument("--out", default=str(Path(__file__).with_name("bus_v2_publicmix.ipynb")))
out = Path(ap.parse_args().out)
out.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("wrote", out)
