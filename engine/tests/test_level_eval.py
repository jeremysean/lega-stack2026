import csv
import importlib.util
from pathlib import Path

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
