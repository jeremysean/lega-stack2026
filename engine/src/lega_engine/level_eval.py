"""Score crowding LEVELS (L1-L4) on hand-labelled frames, e.g. the Transjakarta-like test set.

Used by benchmarks/eval_levels.py. Pure functions, no detector, so they are unit-tested.

Levels follow the team's bus stop load-log scale (same four steps as GTFS-Realtime occupancy status):
  L1 empty seats visible · L2 seats full, aisle passable · L3 aisle full · L4 full / riders left behind
Until a real camera profile is calibrated, a still frame's level is predicted from its head count with
three count cut points. The cut points are fitted with leave-one-out, so no frame is scored by cuts that
saw its own label.
"""

from __future__ import annotations

from itertools import combinations_with_replacement

import numpy as np

LEVELS = (1, 2, 3, 4)


def predict(count: int, cuts: tuple[int, int, int]) -> int:
    """Level = 1 + number of cut points the count exceeds."""
    return 1 + sum(count > c for c in cuts)


def fit_cuts(counts, levels) -> tuple[int, int, int]:
    """Cut points (t1 <= t2 <= t3) that maximise level accuracy; ties go to the smallest cuts."""
    counts, levels = np.asarray(counts), np.asarray(levels)
    cands = sorted({-1, *counts.tolist()})
    best, best_acc = (cands[0],) * 3, -1.0
    for cuts in combinations_with_replacement(cands, 3):
        pred = 1 + (counts[:, None] > np.asarray(cuts)[None, :]).sum(1)
        acc = float((pred == levels).mean())
        if acc > best_acc:
            best, best_acc = cuts, acc
    return int(best[0]), int(best[1]), int(best[2])


def loo_predict(counts, levels) -> list[int]:
    """Leave-one-out predictions: frame i is scored with cuts fitted on all other frames."""
    counts, levels = list(counts), list(levels)
    out = []
    for i in range(len(counts)):
        cuts = fit_cuts(counts[:i] + counts[i + 1 :], levels[:i] + levels[i + 1 :])
        out.append(predict(counts[i], cuts))
    return out


def confusion(true, pred) -> list[list[int]]:
    """4x4 matrix, rows = true level L1..L4, columns = predicted level."""
    m = [[0] * 4 for _ in LEVELS]
    for t, p in zip(true, pred, strict=True):
        m[t - 1][p - 1] += 1
    return m


def cohen_kappa(a, b) -> float:
    """Agreement between two labellers beyond chance (1 = perfect, 0 = chance)."""
    a, b = np.asarray(a), np.asarray(b)
    po = float((a == b).mean())
    pe = sum(float((a == k).mean()) * float((b == k).mean()) for k in LEVELS)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def within_one(true, pred) -> float:
    return float(np.mean(np.abs(np.asarray(true) - np.asarray(pred)) <= 1))


def parse_level(value: str) -> int | None:
    """'L3', 'l3', '3' -> 3; blank -> None."""
    v = (value or "").strip().upper().lstrip("L")
    if not v:
        return None
    if v not in {"1", "2", "3", "4"}:
        raise ValueError(f"level must be L1-L4, got {value!r}")
    return int(v)


__all__ = [
    "LEVELS",
    "predict",
    "fit_cuts",
    "loo_predict",
    "confusion",
    "cohen_kappa",
    "within_one",
    "parse_level",
]
