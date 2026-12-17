"""Where model weights live and which one is the default ("champion").

Weights are NOT in git (5 MB each, third-party licences). Resolution order for the folder:
  1. $LEGA_MODELS_DIR, if set
  2. <repo>/models, when running from a source checkout (pip install -e . or PYTHONPATH=src)
  3. ./models in the current working directory

Change CHAMPION only through a PR that adds a better benchmark result (see CONTRIBUTING.md).
"""

from __future__ import annotations

import hashlib
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class ModelInfo:
    file: str
    sha256: str
    what: str
    get: str  # how to obtain it (shown when missing)
    hf: tuple[str, str] | None = None  # (repo_id, filename) if downloadable from Hugging Face


MODELS: dict[str, ModelInfo] = {
    "bus": ModelInfo(
        "lega_bus_best.pt",
        "6c3f4be9e2cd2bc9bea6a3798ac5fa99d66f7eb449262492e88e41dfc7a234b4",
        "base -> SCUT-HEAD A+B -> XiamenBus pseudo-boxes (2026-11-24). See docs/model_card.md",
        "GitHub Release of this repo (asset lega_bus_best.pt), or retrain: training/bus_finetune.ipynb",
    ),
    "bus_v3": ModelInfo(
        "lega_bus_v3.pt",
        "f3e46d36b83814ceea35574474d1c1b045fb397d9d0c3a68300cf8f36de4aa5c",
        "bus_v1 -> public bus CCTV mix + TJ bus stop CCTV + TJ-style copies (2026-12-13). Candidate, not promoted: recall 0.18 against 0.48 for bus_v1 on TJ eye-level frames",
        "GitHub Release engine-v0.2.0 (asset lega_bus_v3.pt), or retrain: training/bus_v2_publicmix.ipynb",
    ),
    "scut": ModelInfo(
        "lega_head_best.pt",
        "c00d34aa618202997549af68905b8b37887e59c0232f43e2e7621b5882d4155b",
        "base -> SCUT-HEAD A+B (2026-11-23). Start weights for 'bus'",
        "GitHub Release of this repo (asset lega_head_best.pt), or retrain: training/scut_head_finetune.ipynb",
    ),
    "base": ModelInfo(
        "yolo26n_crowdhuman_head.pt",
        "207c028da29ce0d13e49c1a771d83e8aa65d693b94a054999b259c18f096daf9",
        "YOLO26n trained on CrowdHuman heads by wesjos (AGPL-3.0 + CC-BY-NC-4.0)",
        "lega-engine weights --fetch base",
        hf=("wesjos/YOLO26n-Crowdhuman-Head-Detection", "best.pt"),
    ),
}
CHAMPION = "bus"
FALLBACK = "base"


def models_dir() -> Path:
    env = os.environ.get("LEGA_MODELS_DIR")
    if env:
        return Path(env)
    if (REPO_ROOT / "pyproject.toml").exists():
        return REPO_ROOT / "models"
    return Path.cwd() / "models"


def path_of(name: str) -> Path:
    return models_dir() / MODELS[name].file


def resolve(weights: str | Path | None = None) -> Path:
    """None -> champion (falls back to base with a warning); a registry name -> its file; else a path."""
    if weights is None:
        p = path_of(CHAMPION)
        if p.exists():
            return p
        fb = path_of(FALLBACK)
        print(
            f"WARNING: champion weights '{CHAMPION}' not found at {p}; using '{FALLBACK}' ({fb}), "
            f"which is much weaker on bus CCTV. Get it: {MODELS[CHAMPION].get}",
            file=sys.stderr,
        )
        weights = fb
    elif str(weights) in MODELS:
        weights = path_of(str(weights))
    p = Path(weights)
    if not p.exists():
        name = next((n for n, m in MODELS.items() if m.file == p.name), None)
        hint = f" Get it: {MODELS[name].get}" if name else ""
        raise FileNotFoundError(f"weights not found: {p}.{hint}")
    return p


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def status() -> list[dict]:
    rows = []
    for name, m in MODELS.items():
        p = path_of(name)
        state = "missing"
        if p.exists():
            state = "ok" if sha256(p) == m.sha256 else "DIFFERENT FILE (hash mismatch)"
        rows.append(
            {
                "name": name + (" (champion)" if name == CHAMPION else ""),
                "file": str(p),
                "state": state,
            }
        )
    return rows


def fetch(name: str) -> Path:
    m = MODELS[name]
    if not m.hf:
        raise SystemExit(f"'{name}' is not on Hugging Face. Get it: {m.get}")
    from huggingface_hub import hf_hub_download

    dst = path_of(name)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    shutil.copy(hf_hub_download(*m.hf), tmp)
    got = sha256(tmp)
    if got != m.sha256:
        # Keep a changed upstream file out of models/, or resolve() would load it as the fallback.
        tmp.unlink()
        raise SystemExit(
            f"'{name}' downloaded but its sha256 is {got}, not {m.sha256} as in the registry. "
            "Upstream changed the file. Check it, then update MODELS through a PR."
        )
    tmp.replace(dst)
    return dst
