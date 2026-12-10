"""Stand-in cabin frames for simulated buses, picked by how many heads they show.

Build:  python -m lega.framebank engine/data/xiamenbus_yolo [--engine]

The manifest (data/frame_bank.json) holds file names and head counts only. The images stay in
engine/data, which git ignores, because XiamenBus states no imagery licence. Frames come from the
test split, which the detector never trained on, so engine counts in the demo carry real error.
"""

from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "data" / "frame_bank.json"
SPLIT = "test"


@dataclass(frozen=True)
class Frame:
    file: str
    heads: int
    engine_heads: int | None = None


class FrameBank:
    def __init__(self, manifest: dict, root: Path = ROOT):
        self.manifest = manifest
        self.image_dir = root / manifest["image_dir"]
        self.frames = [Frame(**f) for f in manifest["frames"]]
        if not self.frames:
            raise ValueError("frame bank has no frames")

    @classmethod
    def load(cls, path: Path = BANK, root: Path = ROOT) -> FrameBank:
        return cls(json.loads(path.read_text(encoding="utf-8")), root)

    def pick(self, heads: int, rng: random.Random) -> Frame:
        """A random frame among those whose true head count is closest to `heads`."""
        gap = min(abs(f.heads - heads) for f in self.frames)
        return rng.choice([f for f in self.frames if abs(f.heads - heads) == gap])

    def read(self, frame: Frame) -> bytes:
        return (self.image_dir / frame.file).read_bytes()


def build(dataset: Path, root: Path = ROOT, detector=None) -> dict:
    """Manifest for every test frame in a xiamenbus_yolo folder. `detector` adds engine counts."""
    points = json.loads((dataset / f"points_{SPLIT}.json").read_text(encoding="utf-8"))
    image_dir = dataset / "images" / SPLIT
    missing = [name for name in points if not (image_dir / name).exists()]
    if missing:
        raise FileNotFoundError(
            f"{len(missing)} images missing in {image_dir}, first: {missing[0]}"
        )

    frames = []
    for name in sorted(points, key=lambda n: (len(points[n]), n)):
        frame = {"file": name, "heads": len(points[name])}
        if detector is not None:
            frame["engine_heads"] = detector(image_dir / name)
        frames.append(frame)
    return {
        "_note": "Stand-in frames for the simulated capture worker. Built by python -m lega.framebank. Images are not in git.",
        "source": "XiamenBus test split (github.com/AIOTGzg/PA-CAE v1.0.0), ceiling CCTV, 352x288. No imagery licence stated: research and competition use only.",
        "heads": "true head count from the dataset's head points",
        "image_dir": image_dir.absolute().relative_to(root.absolute()).as_posix(),
        "frames": frames,
    }


def engine_counter():
    import cv2
    from lega_engine.detect import HeadDetector
    from lega_engine.weights import sha256

    detector = HeadDetector()

    def count(path: Path) -> int:
        return len(detector.detect(cv2.imread(str(path))))

    info = {
        "weights": detector.weights.name,
        "sha256": sha256(detector.weights),
        "conf": detector.conf,
    }
    return count, info


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "dataset", type=Path, help="xiamenbus_yolo folder, for example engine/data/xiamenbus_yolo"
    )
    parser.add_argument(
        "--engine",
        action="store_true",
        help="add the detector's count per frame (needs the engine installed)",
    )
    args = parser.parse_args()
    count, info = engine_counter() if args.engine else (None, None)
    manifest = build(args.dataset, detector=count)
    if info:
        manifest["engine"] = info
    BANK.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n")
    heads = [f["heads"] for f in manifest["frames"]]
    print(f"{BANK}: {len(heads)} frames, {min(heads)} to {max(heads)} heads")


if __name__ == "__main__":
    main()
