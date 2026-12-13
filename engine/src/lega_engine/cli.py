"""Command line for the occupancy engine.

Count heads in a folder of images (early detector test), write a CSV and blurred previews:
  lega-engine count samples/ --out runs/count
Estimate zone levels for one bus snapshot with a camera profile:
  lega-engine estimate --profile profiles/example_new_single.json --frame front=path.jpg --frame rear=path2.jpg
Show / download weights:
  lega-engine weights [--fetch base]
(`python -m lega_engine ...` works the same without installing the script.)

Previews blur every detected head by default (privacy). Use --no-blur only on images you may show unblurred.
"""

from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

import cv2

from . import weights as W
from .detect import DEFAULT_CONF, HeadDetector
from .occupancy import Profile, estimate_burst

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def preview(image, heads, blur: bool):
    out = image.copy()
    for h in heads:
        x1, y1, x2, y2 = (int(round(v)) for v in (h.x1, h.y1, h.x2, h.y2))
        x1, y1 = max(x1, 0), max(y1, 0)
        if blur and x2 > x1 and y2 > y1:
            roi = out[y1:y2, x1:x2]
            k = max(3, ((x2 - x1) // 3) | 1)
            out[y1:y2, x1:x2] = cv2.GaussianBlur(roi, (k, k), 0)
        cv2.rectangle(out, (x1, y1), (x2, y2), (0, 200, 255), 2)
    cv2.putText(
        out, f"heads: {len(heads)}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 200, 255), 2
    )
    return out


def cmd_count(args) -> None:
    det = HeadDetector(args.weights, conf=args.conf)
    print(f"weights: {det.weights.name}, conf {det.conf}")
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in Path(args.folder).iterdir() if p.suffix.lower() in IMAGE_EXT)
    rows = []
    for f in files:
        img = cv2.imread(str(f))
        if img is None:
            print(f"skip (unreadable): {f.name}")
            continue
        t0 = time.perf_counter()
        heads = det.detect(img)
        ms = (time.perf_counter() - t0) * 1000
        rows.append({"file": f.name, "heads": len(heads), "ms": round(ms)})
        cv2.imwrite(
            str(out_dir / f"{f.stem}_heads.jpg"), preview(img, heads, blur=not args.no_blur)
        )
        print(f"{f.name}: {len(heads)} heads ({ms:.0f} ms)")
    with open(out_dir / "counts.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["file", "heads", "ms"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out_dir / 'counts.csv'}")


def cmd_estimate(args) -> None:
    profile = Profile.load(args.profile)
    cameras = profile.raw["cameras"]
    specs = []
    for spec in args.frame:
        cam, sep, path = spec.partition("=")
        if not sep or not cam or not path:
            raise SystemExit(f"--frame takes camera=path, got '{spec}'")
        if cam not in cameras:
            raise SystemExit(f"camera '{cam}' is not in the profile. Cameras: {', '.join(cameras)}")
        specs.append((cam, path))
    det = HeadDetector(args.weights, conf=args.conf)
    heads: dict[str, list] = {}
    for cam, path in specs:
        img = cv2.imread(path)
        if img is None:
            raise SystemExit(f"cannot read {path}")
        heads.setdefault(cam, []).append(det.detect(img))
        del img  # frames are not kept
    if len({len(v) for v in heads.values()}) > 1:
        raise SystemExit("give every camera the same number of frames")
    frames = [
        {cam: v[i] for cam, v in heads.items()} for i in range(len(next(iter(heads.values()))))
    ]
    print(json.dumps(estimate_burst(profile, frames), indent=2))


def cmd_weights(args) -> None:
    if args.fetch:
        print("downloaded", W.fetch(args.fetch))
    print(f"models folder: {W.models_dir()}  (override with LEGA_MODELS_DIR)")
    for r in W.status():
        print(f"  {r['name']:<18} {r['state']:<10} {r['file']}")


def main() -> None:
    ap = argparse.ArgumentParser(prog="lega-engine")
    ap.add_argument(
        "--weights",
        default=None,
        help="registry name (bus, scut, base) or a .pt path; default = champion",
    )
    ap.add_argument("--conf", type=float, default=DEFAULT_CONF)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("count", help="count heads in every image of a folder")
    c.add_argument("folder")
    c.add_argument("--out", default="runs/count")
    c.add_argument("--no-blur", action="store_true")
    c.set_defaults(func=cmd_count)
    e = sub.add_parser("estimate", help="zone levels for one bus snapshot")
    e.add_argument("--profile", required=True)
    e.add_argument(
        "--frame",
        action="append",
        required=True,
        help="camera=path, repeatable. Repeat a camera for a burst of frames from one stop",
    )
    e.set_defaults(func=cmd_estimate)
    w = sub.add_parser("weights", help="list model files and whether they are present")
    w.add_argument(
        "--fetch",
        choices=[n for n, m in W.MODELS.items() if m.hf],
        help="download from Hugging Face",
    )
    w.set_defaults(func=cmd_weights)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
