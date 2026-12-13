from pathlib import Path

import numpy as np
import pytest
from lega_engine.onnx_detect import ONNX_DIR, OnnxHeadDetector, _nms
from lega_engine.weights import CHAMPION, MODELS

ROOT = Path(__file__).resolve().parents[1]
FRAMES = sorted((ROOT / "data" / "xiamenbus_yolo" / "images" / "test").glob("*.jpg"))[:20]
CHAMPION_ONNX = ONNX_DIR / Path(MODELS[CHAMPION].file).with_suffix(".onnx").name


def test_nms_drops_overlaps_and_keeps_order():
    boxes = np.array([[0, 0, 10, 10], [1, 1, 11, 11], [20, 20, 30, 30]], dtype=np.float32)
    scores = np.array([0.6, 0.9, 0.5], dtype=np.float32)
    assert _nms(boxes, scores, 0.5).tolist() == [1, 2]
    assert _nms(boxes, scores, 0.9).tolist() == [1, 0, 2]


def test_letterbox_pads_to_a_multiple_of_32():
    det = OnnxHeadDetector.__new__(OnnxHeadDetector)
    det.imgsz = 640
    blob, r, left, top = det._letterbox(np.zeros((288, 352, 3), np.uint8))
    assert blob.shape == (1, 3, 544, 640)
    assert r == pytest.approx(640 / 352)
    assert (left, top) == (0, 10)


@pytest.mark.skipif(
    not FRAMES or not CHAMPION_ONNX.exists(),
    reason="needs engine/data and an exported model (python -m lega_engine.onnx_detect --export)",
)
def test_onnx_counts_match_pytorch():
    import cv2
    from lega_engine.detect import HeadDetector

    pt, ox = HeadDetector(), OnnxHeadDetector()
    for f in FRAMES:
        image = cv2.imread(str(f))
        assert len(ox.detect(image)) == len(pt.detect(image)), f.name
