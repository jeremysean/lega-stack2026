"""Head detector on ONNX Runtime (CPU), without PyTorch or Ultralytics at run time.

Same interface as HeadDetector: detect(BGR image) -> list[Head]. The pre- and post-processing
copy what Ultralytics does for the .pt model: scale the long side to 640, pad with grey to a
multiple of 32 (so a dynamic-shape export), confidence filter, then NMS at IoU 0.5.
benchmarks/load_test.py checks that the counts match PyTorch frame by frame.

Export the champion once (the .onnx is git-ignored, like the .pt):
  python -m lega_engine.onnx_detect --export            -> runs/onnx/lega_bus_best.onnx
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import cv2
import numpy as np

from .detect import DEFAULT_CONF, DEFAULT_IMGSZ, Head
from .weights import REPO_ROOT, resolve

IOU = 0.5  # the iou saved in the champion's training args, which HeadDetector inherits
MAX_DET = 300
PAD = 114
STRIDE = 32
ONNX_DIR = REPO_ROOT / "runs" / "onnx"


def export(weights: str | Path | None = None, imgsz: int = DEFAULT_IMGSZ) -> Path:
    """Export .pt weights to a dynamic-shape ONNX file in runs/onnx/. Needs Ultralytics."""
    os.environ.setdefault("YOLO_CONFIG_DIR", str(REPO_ROOT / ".cache" / "yolo"))
    from ultralytics import YOLO

    src = resolve(weights)
    ONNX_DIR.mkdir(parents=True, exist_ok=True)
    local = ONNX_DIR / src.name
    if local.resolve() != src.resolve():
        local.write_bytes(src.read_bytes())
    return Path(YOLO(str(local)).export(format="onnx", imgsz=imgsz, dynamic=True, simplify=True))


class OnnxHeadDetector:
    def __init__(
        self,
        model: str | Path | None = None,
        conf: float = DEFAULT_CONF,
        imgsz: int = DEFAULT_IMGSZ,
        threads: int | None = None,
    ):
        """model: an .onnx path, default runs/onnx/<champion>.onnx. threads: intra-op threads, None = ORT default."""
        import onnxruntime as ort

        self.path = Path(model) if model else ONNX_DIR / resolve(None).with_suffix(".onnx").name
        if not self.path.exists():
            raise FileNotFoundError(
                f"{self.path} not found. Run: python -m lega_engine.onnx_detect --export"
            )
        options = ort.SessionOptions()
        if threads:
            options.intra_op_num_threads = threads
            options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(self.path), options, providers=["CPUExecutionProvider"]
        )
        self.input_name = self.session.get_inputs()[0].name
        self.imgsz = imgsz
        self.conf = conf

    def _letterbox(self, image: np.ndarray) -> tuple[np.ndarray, float, float, float]:
        h, w = image.shape[:2]
        r = min(self.imgsz / h, self.imgsz / w)
        nw, nh = round(w * r), round(h * r)
        resized = cv2.resize(image, (nw, nh), interpolation=cv2.INTER_LINEAR)
        dw, dh = ((self.imgsz - nw) % STRIDE) / 2, ((self.imgsz - nh) % STRIDE) / 2
        top, bottom = round(dh - 0.1), round(dh + 0.1)
        left, right = round(dw - 0.1), round(dw + 0.1)
        padded = cv2.copyMakeBorder(
            resized, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(PAD, PAD, PAD)
        )
        blob = padded[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        return np.ascontiguousarray(blob), r, left, top

    def detect(self, image: np.ndarray) -> list[Head]:
        """image: BGR array (as from cv2.imread). Returns head boxes in pixel coordinates."""
        blob, r, left, top = self._letterbox(image)
        out = self.session.run(None, {self.input_name: blob})[0][0]  # (5, anchors): cx cy w h conf
        keep = out[4] >= self.conf
        if not keep.any():
            return []
        cx, cy, bw, bh, scores = out[:, keep]
        boxes = np.stack([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2], axis=1)
        idx = _nms(boxes, scores, IOU)[:MAX_DET]
        h, w = image.shape[:2]
        boxes = (boxes[idx] - [left, top, left, top]) / r
        boxes = boxes.clip(0, [w, h, w, h])
        return [
            Head(float(x1), float(y1), float(x2), float(y2), float(s))
            for (x1, y1, x2, y2), s in zip(boxes, scores[idx], strict=True)
        ]


def _nms(boxes: np.ndarray, scores: np.ndarray, iou: float) -> np.ndarray:
    """Greedy NMS like torchvision.ops.nms: indices kept, highest score first."""
    order = scores.argsort()[::-1]
    area = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
    keep = []
    while order.size:
        i = order[0]
        keep.append(i)
        rest = order[1:]
        xx1 = np.maximum(boxes[i, 0], boxes[rest, 0])
        yy1 = np.maximum(boxes[i, 1], boxes[rest, 1])
        xx2 = np.minimum(boxes[i, 2], boxes[rest, 2])
        yy2 = np.minimum(boxes[i, 3], boxes[rest, 3])
        inter = (xx2 - xx1).clip(0) * (yy2 - yy1).clip(0)
        order = rest[inter / (area[i] + area[rest] - inter) <= iou]
    return np.asarray(keep, dtype=int)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--export", action="store_true", help="export the champion .pt to ONNX")
    ap.add_argument("--weights", default=None, help="registry name or .pt path (default champion)")
    args = ap.parse_args()
    if args.export:
        print(export(args.weights))


if __name__ == "__main__":
    main()
