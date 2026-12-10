"""Builds scut_head_finetune.ipynb (Kaggle). Edit the cells HERE, never the .ipynb, then run:
  python training/make_scut_notebook.py
(tests/ checks that the committed notebook matches this generator.)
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
# Lega: fine-tune a head detector for bus CCTV (Kaggle)

**Goal:** start from a head detector already trained on CrowdHuman, fine-tune it on **SCUT-HEAD** (Part A = classroom surveillance cameras, close to a ceiling bus camera), and measure whether it gets better at counting heads from above.

**Before you run (Kaggle settings, right panel):**
1. *Session options → Accelerator:* **GPU T4 x2** (or P100). Only one GPU is used.
2. *Session options → Internet:* **On** (needed for `pip` and the 5.6 MB base model). Kaggle requires a phone-verified account for GPU + internet.
3. *Input → Add Input* (**optional**), one of:
   - **Upload your own copy**: *Add Input → Upload → New Dataset*, drop `scut_head.tar` (DatasetNinja, 578 MB), keep it Private. Kaggle may unpack it or keep the .tar; both work.
   - Or search **SCUT-HEAD** and add a public one (e.g. `hoangxuanviet/scut-head`); the notebook detects Pascal VOC or Supervisely layout.
   - Or attach nothing: cell 2 downloads SCUT-HEAD (500 MB) from Hugging Face, under a minute on Kaggle.

Then *Run All*. About 30–45 min on a T4 for 30 epochs. Outputs land in `/kaggle/working/` (right panel → Output): `lega_head_best.pt`, `metrics.json`, `results.png`.

Licences: base model AGPL-3.0 + CC-BY-NC-4.0 (trained on CrowdHuman). Check SCUT-HEAD's licence before citing. Competition/research use only.
""")

code(r"""
# 1. Settings + install
EPOCHS = 30          # lower to 10-15 if your session is short
IMGSZ = 640
BATCH = 16
TRAIN_PARTS = ["A", "B"]   # Part B (web images) adds variety; use ["A"] for classroom-only
EVAL_PART = "A"            # evaluate on Part A test: the camera angle closest to a bus
# Optional: the folder of YOUR SCUT-HEAD input, e.g. "/kaggle/input/<your-dataset-slug>".
# Leave None: every attached input under /kaggle/input is searched (no personal paths in the repo).
SCUT_DIR = None

!pip -q install "ultralytics>=8.4.211" huggingface_hub
import os, random, shutil, json, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
import torch
print("GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "NONE - turn on the GPU accelerator!")
WORK = Path("/kaggle/working")
TMP = Path("/kaggle/temp")      # scratch space; not saved with the notebook output
TMP.mkdir(parents=True, exist_ok=True)
""")

code(r"""
# 2. Find SCUT-HEAD and load it into one common list. Three sources work:
#   a) your upload of DatasetNinja's scut_head.tar (Supervisely format: train|val|test/ann/*.jpg.json + img/)
#      (Kaggle may unpack it for you, or keep the .tar; both are handled)
#   b) a Kaggle input in Pascal VOC layout (Annotations/ + JPEGImages/ + ImageSets/Main/*.txt)
#   c) nothing attached -> download the VOC zip from Hugging Face (500 MB)
import tarfile
from collections import Counter
from huggingface_hub import hf_hub_download

INPUT = Path(SCUT_DIR) if SCUT_DIR and Path(SCUT_DIR).exists() else Path("/kaggle/input")
print("searching for SCUT-HEAD in:", INPUT)

def part_of(stem):
    return "A" if stem.startswith("PartA") else "B" if stem.startswith("PartB") else "?"

def unpack_archives(base):
    # /kaggle/input is read-only, so unpack any .tar into scratch space once
    out = TMP / "unpacked"
    out.mkdir(parents=True, exist_ok=True)
    for a in [p for p in Path(base).rglob("*") if p.name.endswith((".tar", ".tar.gz", ".tgz"))]:
        dst = out / a.name.split(".")[0]
        if not dst.exists():
            print("unpacking", a)
            with tarfile.open(a) as t:
                t.extractall(dst)
    return out

def load_supervisely(base):
    recs = []
    for meta in Path(base).rglob("meta.json"):
        root = meta.parent
        for split in ("train", "val", "test"):
            for ann in (root / split / "ann").glob("*.json"):
                img = root / split / "img" / ann.name[:-5]          # PartA_00001.jpg.json -> PartA_00001.jpg
                if not img.exists():
                    continue
                j = json.loads(ann.read_text())
                boxes = []
                for o in j["objects"]:
                    if o.get("geometryType") != "rectangle":
                        continue
                    (ax, ay), (bx, by) = o["points"]["exterior"][:2]
                    boxes.append((min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)))
                recs.append({"img": img, "split": split, "part": part_of(img.stem),
                             "w": j["size"]["width"], "h": j["size"]["height"], "boxes": boxes})
    return recs

def load_voc(base):
    # Image and XML share a stem (PartA_00000.jpg / .xml). The <filename> tag inside the XML is NOT reliable.
    recs = []
    for ann_dir in Path(base).rglob("Annotations"):
        d = ann_dir.parent
        if not (d / "JPEGImages").is_dir():
            continue
        ids_all = sorted(p.stem for p in ann_dir.glob("*.xml"))
        for split in ("train", "val", "test"):
            f = d / "ImageSets" / "Main" / f"{split}.txt"
            if f.exists():
                ids = f.read_text().split()
            else:  # no official split -> deterministic 70/15/15
                ids = ids_all[:]
                random.Random(0).shuffle(ids)
                a, b = int(.7 * len(ids)), int(.85 * len(ids))
                ids = {"train": ids[:a], "val": ids[a:b], "test": ids[b:]}[split]
            for i in ids:
                img, xml = d / "JPEGImages" / f"{i}.jpg", ann_dir / f"{i}.xml"
                if not (img.exists() and xml.exists()):
                    continue
                root = ET.parse(xml).getroot()
                boxes = [tuple(float(o.find("bndbox").find(k).text) for k in ("xmin", "ymin", "xmax", "ymax"))
                         for o in root.iter("object")]
                recs.append({"img": img, "split": split, "part": part_of(i),
                             "w": float(root.find("size/width").text), "h": float(root.find("size/height").text),
                             "boxes": boxes})
    return recs

records = []
if INPUT.exists():
    records = load_supervisely(INPUT) or load_voc(INPUT)
    if not records:
        unpacked = unpack_archives(INPUT)
        records = load_supervisely(unpacked) or load_voc(unpacked)
if not records:
    print("No SCUT-HEAD input attached -> downloading from Hugging Face (500 MB)...")
    z = hf_hub_download("hieupth/scut_head", "scut_head_part001.zip", repo_type="dataset", local_dir=TMP)
    with zipfile.ZipFile(z) as zf:
        zf.extractall(TMP / "scut_raw")
    os.remove(z)
    records = load_voc(TMP / "scut_raw")
assert records, "SCUT-HEAD not found. Attach it via Add Input, or turn Internet on."
print("images per (split, part):", dict(Counter((r["split"], r["part"]) for r in records)))
print("head boxes:", sum(len(r["boxes"]) for r in records))

BASE = hf_hub_download("wesjos/YOLO26n-Crowdhuman-Head-Detection", "best.pt", local_dir=TMP / "base")
print("base model:", BASE)
""")

code(r"""
# 3. Write a YOLO dataset: train = TRAIN_PARTS train split; val/test = EVAL_PART val/test split (official splits)
DS = TMP / "heads_yolo"
shutil.rmtree(DS, ignore_errors=True)

def link(src, dst):
    try:
        os.symlink(src, dst)       # no copy: saves disk
    except OSError:
        shutil.copy(src, dst)      # e.g. Windows without symlink rights

def yolo_lines(r):
    out = []
    for x1, y1, x2, y2 in r["boxes"]:
        x1, y1, x2, y2 = max(0, x1), max(0, y1), min(r["w"], x2), min(r["h"], y2)
        if x2 - x1 < 1 or y2 - y1 < 1:
            continue
        out.append(f"0 {(x1+x2)/2/r['w']:.6f} {(y1+y2)/2/r['h']:.6f} {(x2-x1)/r['w']:.6f} {(y2-y1)/r['h']:.6f}")
    return out

targets = {
    "train": lambda r: r["split"] == "train" and r["part"] in TRAIN_PARTS,
    "val":   lambda r: r["split"] == "val" and r["part"] == EVAL_PART,
    "test":  lambda r: r["split"] == "test" and r["part"] == EVAL_PART,
}
counts = {}
for target, keep in targets.items():
    (DS / "images" / target).mkdir(parents=True, exist_ok=True)
    (DS / "labels" / target).mkdir(parents=True, exist_ok=True)
    n = 0
    for r in records:
        if not keep(r):
            continue
        link(r["img"], DS / "images" / target / r["img"].name)
        (DS / "labels" / target / f"{r['img'].stem}.txt").write_text("\n".join(yolo_lines(r)))
        n += 1
    counts[target] = n
print(counts)

(DS / "data.yaml").write_text(f"path: {DS}\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n  0: head\n")
""")

code(r"""
# 4. Sanity check: draw labels on 3 random training images (should show boxes on heads)
import cv2, matplotlib.pyplot as plt
samples = random.Random(1).sample(sorted((DS / "images" / "train").iterdir()), 3)
fig, axes = plt.subplots(1, 3, figsize=(18, 5))
for ax, p in zip(axes, samples):
    im = cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2RGB); h, w = im.shape[:2]
    for line in (DS / "labels" / "train" / f"{p.stem}.txt").read_text().splitlines():
        _, cx, cy, bw, bh = map(float, line.split())
        cv2.rectangle(im, (int((cx-bw/2)*w), int((cy-bh/2)*h)), (int((cx+bw/2)*w), int((cy+bh/2)*h)), (255, 200, 0), 2)
    ax.imshow(im); ax.set_title(p.name); ax.axis("off")
plt.show()
""")

md(r"""
## Metrics
- **mAP50 / mAP50-95**: standard detection quality.
- **Count MAE**: average absolute difference between predicted and true head count per image. This is the number Lega actually uses, so it is the one to report.
""")

code(r"""
# 5. Helper: evaluate a model on the test split (mAP + count error)
from ultralytics import YOLO
import numpy as np

def evaluate(weights, conf=0.25):
    m = YOLO(weights)
    v = m.val(data=str(DS / "data.yaml"), split="test", imgsz=IMGSZ, batch=BATCH, device=0, verbose=False, plots=False)
    errs, rel = [], []
    imgs = sorted((DS / "images" / "test").iterdir())
    for i in range(0, len(imgs), 32):
        for img, r in zip(imgs[i:i+32], m.predict([str(p) for p in imgs[i:i+32]], conf=conf, imgsz=IMGSZ, device=0, verbose=False)):
            gt = len((DS / "labels" / "test" / f"{img.stem}.txt").read_text().splitlines())
            pred = len(r.boxes)
            errs.append(abs(pred - gt)); rel.append(abs(pred - gt) / max(gt, 1))
    return {"mAP50": round(float(v.box.map50), 3), "mAP50_95": round(float(v.box.map), 3),
            "count_MAE": round(float(np.mean(errs)), 2), "count_rel_err": round(float(np.mean(rel)), 3),
            "test_images": len(imgs)}

before = evaluate(BASE)
print("BEFORE fine-tuning:", before)
""")

code(r"""
# 6. Fine-tune
model = YOLO(BASE)
model.train(data=str(DS / "data.yaml"), epochs=EPOCHS, imgsz=IMGSZ, batch=BATCH, device=0,
            project=str(TMP / "runs"), name="scut_ft", exist_ok=True, patience=10, plots=True, workers=4)
BEST = TMP / "runs" / "scut_ft" / "weights" / "best.pt"
""")

code(r"""
# 7. Evaluate, compare, save outputs
after = evaluate(str(BEST))
print("BEFORE:", before)
print("AFTER: ", after)
shutil.copy(BEST, WORK / "lega_head_best.pt")
res = TMP / "runs" / "scut_ft" / "results.png"
if res.exists():
    shutil.copy(res, WORK / "results.png")
json.dump({"before": before, "after": after, "epochs": EPOCHS, "imgsz": IMGSZ,
           "train_parts": TRAIN_PARTS, "eval": f"SCUT-HEAD Part {EVAL_PART} test", "splits": counts},
          open(WORK / "metrics.json", "w"), indent=2)
print("Saved to /kaggle/working: lega_head_best.pt, metrics.json, results.png")
""")

md(r"""
## After the run
1. Right panel → **Output** → download `lega_head_best.pt` and `metrics.json`.
2. Put the weights in `models/` of the lega-engine repo and run: `lega-engine --weights models/lega_head_best.pt count <folder>`
3. Save `metrics.json` (+ `results.png`) to `benchmarks/results/<date>_<name>/` and add a row to `benchmarks/LEADERBOARD.md`.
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
ap.add_argument("--out", default=str(Path(__file__).with_name("scut_head_finetune.ipynb")))
out = Path(ap.parse_args().out)
out.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("wrote", out)
