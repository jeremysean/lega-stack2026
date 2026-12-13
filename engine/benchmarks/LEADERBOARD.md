# Leaderboard

**Frozen benchmark:** the XiamenBus **test** split (222 bus-cabin CCTV frames, 3,074 head points), scored by `benchmarks/eval_points.py`. Lower count MAE wins; recall and precision break ties. Pick thresholds on a validation split. XiamenBus test shares cameras with XiamenBus train (the dataset's own split, one test frame is a near-copy of a train frame), so it measures seen cameras. The unseen slices under Other test sets measure new ones.

Each new row needs the date, the weights (add the SHA-256 to `src/lega_engine/weights.py` if the model may become champion), the training recipe, the conf you would ship, and its result file in `benchmarks/results/`.

| Date | Weights | Trained on | Conf | Count MAE | Precision | Recall | Result file | Status |
|---|---|---|---|---|---|---|---|---|
| 2026-12-13 | `lega_bus_v3.pt` (`bus`) | `bus_v1` → leak-free public bus mix + 1,000 TJ bus stop CCTV frames + TJ-style copies, 80 epochs at 640 | 0.3 (val) | **1.18** | 0.92 | 0.89 | `results/2026-12-13_bus_v3_publicmix/metrics.json`, `results/2026-12-13_xiamenbus_test_bus_v3_cpu.json` | **champion** (13 Dec) |
| 2026-12-12 | `lega_bus_v2.pt` | `bus` → public bus mix (XiamenBus, Mono, PassengerHead, bus-counter, synthetic) + TJ-style copies, 80 epochs | 0.3 (val) | **1.32** | 0.90 | 0.89 | `results/2026-12-12_bus_v2_publicmix/metrics.json`, `results/2026-12-12_xiamenbus_test_bus_v2_cpu.json` | not used (val leak) |
| 2026-11-24 | `lega_bus_best.pt` (`bus_v1`) | base → SCUT → XiamenBus pseudo-boxes | 0.25 | 1.32 | 0.89 | 0.90 | `results/2026-11-24_bus_v1/metrics.json`, `results/2026-11-24_xiamenbus_test_bus_cpu.json` | superseded (champion until 13 Dec) |
| 2026-11-24 | `lega_head_best.pt` (`scut`) | base → SCUT-HEAD A+B | 0.05 (val) | 5.58 (calibrated 3.07) | 0.86 | 0.51 | `results/2026-11-24_bus_v1/metrics.json` ("before") | superseded |
| 2026-11-24 | `yolo26n_crowdhuman_head.pt` (`base`) | CrowdHuman | 0.05 (val) | 4.48 (calibrated 2.76) | 0.76 | 0.54 | same | fallback |

`lega_bus_v2.pt` val numbers in its `metrics.json` (recall 0.935) are too good: that val held copies of training frames (13 Dec audit, fixed in `make_publicmix_yolo.py`). Its test numbers are unaffected.

CPU sweep of base/scut at conf 0.1–0.4 and imgsz 640/960: `results/2026-11-24_xiamenbus_test_base_vs_scut_cpu.json` (best: base 6.23, scut 6.48 at conf 0.1; imgsz 960 is worse).

## Other test sets

| Date | Weights | Test set | Result |
|---|---|---|---|
| 2026-11-23 | `scut` | SCUT-HEAD Part A test (500) | mAP50 0.949, count MAE 1.67 (base: 0.757, 15.04). `results/2026-11-23_scut_v1/` |
| 2026-11-24 | `bus` | 2 empty Transjakarta photos (press collage, TikTok clip) | 3 and 1 false heads (`scut`: 1 and 0) |
| 2026-12-12 | `bus` | Unseen cameras from public Roboflow sets (#6): aisle_fisheye 21, standing_area 36, door_view 82 | Recall 0.15, 0.38 and 0.29 (0.90 on XiamenBus). Count MAE 6.76, 3.06 and 1.49, all undercounts. `scut` and `base` at conf 0.25 do worse. `results/2026-12-12_unseen_roboflow*.json` |
| 2026-12-12 | `lega_bus_v2.pt` | Same unseen cameras (#6) | Recall 0.60, 0.49 and 0.31 at conf 0.25 (was 0.15, 0.38, 0.29). Count MAE 2.52, 2.72 and 1.57. Heads in the top quarter of the frame are still missed on door_view and standing_area (recall 0.0). `results/2026-12-12_unseen_bus_v2.json` |
| 2026-12-13 | `lega_bus_v3.pt` | Same unseen cameras (#6) | Recall 0.71, 0.52 and 0.46 at conf 0.25 (aisle_fisheye, standing_area, door_view). Count MAE 2.67, 2.56 and 1.28. Top-quarter recall 0.58, 0.08 and 0.0. 0.11 false heads per empty door frame (v2: 0.0). `results/2026-12-13_unseen_bus_v3.json` |
