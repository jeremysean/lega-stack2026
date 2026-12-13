"""Head detector wrapper. Runs on CPU; weights are small (~5 MB).

Default weights = the champion in weights.py (currently 'bus': fine-tuned on public bus CCTV,
XiamenBus test count MAE 1.18, precision 0.92, recall 0.89 at conf 0.3). See docs/model_card.md.
Licences: base model AGPL-3.0 + CC-BY-NC-4.0; XiamenBus imagery has no stated licence
-> research/competition use only.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .weights import REPO_ROOT, resolve

DEFAULT_CONF = 0.3  # chosen on the public-mix val for the 'bus' model
DEFAULT_IMGSZ = 640


@dataclass(frozen=True)
class Head:
    x1: float
    y1: float
    x2: float
    y2: float
    conf: float

    @property
    def center(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2)


class HeadDetector:
    def __init__(
        self,
        weights: str | Path | None = None,
        conf: float = DEFAULT_CONF,
        imgsz: int = DEFAULT_IMGSZ,
        device: str | None = None,
    ):
        """weights: None (champion), a registry name ('bus', 'scut', 'base') or a file path."""
        if (REPO_ROOT / "pyproject.toml").exists():
            # source checkout: keep Ultralytics settings inside the repo (and off a nearly full C: drive)
            os.environ.setdefault("YOLO_CONFIG_DIR", str(REPO_ROOT / ".cache" / "yolo"))
        from ultralytics import YOLO  # lazy: importing the package must not require ultralytics

        self.weights = resolve(weights)
        self.model = YOLO(str(self.weights))
        self.conf = conf
        self.imgsz = imgsz
        self.device = device or os.environ.get("LEGA_DEVICE", "cpu")

    def detect(self, image: np.ndarray) -> list[Head]:
        """image: BGR array (as from cv2.imread). Returns head boxes in pixel coordinates."""
        result = self.model.predict(
            image, conf=self.conf, imgsz=self.imgsz, device=self.device, verbose=False
        )[0]
        boxes = result.boxes
        return [
            Head(x1, y1, x2, y2, float(c))
            for (x1, y1, x2, y2), c in zip(boxes.xyxy.tolist(), boxes.conf.tolist(), strict=True)
        ]
