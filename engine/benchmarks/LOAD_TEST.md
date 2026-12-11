# Load test: ONNX Runtime and fleet rate

Plan item 24 (#7). Script: `benchmarks/load_test.py`. Results: `results/2026-12-11_load_test.json` (100 frames a second) and `results/2026-12-11_load_test_20fps.json` (20 frames a second).

Machine: one laptop, AMD Ryzen (family 25 model 80), 12 logical CPUs, Windows, CPU only. Frames: the 222 XiamenBus test frames (352 x 288), scaled to 640 on the long side like the champion's own benchmark.

## ONNX and PyTorch, one process

| Backend | Mean | p50 | p95 | Same head count as PyTorch |
|---|---|---|---|---|
| PyTorch (`HeadDetector`) | 70.0 ms | 67.4 ms | 90.4 ms | |
| ONNX Runtime (`OnnxHeadDetector`) | 50.0 ms | 49.3 ms | 56.1 ms | 222 of 222 frames |

ONNX is about 30% faster per frame and gives the same head count on every frame, so the 1.32 count MAE on the leaderboard holds for it. It needs no PyTorch or Ultralytics at run time. Export with `python -m lega_engine.onnx_detect --export`.

## Load test

Departures arrive on a fixed schedule with 4 frames each. Each worker process runs the ONNX detector. A reading is ready when its last frame is counted. Latency runs from the grab to the reading. Door close to screen adds the 8 s settle before the grab. Screen push is not measured (no API yet) and adds milliseconds over Server-Sent Events.

**Fleet rate, 100 frames a second, 20 s:**

| Workers | Threads each | Throughput | p95 latency | p95 door close to screen |
|---|---|---|---|---|
| 1 | 12 | 17.0 fps | 93.6 s | 101.6 s |
| 2 | 6 | 23.1 fps | 63.6 s | 71.6 s |
| 4 | 3 | 24.6 fps | 58.0 s | 66.0 s |

One laptop tops out near 25 frames a second, a quarter of fleet rate. The queue grows for the whole run, so these latencies only show that the machine is overloaded. They grow with the length of the run.

**20 frames a second (5 departures a second), 30 s:**

| Workers | Threads each | Throughput | p95 latency | p95 door close to screen |
|---|---|---|---|---|
| 1 | 12 | 13.1 fps | 15.6 s | 23.6 s |
| 2 | 6 | 20.0 fps | 0.43 s | 8.4 s |
| 4 | 3 | 20.0 fps | 0.54 s | 8.5 s |

Below its limit, the laptop answers in under a second after the grab. Two processes beat one process with all 12 threads, which cannot keep up even at 20 fps.

## Against the time between two bus stops

From the GTFS travel times of all 31 BRT routes (998 stop-to-stop runs): median 219 s, 5th percentile 101 s. The shortest entry is 4 s, from two stops the feed lists almost on top of each other.

At 2 workers and 20 fps, door close to screen (8.4 s p95) is about a twelfth of the 5th percentile run. A passenger at the next bus stop sees the reading long before the bus arrives.

## What this means for sizing

- Fleet rate needs about 100 / 20 = 5 machines like this laptop, each kept near 20 fps with 2 worker processes. That matches the order of servers assumed for TJ's control centre on #20.
- The 8 s settle dominates door close to screen. Inference adds under a second while a machine stays under its limit.
- Not tested: real TJ frames at 1280 x 720 (they scale to 640 x 384, fewer pixels than these 640 x 544 inputs), camera grab time over RTSP, and a server CPU.
