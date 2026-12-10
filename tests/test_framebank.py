import json
import random

import pytest

from lega.framebank import BANK, FrameBank, build


def _dataset(tmp_path, counts: dict[str, int], skip: str | None = None):
    dataset = tmp_path / "xiamenbus_yolo"
    images = dataset / "images" / "test"
    images.mkdir(parents=True)
    points = {name: [[1.0, 1.0]] * n for name, n in counts.items()}
    (dataset / "points_test.json").write_text(json.dumps(points), encoding="utf-8")
    for name in counts:
        if name != skip:
            (images / name).write_bytes(name.encode())
    return dataset


def test_build_sorts_by_heads_and_keeps_paths_relative(tmp_path):
    dataset = _dataset(tmp_path, {"b.jpg": 9, "a.jpg": 2, "c.jpg": 2})
    manifest = build(dataset, root=tmp_path)
    assert [(f["file"], f["heads"]) for f in manifest["frames"]] == [
        ("a.jpg", 2),
        ("c.jpg", 2),
        ("b.jpg", 9),
    ]
    assert manifest["image_dir"] == "xiamenbus_yolo/images/test"


def test_build_adds_engine_counts(tmp_path):
    dataset = _dataset(tmp_path, {"a.jpg": 4})
    manifest = build(dataset, root=tmp_path, detector=lambda path: 3)
    assert manifest["frames"][0]["engine_heads"] == 3


def test_build_fails_on_missing_image(tmp_path):
    dataset = _dataset(tmp_path, {"a.jpg": 4, "b.jpg": 5}, skip="b.jpg")
    with pytest.raises(FileNotFoundError, match="b.jpg"):
        build(dataset, root=tmp_path)


def test_pick_takes_the_closest_count_and_reads_the_image(tmp_path):
    bank = FrameBank(
        build(_dataset(tmp_path, {"a.jpg": 2, "b.jpg": 9, "c.jpg": 20}), tmp_path), tmp_path
    )
    rng = random.Random(0)
    assert bank.pick(8, rng).file == "b.jpg"
    assert bank.pick(0, rng).file == "a.jpg"
    assert bank.pick(99, rng).file == "c.jpg"
    assert bank.read(bank.pick(9, rng)) == b"b.jpg"


def test_pick_varies_among_equal_counts(tmp_path):
    bank = FrameBank(build(_dataset(tmp_path, {"a.jpg": 5, "b.jpg": 5}), tmp_path), tmp_path)
    rng = random.Random(1)
    assert {bank.pick(5, rng).file for _ in range(30)} == {"a.jpg", "b.jpg"}


def test_committed_bank_is_well_formed():
    bank = FrameBank.load(BANK)
    heads = [f.heads for f in bank.frames]
    assert heads == sorted(heads)
    assert min(heads) >= 1
    assert len({f.file for f in bank.frames}) == len(bank.frames)
    assert all(f.engine_heads is not None for f in bank.frames)
