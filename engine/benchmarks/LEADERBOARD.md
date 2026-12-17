# Leaderboard

**Frozen benchmark:** the XiamenBus **test** split (222 bus-cabin CCTV frames, 3,074 head points), scored by `benchmarks/eval_points.py`. Lower count MAE wins; recall and precision break ties. Pick thresholds on a validation split. XiamenBus test shares cameras with XiamenBus train (the dataset's own split, one test frame is a near-copy of a train frame), so it measures seen cameras. The unseen slices under Other test sets measure new ones.

Each new row needs the date, the weights (add the SHA-256 to `src/lega_engine/weights.py` if the model may become champion), the training recipe, the conf you would ship, and its result file in `benchmarks/results/`.

| Date | Weights | Trained on | Conf | Count MAE | Precision | Recall | Result file | Status |
|---|---|---|---|---|---|---|---|---|
| 2026-12-15 | `lega_bus_v5.pt` | `bus_v1` → public mix at 640 px, 80 epochs, val from held-out cameras (two Mono buses, bus-counter rear) | 0.15 (val) | 2.30 (1.40 at 0.25) | 0.81 | 0.92 | `results/2026-12-15_bus_v5_camval/metrics.json`, `results/2026-12-15_xiamenbus_test_bus_v5_cpu.json` | not promoted (worse on aisle and standing) |
| 2026-12-14 | `lega_bus_v4.pt` | `bus` → same public mix at 960 px, 6 h (51 epochs) | 0.25 (val) | 1.24 at 640, 1.36 at 960 | 0.89 | 0.91 | `results/2026-12-14_bus_v4_960/metrics.json`, `results/2026-12-14_xiamenbus_test_bus_v4_cpu.json` | not promoted (worse on unseen cameras) |
| 2026-12-13 | `lega_bus_v3.pt` (`bus_v3`, candidate) | `bus_v1` → leak-free public bus mix + 1,000 TJ bus stop CCTV frames + TJ-style copies, 80 epochs at 640 | 0.3 (val) | **1.18** | 0.92 | 0.89 | `results/2026-12-13_bus_v3_publicmix/metrics.json`, `results/2026-12-13_xiamenbus_test_bus_v3_cpu.json` | **champion** (13 Dec) |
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
| 2026-12-12 | `bus` | Unseen cameras from public Roboflow sets (#6): aisle_fisheye 21, standing_area 36, door_view 82 | Recall 0.15, 0.39 and 0.30 (0.90 on XiamenBus). Count MAE 6.76, 3.00 and 1.40, all undercounts. Rerun 14 Dec after removing 8 heads labelled twice as polygons. `scut` and `base` at conf 0.25 do worse. `results/2026-12-12_unseen_roboflow*.json` |
| 2026-12-12 | `lega_bus_v2.pt` | Same unseen cameras (#6) | Recall 0.59, 0.48 and 0.30 at conf 0.25 (aisle_fisheye, standing_area, door_view). Count MAE 2.57, 2.81 and 1.55. Top-quarter recall 0.41, 0.0 and 0.0. Rerun 14 Dec on the fixed points. `results/2026-12-14_unseen_bus_v2.json` |
| 2026-12-13 | `lega_bus_v3.pt` | Same unseen cameras (#6) | Recall 0.68, 0.49 and 0.46 at conf 0.3, the shipped conf (aisle_fisheye, standing_area, door_view). Count MAE 2.52, 2.67 and 1.22. Top-quarter recall 0.53, 0.0 and 0.0. 0.11 false heads per empty door frame (v2: 0.0). Rerun 14 Dec on the fixed points. `results/2026-12-14_unseen_bus_v3.json` |
| 2026-12-14 | `lega_bus_v4.pt` | Same unseen cameras (#6), fixed points | Recall 0.56, 0.42 and 0.36 at conf 0.25 and 640 px (v3: 0.68, 0.49, 0.46). Kaggle scoring at 960 px was no better. Val improved slightly (count MAE 0.56 → 0.53): val shares cameras with train, so it rewards learning those cameras, which does not carry over to new ones. `results/2026-12-14_unseen_bus_v4.json` |
| 2026-12-15 | `lega_bus_v5.pt` | Same unseen cameras (#6) | At conf 0.3: recall 0.41, 0.45 and 0.52 (v3: 0.68, 0.49, 0.46). At conf 0.15: 0.51, 0.50 and 0.59 (v3: 0.72, 0.56, 0.52). Better on door views only. Holding two Mono buses out of training for val left one fisheye bus in training, and aisle_fisheye fell. `results/2026-12-15_unseen_bus_v5.json` |
| 2026-12-15 | `lega_bus_v3.pt` at conf 0.15 | Same unseen cameras | Recall 0.72, 0.56 and 0.52, count MAE 2.48, 2.11 and 1.05, false heads per empty door frame 0.11 (same as 0.3). XiamenBus test MAE rises to 1.95 (bias +1.63). A lower conf helps new cameras and overcounts seen ones; the TJ test should decide. |
| 2026-12-17 | `base`, `bus_v1`, v5, v4, v3 | TJ eye level, clear frames, one labeller (#6): tj_like 72 (87 minus 15 skipped), 438 head points, phone footage at eye level | Recall 0.63, 0.48, 0.34, 0.19 and 0.18. Count MAE 1.92, 2.40, 3.74, 4.76 and 4.75, all undercounts. Level accuracy 0.56 to 0.65, against 0.583 for always guessing L1. No kappa yet. Not the deployed ceiling camera view, and `base` is untuned, so it suits this view. `results/2026-12-17_clear_tj72_*.json` |
