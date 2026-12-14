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


def test_val_holds_only_the_listed_cameras():
    assert mix.split_of("mono", "16-8335BUS_0-251017-230225-231225-20010300_0006") == "val"
    assert mix.split_of("mono", "018270245215_0-251020-101500-102500-20010300_0001") == "val"
    assert mix.split_of("mono", "16-8272_0-251115-063929-064929-20010300_0003") == "train"
    assert mix.split_of("buscounter", "rear_2026-05-22_21-09-04_seg001_3") == "val"
    assert mix.split_of("buscounter", "middle_2026-06-15_09-04-42_seg002_1") == "train"
    assert mix.split_of("passengerhead", "000505") == "train"
    assert mix.split_of("tjhalte", "Transjakarta_day_001") == "train"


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
