"""Build the public-mix head dataset for the bus v2 retrain (#6, plan section 6).

Why: the champion (XiamenBus only) finds 0.90 of heads on XiamenBus but 0.15 to 0.38 on other bus
cameras. This mix adds public bus CCTV with other views: fisheye aisle (Mono), door cameras
(PassengerHead, bus-counter), synthetic renders with many small far heads (hihi Screenshot_*) and
real TJ bus stop CCTV with many far and hijab heads (head-0nbge, its head and hijab classes are both
heads).

Splits:
  train  XiamenBus train + the train and valid splits of each Roboflow set + synthetic renders
         + TJ bus stop frames
  val    XiamenBus val + the test splits of each Roboflow set (conf is picked here)

Roboflow exports keep augmented copies of one source frame (`<stem>_jpg.rf.<hash>`), sometimes in
more than one split. Each source frame is kept once, in val if any copy is in a test split.
  tests  never trained on, scored against head points: XiamenBus test and every slice under
         data/unseen/ (aisle_fisheye, standing_area, door_view)

No test frame is a near-duplicate of a training frame (dHash, checked 12 and 13 Dec 2026).

Usage (engine/, after the Roboflow downloads, make_xiamenbus_yolo.py and import_roboflow.py):
  python training/make_publicmix_yolo.py
Writes data/publicmix_yolo/ and training/upload/lega_publicmix_yolo.zip (keep the Kaggle copy
private: XiamenBus states no licence).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import zipfile
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
RF = ROOT / "data" / "roboflow"

# (name, export folder, file name filter, head classes, licence)
ROBOFLOW = [
    ("mono", "train_mono-bus-head", "", ("0",), "CC BY 4.0"),
    ("passengerhead", "train_passengerhead", "", ("0",), "CC BY 4.0"),
    ("buscounter", "train_bus-counter", "", ("0",), "CC BY 4.0"),
    ("synthetic", "test_bus-head-detection-hihi", r"^Screenshot_", ("0",), "CC BY 4.0"),
    ("tjhalte", "train_tj-halte-head", "", ("0", "1"), "CC BY 4.0"),
]
# synthetic: rendered heads would pull the conf picked on val away from real CCTV.
# tjhalte: one camera, so its test split holds neighbouring frames of the same footage.
TRAIN_ONLY = {"synthetic", "tjhalte"}
ROBOFLOW_COPY = re.compile(r"_(jpe?g|png)\.rf\.[0-9a-f]+$")


def yolo_boxes(label: Path, classes: tuple[str, ...]) -> list[str]:
    """Head-class lines as class-0 YOLO boxes. Polygons become their bounding box."""
    lines = []
    for raw in label.read_text("utf-8").splitlines():
        p = raw.split()
        if not p or p[0] not in classes:
            continue
        v = [float(x) for x in p[1:]]
        if len(v) > 4:
            xs, ys = v[0::2], v[1::2]
            v = [
                (min(xs) + max(xs)) / 2,
                (min(ys) + max(ys)) / 2,
                max(xs) - min(xs),
                max(ys) - min(ys),
            ]
        lines.append("0 " + " ".join(f"{x:.6f}" for x in v))
    return lines


def put(out: Path, split: str, name: str, image: Path, lines: list[str]) -> None:
    shutil.copy2(image, out / "images" / split / name)
    (out / "labels" / split / f"{Path(name).stem}.txt").write_text(
        "\n".join(lines) + ("\n" if lines else ""), encoding="utf-8"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/publicmix_yolo")
    ap.add_argument("--no-zip", action="store_true")
    args = ap.parse_args()

    out = ROOT / args.out
    if out.exists() and not (out / "manifest.json").exists():
        raise SystemExit(f"{out} exists and is not an earlier build, refusing to delete it")
    if out.exists():
        shutil.rmtree(out)
    for s in ("train", "val"):
        (out / "images" / s).mkdir(parents=True)
        (out / "labels" / s).mkdir(parents=True)
    counts: dict[str, dict[str, int]] = {}

    xb = ROOT / "data" / "xiamenbus_yolo"
    for s in ("train", "val"):
        for image in sorted((xb / "images" / s).iterdir()):
            label = xb / "labels" / s / f"{image.stem}.txt"
            put(out, s, f"xiamenbus__{image.name}", image, label.read_text("utf-8").splitlines())
            counts.setdefault("xiamenbus", {}).setdefault(s, 0)
            counts["xiamenbus"][s] += 1

    for name, folder, pattern, classes, _ in ROBOFLOW:
        frames: dict[str, list[Path]] = {}
        for image in sorted((RF / folder).glob("*/images/*")):
            if re.search(pattern, image.name):
                frames.setdefault(ROBOFLOW_COPY.sub("", image.stem), []).append(image)
        for copies in frames.values():
            in_test = any(c.parent.parent.name == "test" for c in copies)
            split = "val" if in_test and name not in TRAIN_ONLY else "train"
            image = copies[0]
            label = image.parent.parent / "labels" / f"{image.stem}.txt"
            put(out, split, f"{name}__{image.name}", image, yolo_boxes(label, classes))
            counts.setdefault(name, {}).setdefault(split, 0)
            counts[name][split] += 1

    tests = out / "tests"
    xt = tests / "xiamenbus"
    (xt / "images").mkdir(parents=True)
    pts = json.loads((xb / "points_test.json").read_text("utf-8"))
    for f in pts:
        shutil.copy2(xb / "images" / "test" / f, xt / "images" / f)
    (xt / "points.json").write_text(json.dumps(pts) + "\n", encoding="utf-8")
    for slice_dir in sorted((ROOT / "data" / "unseen").iterdir()):
        if (slice_dir / "points.json").exists():
            shutil.copytree(slice_dir / "images", tests / slice_dir.name / "images")
            shutil.copy2(slice_dir / "points.json", tests / slice_dir.name / "points.json")

    bad = [p for p in (out / "images").rglob("*") if p.is_file() and cv2.imread(str(p)) is None]
    if bad:
        raise SystemExit(f"unreadable images: {bad[:5]}")
    (out / "data.yaml").write_text(
        "path: .\ntrain: images/train\nval: images/val\nnames:\n  0: head\n", encoding="utf-8"
    )
    shutil.copy2(Path(__file__).with_name("tj_augment.py"), out / "tj_augment.py")
    for weights in ("lega_bus_best.pt", "lega_bus_v2.pt"):
        shutil.copy2(ROOT / "models" / weights, out / weights)
    manifest = {
        "counts": counts,
        "tests": {p.name: len(list((p / "images").iterdir())) for p in sorted(tests.iterdir())},
        "sources": {
            "xiamenbus": "github.com/AIOTGzg/PA-CAE, no licence stated, keep private",
            **{n: f"universe.roboflow.com ({f}), {lic}" for n, f, _, _, lic in ROBOFLOW},
        },
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest["counts"]), json.dumps(manifest["tests"]))

    if not args.no_zip:
        z = ROOT / "training" / "upload" / "lega_publicmix_yolo.zip"
        z.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z, "w", zipfile.ZIP_STORED) as zf:
            for p in sorted(out.rglob("*")):
                if p.is_file():
                    zf.write(p, Path("lega_publicmix_yolo") / p.relative_to(out))
        print(f"wrote {z.relative_to(ROOT)} ({z.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
