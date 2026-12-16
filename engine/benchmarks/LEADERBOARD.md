# Leaderboard

**Frozen benchmark:** the XiamenBus **test** split (222 bus-cabin CCTV frames, 3,074 head points), scored by `benchmarks/eval_points.py`. Lower count MAE wins; recall and precision break ties. Pick thresholds on a validation split.

Each new row needs the date, the weights (add the SHA-256 to `src/lega_engine/weights.py` if the model may become champion), the training recipe, the conf you would ship, and its result file in `benchmarks/results/`.

| Date | Weights | Trained on | Conf | Count MAE | Precision | Recall | Result file | Status |
|---|---|---|---|---|---|---|---|---|
| 2026-11-24 | `lega_bus_best.pt` (`bus`) | base → SCUT → XiamenBus pseudo-boxes | 0.25 | **1.32** | 0.89 | 0.90 | `results/2026-11-24_bus_v1/metrics.json`, `results/2026-11-24_xiamenbus_test_bus_cpu.json` | **champion** |
| 2026-11-24 | `lega_head_best.pt` (`scut`) | base → SCUT-HEAD A+B | 0.05 (val) | 5.58 (calibrated 3.07) | 0.86 | 0.51 | `results/2026-11-24_bus_v1/metrics.json` ("before") | superseded |
| 2026-11-24 | `yolo26n_crowdhuman_head.pt` (`base`) | CrowdHuman | 0.05 (val) | 4.48 (calibrated 2.76) | 0.76 | 0.54 | same | fallback |

CPU sweep of base/scut at conf 0.1–0.4 and imgsz 640/960: `results/2026-11-24_xiamenbus_test_base_vs_scut_cpu.json` (best: base 6.23, scut 6.48 at conf 0.1; imgsz 960 is worse).

## Other test sets

| Date | Weights | Test set | Result |
|---|---|---|---|
| 2026-11-23 | `scut` | SCUT-HEAD Part A test (500) | mAP50 0.949, count MAE 1.67 (base: 0.757, 15.04). `results/2026-11-23_scut_v1/` |
| 2026-11-24 | `bus` | 2 empty Transjakarta photos (press collage, TikTok clip) | 3 and 1 false heads (`scut`: 1 and 0) |
| 2026-12-12 | `bus` | Unseen cameras from public Roboflow sets (#6): aisle_fisheye 21, standing_area 36, door_view 82 | Recall 0.15, 0.39 and 0.30 (0.90 on XiamenBus). Count MAE 6.76, 3.00 and 1.40, all undercounts. Rerun 14 Dec after removing 8 heads labelled twice as polygons. `scut` and `base` at conf 0.25 do worse. `results/2026-12-12_unseen_roboflow*.json` |
| 2026-12-17 | `base`, `bus_v1`, v5, v4, v3 | TJ eye level, clear frames, one labeller (#6): tj_like 72 (87 minus 15 skipped), 438 head points, phone footage at eye level | Recall 0.63, 0.48, 0.34, 0.19 and 0.18. Count MAE 1.92, 2.40, 3.74, 4.76 and 4.75, all undercounts. Level accuracy 0.56 to 0.65, against 0.583 for always guessing L1. No kappa yet. Not the deployed ceiling camera view, and `base` is untuned, so it suits this view. `results/2026-12-17_clear_tj72_*.json` |
