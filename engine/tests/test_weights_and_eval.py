import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from lega_engine import weights as W
from lega_engine.evaluation import match, recall_above, score

ROOT = Path(__file__).resolve().parents[1]


def test_models_dir_env_override(monkeypatch, tmp_path):
    monkeypatch.setenv("LEGA_MODELS_DIR", str(tmp_path))
    assert W.models_dir() == tmp_path
    assert W.path_of("bus") == tmp_path / "lega_bus_best.pt"


def test_resolve_falls_back_to_base_with_warning(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("LEGA_MODELS_DIR", str(tmp_path))
    (tmp_path / "yolo26n_crowdhuman_head.pt").write_bytes(b"x")
    assert W.resolve(None).name == "yolo26n_crowdhuman_head.pt"
    assert "champion" in capsys.readouterr().err


def test_resolve_missing_gives_hint(monkeypatch, tmp_path):
    monkeypatch.setenv("LEGA_MODELS_DIR", str(tmp_path))
    with pytest.raises(FileNotFoundError, match="Get it"):
        W.resolve("bus")


def test_champion_is_registered():
    assert W.CHAMPION in W.MODELS and W.FALLBACK in W.MODELS


def test_match_counts_each_point_once():
    pts = np.array([[10.0, 10.0], [50.0, 50.0]])
    boxes = np.array([[0, 0, 20, 20], [5, 5, 25, 25], [100, 100, 110, 110]], float)
    confs = np.array([0.9, 0.8, 0.7])
    assert match(boxes, confs, pts) == (1, 2, 1)  # duplicate box and the far box are FPs


def test_score_perfect_and_threshold():
    pts = {"a": np.array([[10.0, 10.0]])}
    preds = {"a": (np.array([[0, 0, 20, 20]], float), np.array([0.5]))}
    assert score(preds, pts, 0.25)["count_MAE"] == 0 and score(preds, pts, 0.25)["F1"] == 1
    assert score(preds, pts, 0.6)["recall"] == 0


@pytest.mark.parametrize(
    "gen, nb",
    [
        ("make_scut_notebook.py", "scut_head_finetune.ipynb"),
        ("make_bus_notebook.py", "bus_finetune.ipynb"),
        ("make_bus_v2_notebook.py", "bus_v2_publicmix.ipynb"),
    ],
)
def test_committed_notebooks_match_their_generators(gen, nb, tmp_path):
    """Edit the make_*.py generator, never the .ipynb; this fails if they drift apart."""
    before = (ROOT / "training" / nb).read_text(encoding="utf-8")
    subprocess.run(
        [sys.executable, str(ROOT / "training" / gen), "--out", str(tmp_path / nb)], check=True
    )
    assert (tmp_path / nb).read_text(encoding="utf-8") == before, f"run: python training/{gen}"


def test_recall_above_counts_only_far_points():
    boxes = np.array([[0, 0, 10, 10], [0, 50, 10, 60]], dtype=float)
    confs = np.array([0.9, 0.8])
    pts = np.array([[5, 5], [5, 20], [5, 55]], dtype=float)
    assert recall_above(boxes, confs, pts, 25) == (1, 2)
    assert recall_above(boxes, confs, pts, 1) == (0, 0)
