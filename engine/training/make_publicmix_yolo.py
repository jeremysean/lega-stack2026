"""Build the public-mix head dataset for the bus v2 retrain (#6, plan section 6).

Why: the champion (XiamenBus only) finds 0.90 of heads on XiamenBus but 0.15 to 0.38 on other bus
cameras. This mix adds public bus CCTV with other views: fisheye aisle (Mono), door cameras
(PassengerHead, bus-counter), synthetic renders with many small far heads (hihi Screenshot_*) and
real TJ bus stop CCTV with many far and hijab heads (head-0nbge, its head and hijab classes are both
heads).

Splits:
  train  XiamenBus train, most of Mono, PassengerHead and bus-counter, all synthetic renders and TJ
         bus stop frames
  val    XiamenBus val (the champion's held-out 100) and one group in ten of Mono, PassengerHead and
         bus-counter. Conf is picked here, so no starting model may have trained on it: start from
         the champion, which saw only XiamenBus train.
  tests  never trained on, scored against head points: XiamenBus test and every slice under
         data/unseen/ (aisle_fisheye, standing_area, door_view)

Leakage rules. The uploaders' splits are ignored: they cut consecutive video frames at random, so
val held copies of training frames (13 Dec 2026 audit). Roboflow exports also keep augmented copies
of one source frame (`<stem>_jpg.rf.<hash>`); each source frame is kept once. A group is one clip
(from the file name) joined with every near-identical frame, and a group goes to one split. XiamenBus
keeps make_xiamenbus_yolo.py's split, minus the 17 train frames near-identical to a val frame (the
champion trained on those). After the build, check_leaks() stops if any val or test frame is a
near-duplicate of a training frame. The one exception is XiamenBus test against XiamenBus train: the
dataset's own split shares cameras, so XiamenBus test measures seen cameras, and the unseen slices
measure new ones. Val shares cameras, never frames, with train.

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
import numpy as np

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
# tjhalte: one camera, so any val frame would be a neighbour of training frames.
TRAIN_ONLY = {"synthetic", "tjhalte"}
ROBOFLOW_COPY = re.compile(r"_(jpe?g|png)\.rf\.[0-9a-f]+$")
# File stem -> clip. PassengerHead only carries a running number; its near-identical frames sit up
# to about 150 numbers apart, and the similarity join covers the rest.
CLIP = {
    "buscounter": r"_\d+$",  # camera_date_time_segNNN_frame
    "mono": r"_\d+$",  # bus_0-date-start-end-camera_frame
}
NUMBER_BLOCK = 200
# Cosine of mean-removed 32x24 grey thumbnails. Repeats and frames a moment apart score above it;
# the closest unseen-test to training pair scored 0.73 in the 13 Dec audit.
NEAR_DUPLICATE = 0.95
VAL_EVERY = 10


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


def thumb(image: Path) -> np.ndarray:
    g = cv2.imread(str(image), cv2.IMREAD_GRAYSCALE)
    v = cv2.resize(g, (32, 24), interpolation=cv2.INTER_AREA).astype(np.float32).ravel()
    v -= v.mean()
    return v / (np.linalg.norm(v) + 1e-6)


def clip_of(source: str, stem: str) -> str:
    if source in CLIP:
        return re.sub(CLIP[source], "", stem)
    return str(int(stem) // NUMBER_BLOCK)


def val_keys(source: str, frames: dict[str, Path]) -> set[str]:
    """Keys of the frames held out for val: every VAL_EVERY-th group of clip + near-identical frames."""
    keys = sorted(frames)
    parent = list(range(len(keys)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    first: dict[str, int] = {}
    for i, k in enumerate(keys):
        parent[root(i)] = root(first.setdefault(clip_of(source, k), i))
    v = np.stack([thumb(frames[k]) for k in keys])
    for i, j in zip(*np.nonzero(np.triu(v @ v.T, 1) > NEAR_DUPLICATE), strict=True):
        parent[root(int(i))] = root(int(j))
    held = set(sorted({root(i) for i in range(len(keys))})[::VAL_EVERY])
    return {k for i, k in enumerate(keys) if root(i) in held}


def check_leaks(out: Path) -> dict[str, float]:
    """Highest similarity of each val/test set to training; stops the build above NEAR_DUPLICATE."""
    train = sorted((out / "images" / "train").iterdir())
    tv = np.stack([thumb(p) for p in train])
    xiamen = np.array([p.name.startswith("xiamenbus__") for p in train])
    sets = {"val": sorted((out / "images" / "val").iterdir())}
    for t in sorted((out / "tests").iterdir()):
        sets[f"test:{t.name}"] = sorted((t / "images").iterdir())
    report = {}
    for name, paths in sets.items():
        sims = np.stack([thumb(p) for p in paths]) @ tv.T
        if name == "test:xiamenbus":
            sims[:, xiamen] = -1
        i, j = np.unravel_index(int(sims.argmax()), sims.shape)
        report[name] = round(float(sims[i, j]), 3)
        if sims[i, j] > NEAR_DUPLICATE:
            raise SystemExit(
                f"leak: {paths[i].name} ({name}) ~ {train[j].name} (train), {sims[i, j]:.3f}"
            )
    return report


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
    xval = sorted((xb / "images" / "val").iterdir())
    vv = np.stack([thumb(p) for p in xval])
    for s in ("train", "val"):
        for image in sorted((xb / "images" / s).iterdir()):
            if s == "train" and float((vv @ thumb(image)).max()) > NEAR_DUPLICATE:
                continue
            label = xb / "labels" / s / f"{image.stem}.txt"
            put(out, s, f"xiamenbus__{image.name}", image, label.read_text("utf-8").splitlines())
            counts.setdefault("xiamenbus", {}).setdefault(s, 0)
            counts["xiamenbus"][s] += 1

    # source -> frame key -> (image, YOLO lines)
    sources: dict[str, dict[str, tuple[Path, list[str]]]] = {}
    for name, folder, pattern, classes, _ in ROBOFLOW:
        frames: dict[str, tuple[Path, list[str]]] = {}
        for image in sorted((RF / folder).glob("*/images/*")):
            key = ROBOFLOW_COPY.sub("", image.stem)
            if re.search(pattern, image.name) and key not in frames:
                label = image.parent.parent / "labels" / f"{image.stem}.txt"
                frames[key] = (image, yolo_boxes(label, classes))
        sources[name] = frames

    for name, frames in sources.items():
        held = set() if name in TRAIN_ONLY else val_keys(name, {k: f[0] for k, f in frames.items()})
        for key, (image, lines) in frames.items():
            split = "val" if key in held else "train"
            put(out, split, f"{name}__{image.name}", image, lines)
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
    leak_check = check_leaks(out)
    (out / "data.yaml").write_text(
        "path: .\ntrain: images/train\nval: images/val\nnames:\n  0: head\n", encoding="utf-8"
    )
    shutil.copy2(Path(__file__).with_name("tj_augment.py"), out / "tj_augment.py")
    for weights in ("lega_bus_best.pt", "lega_bus_v2.pt"):
        shutil.copy2(ROOT / "models" / weights, out / weights)
    manifest = {
        "counts": counts,
        "tests": {p.name: len(list((p / "images").iterdir())) for p in sorted(tests.iterdir())},
        "leak_check_max_similarity_to_train": leak_check,
        "sources": {
            "xiamenbus": "github.com/AIOTGzg/PA-CAE, no licence stated, keep private",
            **{n: f"universe.roboflow.com ({f}), {lic}" for n, f, _, _, lic in ROBOFLOW},
        },
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest["counts"]), json.dumps(manifest["tests"]), json.dumps(leak_check))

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
