import csv
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "merge_tj_labels", ROOT / "benchmarks" / "merge_tj_labels.py"
)
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)

HEADER = "file,bus_type,view,level,heads_hand,note\n"


@pytest.fixture
def setup(tmp_path):
    frames = tmp_path / "frames"
    frames.mkdir()
    for name in ("tj_13_0445.jpg", "tj_13_0515.jpg", "tj_17_0115.jpg"):
        (frames / name).write_bytes(b"x")
    a = tmp_path / "a.csv"
    a.write_text(
        HEADER
        + "tj_13_0445.jpg,articulated,phone,L1,5,far = 1 | women area\n"
        + "tj_13_0515.jpg,articulated,phone,L2,7,\n"
        + "tj_17_0115.jpg,single_old,phone,L4,3,cropped=1\n",
        encoding="utf-8",
    )
    b = tmp_path / "b.csv"
    b.write_text(
        HEADER
        + "tj_13_0445.jpg,articulated,phone,L1,8,angle=2\n"
        + "tj_13_0515.jpg,articulated,phone,L3,9,\n"
        + "tj_17_0115.jpg,single_old,phone,L4,3,\n",
        encoding="utf-8",
    )
    points = tmp_path / "points.json"
    points.write_text(json.dumps({"tj_13_0445.jpg": [[1, 2]], "tj_17_0115.jpg": [[3, 4]]}))
    skip = tmp_path / "frames_clear.js"
    skip.write_text('window.SKIP = ["tj_17_0115.jpg"];')
    return tmp_path, frames, a, b, points, skip


def rows(out):
    with open(out / "labels.csv", newline="", encoding="utf-8") as fh:
        return {r["file"]: r for r in csv.DictReader(fh)}


def test_skipped_reads_the_window_list(setup):
    assert M.skipped(setup[5]) == {"tj_17_0115.jpg"}
    assert M.skipped(None) == set()


def test_tidy_notes_fixes_spacing_around_counters():
    assert M.tidy("far = 1, cropped= 2 | women area") == "far=1, cropped=2 | women area"


def test_one_labeller_leaves_out_skipped_and_filters_points(setup):
    tmp, frames, a, _, points, skip = setup
    out = tmp / "out"
    M.main(
        [
            str(a),
            "--frames",
            str(frames),
            "--points",
            str(points),
            "--skip-js",
            str(skip),
            "--out",
            str(out),
        ]
    )
    got = rows(out)
    assert sorted(got) == ["tj_13_0445.jpg", "tj_13_0515.jpg"]
    assert got["tj_13_0445.jpg"]["level_a"] == "L1"
    assert got["tj_13_0445.jpg"]["level_b"] == ""
    assert got["tj_13_0445.jpg"]["level_final"] == ""
    assert got["tj_13_0445.jpg"]["note"] == "far=1 | women area"
    assert got["tj_13_0445.jpg"]["source"].startswith("https://")
    assert json.loads((out / "points.json").read_text()) == {"tj_13_0445.jpg": [[1, 2]]}
    assert not (out / "images" / "tj_17_0115.jpg").exists()


def test_keep_brings_back_a_skipped_frame(setup):
    tmp, frames, a, _, _, skip = setup
    out = tmp / "out"
    M.main(
        [
            str(a),
            "--frames",
            str(frames),
            "--skip-js",
            str(skip),
            "--keep",
            "tj_17_0115.jpg",
            "--out",
            str(out),
        ]
    )
    assert "tj_17_0115.jpg" in rows(out)


def test_two_labellers_list_differing_levels_and_join_notes(setup, capsys):
    tmp, frames, a, b, _, _ = setup
    out = tmp / "out"
    M.main([str(a), str(b), "--frames", str(frames), "--out", str(out)])
    got = rows(out)
    assert got["tj_13_0445.jpg"]["note"] == "far=1 | women area / angle=2"
    assert got["tj_13_0445.jpg"]["heads_hand"] == "5"
    assert got["tj_13_0515.jpg"]["level_a"] == "L2"
    assert got["tj_13_0515.jpg"]["level_b"] == "L3"
    shown = capsys.readouterr().out
    assert "tj_13_0515.jpg: L2 vs L3" in shown
    assert "tj_13_0445.jpg: L1" not in shown


def test_rerun_without_points_removes_the_old_points_file(setup):
    tmp, frames, a, _, points, skip = setup
    out = tmp / "out"
    M.main(
        [
            str(a),
            "--frames",
            str(frames),
            "--points",
            str(points),
            "--skip-js",
            str(skip),
            "--out",
            str(out),
        ]
    )
    assert (out / "points.json").exists()
    M.main([str(a), "--frames", str(frames), "--skip-js", str(skip), "--out", str(out)])
    assert not (out / "points.json").exists()


def test_missing_skip_js_warns_and_unknown_frame_names_fail(setup, capsys):
    tmp, frames, a, _, _, _ = setup
    out = tmp / "out"
    M.main([str(a), "--frames", str(frames), "--out", str(out)])
    assert "no --skip-js" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        M.main([str(a), "--frames", str(frames), "--drop", "tj_99_0001.jpg", "--out", str(out)])
