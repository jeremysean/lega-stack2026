import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
import make_publicmix_yolo as mix  # noqa: E402


def _image(path: Path, seed: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    cv2.imwrite(str(path), rng.integers(0, 255, (48, 64, 3), dtype=np.uint8))
    return path


def test_frames_of_one_clip_share_a_split(tmp_path):
    frames = {}
    for clip in range(20):
        for frame in range(3):
            key = f"front_2026-05-22_07-42-53_seg{clip:03d}_{frame}"
            frames[key] = _image(tmp_path / f"{key}.jpg", clip * 10 + frame)
    held = mix.val_keys("buscounter", frames)
    assert held
    for clip in range(20):
        in_val = {f"front_2026-05-22_07-42-53_seg{clip:03d}_{f}" in held for f in range(3)}
        assert len(in_val) == 1


def test_near_identical_frames_in_different_blocks_share_a_split(tmp_path):
    frames = {f"{n:06d}": _image(tmp_path / f"{n:06d}.jpg", n) for n in range(0, 4000, 200)}
    frames["000150"] = _image(tmp_path / "000150.jpg", 3800)  # copy of 003800, another block
    held = mix.val_keys("passengerhead", frames)
    assert ("000150" in held) == ("003800" in held)


def _build(out: Path, val_seed: int) -> None:
    for i in range(3):
        _image(out / "images" / "train" / f"mono__{i}.jpg", i)
    _image(out / "images" / "val" / "mono__v.jpg", val_seed)
    _image(out / "tests" / "door_view" / "images" / "t.jpg", 99)


def test_check_leaks_passes_distinct_frames(tmp_path):
    _build(tmp_path, val_seed=50)
    report = mix.check_leaks(tmp_path)
    assert set(report) == {"val", "test:door_view"}
    assert max(report.values()) < mix.NEAR_DUPLICATE


def test_check_leaks_stops_on_a_val_copy_of_a_training_frame(tmp_path):
    _build(tmp_path, val_seed=1)
    with pytest.raises(SystemExit, match="leak"):
        mix.check_leaks(tmp_path)
