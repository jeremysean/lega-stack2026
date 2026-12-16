"""Merge one or two labellers' exports into the tj_like slice for eval_slices.py (#6).

The labeller (label_clear.html) and the clear frames stay outside the repo, so pass their folders in.

  python benchmarks/merge_tj_labels.py labels_clear_jeremy.csv [labels_clear_stevan.csv] \\
      --frames <STACK>/resource/Transjakarta/tj_footage/frames_clear \\
      --points points_clear_jeremy.json \\
      --skip-js <STACK>/resource/Transjakarta/tj_footage/label_tool/frames_clear.js

Writes images/, labels.csv and points.json for the kept frames to --out (default
data/unseen/tj_like, which git ignores). The frames in window.SKIP of --skip-js are left out
unless --keep names them (repeat --keep or --drop for each frame). With one export, level_b stays
blank, kappa is not computed and level_final is the level of that labeller. With two, a frame whose
levels differ keeps level_final blank and is listed, so agree on it together, fill level_final and
only then run eval_slices.py. heads_hand and --points come from the first export, so pass its
points file. Notes are tidied ("far = 1" becomes "far=1") and, with two labellers, joined with " / ".
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT.parent / "docs" / "TJ_FOOTAGE_LOG.md"
COLUMNS = [
    "file",
    "source",
    "bus_type",
    "view",
    "level_a",
    "level_b",
    "level_final",
    "heads_hand",
    "note",
]


def clip_urls() -> dict[int, str]:
    urls = {}
    for line in LOG.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*(\d+)\s*\|\s*\[[^\]]*\]\((https?://[^)]+)\)", line)
        if m:
            urls[int(m.group(1))] = m.group(2)
    return urls


def skipped(frames_js: Path | None) -> set[str]:
    """File names listed in window.SKIP of the labeller's frames_clear.js."""
    if frames_js is None:
        return set()
    m = re.search(r"window\.SKIP\s*=\s*\[(.*?)\]", frames_js.read_text(encoding="utf-8"), re.S)
    return set(re.findall(r"tj_\d+_\d+\.jpg", m.group(1))) if m else set()


def tidy(note: str | None) -> str:
    return re.sub(r"\b([a-z-]+)\s*=\s*(\d+)", r"\1=\2", (note or "").strip())


def read(path: Path) -> dict[str, dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return {r["file"]: r for r in csv.DictReader(fh)}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("a", type=Path, help="labeller A export (labels_clear_<name>.csv)")
    ap.add_argument("b", type=Path, nargs="?", help="labeller B export (optional)")
    ap.add_argument("--frames", type=Path, required=True, help="folder with the clear frames")
    ap.add_argument("--points", type=Path, help="points_clear_<name>.json of labeller A")
    ap.add_argument("--skip-js", type=Path, help="frames_clear.js with the window.SKIP list")
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "unseen" / "tj_like")
    ap.add_argument("--keep", action="append", default=[], help="skipped frame to include anyway")
    ap.add_argument("--drop", action="append", default=[], help="frame to leave out as well")
    args = ap.parse_args(argv)

    a, b = read(args.a), (read(args.b) if args.b else {})
    unknown = (set(args.keep) | set(args.drop)) - set(a) - set(b)
    if unknown:
        ap.error(f"not in the exports: {', '.join(sorted(unknown))}")
    if args.skip_js is None:
        print("no --skip-js, so no frame is skipped", file=sys.stderr)
    urls = clip_urls()
    leave = (skipped(args.skip_js) - set(args.keep)) | set(args.drop)
    points_in = json.loads(args.points.read_text("utf-8")) if args.points else {}
    (args.out / "images").mkdir(parents=True, exist_ok=True)
    rows, differ, points = [], [], {}
    for f in sorted(set(a) | set(b)):
        if f in leave:
            continue
        ra, rb = a.get(f, {}), b.get(f, {})
        la, lb = ra.get("level", ""), rb.get("level", "")
        clip = re.match(r"tj_(\d+)_", f)
        rows.append(
            {
                "file": f,
                "source": urls.get(int(clip.group(1)), "") if clip else "",
                "bus_type": ra.get("bus_type") or rb.get("bus_type", "other"),
                "view": ra.get("view") or rb.get("view", "phone"),
                "level_a": la,
                "level_b": lb,
                "level_final": "",
                "heads_hand": ra.get("heads_hand") or rb.get("heads_hand", ""),
                "note": " / ".join(n for n in (tidy(ra.get("note")), tidy(rb.get("note"))) if n),
            }
        )
        if la and lb and la != lb:
            differ.append(f"{f}: {la} vs {lb}")
        if f in points_in:
            points[f] = points_in[f]
        shutil.copy2(args.frames / f, args.out / "images" / f)
    with open(args.out / "labels.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    points_file = args.out / "points.json"
    if points:
        points_file.write_text(json.dumps(points), encoding="utf-8")
    else:
        points_file.unlink(missing_ok=True)
    print(f"{len(rows)} frames to {args.out} ({len(leave)} left out)")
    if args.b:
        print(f"{len(rows) - len(differ)} agree, {len(differ)} differ. Fill level_final for:")
        for d in differ:
            print("  " + d)
    else:
        print("one labeller, no kappa yet. level_final is level_a.")


if __name__ == "__main__":
    main()
