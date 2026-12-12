"""ONNX vs PyTorch latency, then a load test of the capture path at fleet rate (plan item 24, #7).

1. Latency: the same test frames through HeadDetector (PyTorch) and OnnxHeadDetector, one process,
   with the head count compared frame by frame.
2. Load test: departures arrive on a fixed schedule (default 25 a second x 4 cameras = 100 frames a
   second) and go to 1, 2 and 4 worker processes running the ONNX detector. A reading is ready when
   its last frame is counted. Latency = JPEG decode + queue wait + inference, from the moment the
   frames were grabbed. Door close to screen adds the 8 s settle before the grab.

Usage (engine/, after `python -m lega_engine.onnx_detect --export`):
  python benchmarks/load_test.py --name 2026-12-11_load_test
Writes benchmarks/results/<name>.json. Frames stay in memory.
"""

from __future__ import annotations

import argparse
import glob
import json
import multiprocessing as mp
import os
import platform
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".cache" / "yolo"))
sys.path.insert(0, str(ROOT / "src"))

SETTLE_S = 8.0  # plan item 3: doors close, wait 8 s, then grab
ROUTES = ROOT.parent / "data" / "routes"


def pct(values: list[float], q: float) -> float:
    return float(np.percentile(values, q))


def latency(frames: list[bytes], warmup: int) -> dict:
    import cv2
    from lega_engine.detect import HeadDetector
    from lega_engine.onnx_detect import OnnxHeadDetector

    images = [cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR) for b in frames]
    out, counts = {}, {}
    for name, det in (("pytorch", HeadDetector()), ("onnx", OnnxHeadDetector())):
        for image in images[:warmup]:
            det.detect(image)
        ms, n = [], []
        for image in images:
            t = time.perf_counter()
            n.append(len(det.detect(image)))
            ms.append((time.perf_counter() - t) * 1000)
        counts[name] = n
        out[name] = {
            "mean_ms": round(float(np.mean(ms)), 1),
            "p50_ms": round(pct(ms, 50), 1),
            "p95_ms": round(pct(ms, 95), 1),
        }
    same = sum(a == b for a, b in zip(counts["pytorch"], counts["onnx"], strict=True))
    out["frames"] = len(images)
    out["same_count"] = same
    return out


def worker(frames: list[bytes], threads: int, jobs: mp.Queue, done: mp.Queue) -> None:
    import cv2
    from lega_engine.onnx_detect import OnnxHeadDetector

    det = OnnxHeadDetector(threads=threads)
    det.detect(cv2.imdecode(np.frombuffer(frames[0], np.uint8), cv2.IMREAD_COLOR))
    done.put(None)
    while (job := jobs.get()) is not None:
        reading, frame, grabbed = job
        image = cv2.imdecode(np.frombuffer(frames[frame], np.uint8), cv2.IMREAD_COLOR)
        det.detect(image)
        done.put((reading, grabbed, time.perf_counter()))


def load(
    frames: list[bytes], workers: int, threads: int, rate: float, cameras: int, seconds: float
) -> dict:
    ctx = mp.get_context("spawn")
    jobs, done = ctx.Queue(), ctx.Queue()
    procs = [
        ctx.Process(target=worker, args=(frames, threads, jobs, done), daemon=True)
        for _ in range(workers)
    ]
    for p in procs:
        p.start()
    for _ in procs:
        done.get()
    readings = int(rate * seconds)
    start = time.perf_counter()
    for r in range(readings):
        due = start + r / rate
        while (now := time.perf_counter()) < due:
            time.sleep(min(0.002, due - now))
        for c in range(cameras):
            jobs.put((r, (r * cameras + c) % len(frames), now))
    finished: dict[int, list[float]] = {}
    for _ in range(readings * cameras):
        r, grabbed, t = done.get()
        entry = finished.setdefault(r, [grabbed, t])
        entry[1] = max(entry[1], t)
    end = time.perf_counter()
    for _ in procs:
        jobs.put(None)
    for p in procs:
        p.join()
    lat = [t - g for g, t in finished.values()]
    return {
        "workers": workers,
        "threads_per_worker": threads,
        "offered_fps": rate * cameras,
        "throughput_fps": round(readings * cameras / (end - start), 1),
        "p50_s": round(pct(lat, 50), 2),
        "p95_s": round(pct(lat, 95), 2),
        "max_s": round(max(lat), 2),
        "p95_door_close_to_screen_s": round(SETTLE_S + pct(lat, 95), 2),
    }


def shortest_runs() -> dict:
    segs = [
        s
        for f in ROUTES.glob("*.json")
        for s in json.loads(f.read_text("utf-8"))["segment_travel_s"]
    ]
    return {
        "segments": len(segs),
        "min_s": min(segs),
        "p5_s": round(pct(segs, 5), 1),
        "median_s": round(pct(segs, 50), 1),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="data/xiamenbus_yolo/images/test")
    ap.add_argument("--rate", type=float, default=25, help="departures per second")
    ap.add_argument("--cameras", type=int, default=4, help="frames per departure")
    ap.add_argument("--seconds", type=float, default=20)
    ap.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4])
    ap.add_argument("--warmup", type=int, default=10)
    ap.add_argument("--name", required=True)
    args = ap.parse_args()

    os.chdir(ROOT)
    frames = [Path(f).read_bytes() for f in sorted(glob.glob(f"{args.frames}/*.jpg"))]
    cpus = os.cpu_count() or 1
    result = {
        "date": str(date.today()),
        "machine": f"{platform.processor()}, {cpus} logical CPUs, {platform.system()}",
        "frames": args.frames,
        "latency": latency(frames, args.warmup),
        "load": [
            load(frames, w, max(1, cpus // w), args.rate, args.cameras, args.seconds)
            for w in args.workers
        ],
        "settle_s": SETTLE_S,
        "stop_to_stop_gtfs": shortest_runs(),
    }
    out = ROOT / "benchmarks" / "results" / f"{args.name}.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
