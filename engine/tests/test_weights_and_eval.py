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
    assert W.path_of("bus") == tmp_path / "lega_bus_v3.pt"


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


def _fake_download(monkeypatch, tmp_path, data: bytes):
    # A stand-in for huggingface_hub, which CI does not install.
    import types

    src = tmp_path / "hub" / "best.pt"
    src.parent.mkdir()
    src.write_bytes(data)
    hub = types.SimpleNamespace(hf_hub_download=lambda *_: str(src))
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)
    monkeypatch.setenv("LEGA_MODELS_DIR", str(tmp_path / "models"))


def test_fetch_refuses_a_file_whose_hash_differs(monkeypatch, tmp_path):
    _fake_download(monkeypatch, tmp_path, b"changed upstream")
    with pytest.raises(SystemExit, match="sha256"):
        W.fetch("base")
    assert not any((tmp_path / "models").iterdir())


def test_fetch_keeps_a_file_with_the_registry_hash(monkeypatch, tmp_path):
    data = b"weights"
    _fake_download(monkeypatch, tmp_path, data)
    import dataclasses
    import hashlib

    entry = dataclasses.replace(W.MODELS["base"], sha256=hashlib.sha256(data).hexdigest())
    monkeypatch.setitem(W.MODELS, "base", entry)
    assert W.fetch("base").read_bytes() == data


@pytest.mark.parametrize(
    ("frame", "message"),
    [("front.jpg", "camera=path"), ("side=front.jpg", "not in the profile")],
)
def test_estimate_rejects_bad_frame_specs(monkeypatch, frame, message):
    from lega_engine import cli

    monkeypatch.setattr(cli, "HeadDetector", lambda *a, **k: None)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "lega-engine",
            "estimate",
            "--profile",
            str(ROOT / "profiles" / "example_new_single.json"),
            "--frame",
            frame,
        ],
    )
    with pytest.raises(SystemExit, match=message):
        cli.main()
