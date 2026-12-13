import csv
import importlib.util
from pathlib import Path

import numpy as np
import pytest
from lega_engine.level_eval import (
    cohen_kappa,
    confusion,
    fit_cuts,
    loo_predict,
    parse_level,
    predict,
)

ROOT = Path(__file__).resolve().parents[1]


def test_predict_counts_cuts_exceeded():
    assert [predict(c, (2, 5, 9)) for c in (0, 2, 3, 5, 6, 9, 10)] == [1, 1, 2, 2, 3, 3, 4]


def test_fit_cuts_separates_clean_levels():
    counts = [0, 1, 4, 5, 10, 11, 20, 22]
    levels = [1, 1, 2, 2, 3, 3, 4, 4]
    cuts = fit_cuts(counts, levels)
    assert [predict(c, cuts) for c in counts] == levels


def test_loo_does_not_see_its_own_label():
    # one frame with an outlier label: in-sample cuts can fit it, leave-one-out cannot
    counts = [1, 2, 3, 10, 11, 12, 2]
    levels = [1, 1, 1, 4, 4, 4, 4]
    assert loo_predict(counts, levels)[-1] == 1


def test_confusion_and_kappa():
    assert confusion([1, 2, 2, 4], [1, 2, 3, 4])[1] == [0, 1, 1, 0]
    assert cohen_kappa([1, 2, 3, 4], [1, 2, 3, 4]) == 1.0
    assert abs(cohen_kappa([1, 1, 2, 2], [1, 2, 1, 2])) < 1e-9


def test_parse_level():
    assert parse_level("L3") == 3 and parse_level(" l1 ") == 1 and parse_level("4") == 4
    assert parse_level("") is None
    with pytest.raises(ValueError):
        parse_level("L5")


def _load_script():
    spec = importlib.util.spec_from_file_location(
        "eval_levels", ROOT / "benchmarks" / "eval_levels.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_labels_agreed_level_and_template(tmp_path):
    p = tmp_path / "labels.csv"
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "bus_type", "view", "level_a", "level_b", "level_final", "heads_hand"])
        w.writerow(["a.jpg", "single_new", "cabin_cctv", "L2", "L2", "", "7"])  # agree
        w.writerow(["b.jpg", "single_old", "press", "L2", "L3", "L3", ""])  # adjudicated
        w.writerow(["c.jpg", "single_old", "press", "L1", "L3", "", ""])  # unresolved -> skipped
    rows, skipped = _load_script().load_labels(p)
    assert [(r["file"], r["level"]) for r in rows] == [("a.jpg", 2), ("b.jpg", 3)]
    assert rows[0]["heads_hand"] == 7
    assert skipped == {"no agreed level": ["c.jpg"]}
    # the committed template parses with the same reader
    rows, _ = _load_script().load_labels(ROOT / "benchmarks" / "tj_like_labels_template.csv")
    assert rows[0]["level"] == 3


def _load_slices():
    spec = importlib.util.spec_from_file_location(
        "eval_slices", ROOT / "benchmarks" / "eval_slices.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_unlevelled_frames_kept_for_count_only_slices(tmp_path):
    p = tmp_path / "labels.csv"
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "level_a", "level_b", "level_final", "heads_hand"])
        w.writerow(["a.jpg", "", "", "", "4"])
        w.writerow(["b.jpg", "L1", "L3", "", "9"])  # disagreement: kept for counts, still reported
    rows, skipped = _load_script().load_labels(p, keep_unlevelled=True)
    assert [(r["file"], r["level"], r["heads_hand"]) for r in rows] == [
        ("a.jpg", None, 4),
        ("b.jpg", None, 9),
    ]
    assert skipped == {"no agreed level": ["b.jpg"]}


def test_slice_report_scores_counts_without_levels():
    mod = _load_slices()
    bus = {"seats": 29, "hand_grips": 36, "capacity": 65}
    rows = [
        {"file": "s/a.jpg", "a": None, "b": None, "level": None, "heads_hand": None},
        {"file": "s/b.jpg", "a": None, "b": None, "level": None, "heads_hand": None},
    ]
    box = [0.0, 0.0, 10.0, 10.0]
    dets = {
        "s/a.jpg": (np.array([box] * 5), np.ones(5), 100),
        "s/b.jpg": (np.array([box] * 20), np.ones(20), 100),
    }
    points = {"s/a.jpg": [[5, 5]] * 10, "s/b.jpg": [[5, 5]] * 20}
    out = mod.slice_report(rows, {}, dets, points, bus, 0.5)
    assert (out["n"], out["n_levelled"], out["level_accuracy"]) == (2, 0, None)
    assert out["count"] == {"n": 2, "MAE": 2.5, "bias": -2.5}
    # SB at visibility 0.5: 10 heads -> 20 passengers (seats), 5 -> 10 (seats), 20 -> 40 (standing)
    assert out["level_from_count"] == {
        "agreement": 1.0,
        "within_one": 1.0,
        "true_levels": [1, 1, 0, 0],
    }


def test_count_level_follows_tj_rule():
    mod = _load_slices()
    bus = {"seats": 29, "hand_grips": 36, "capacity": 65}
    assert [mod.count_level(h, bus, 0.5) for h in (14, 15, 24, 33)] == [0, 1, 2, 3]


def test_import_drops_a_head_labelled_twice_as_polygons(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "import_roboflow", ROOT / "benchmarks" / "import_roboflow.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    label = tmp_path / "a.txt"
    label.write_text(
        "0 0.1 0.1 0.3 0.1 0.3 0.3 0.1 0.3\n"  # head 1
        "0 0.11 0.1 0.31 0.1 0.31 0.3 0.11 0.3\n"  # head 1 again
        "0 0.6 0.6 0.8 0.6 0.8 0.8 0.6 0.8\n"  # head 2
        "1 0.0 0.0 1.0 1.0\n",  # not a head class
        "utf-8",
    )
    assert len(mod.heads(label, {"0"})) == 2
