# Model card: `lega_bus_best.pt` (champion, registry name `bus`)

**Task:** find heads in bus-cabin CCTV frames. Lega's zone and level estimate uses their count and positions.
**Architecture:** YOLO26n (Ultralytics), 1 class `head`, input 640 px, ~5.6 MB. CPU inference ~60–85 ms/frame.
**SHA-256:** `6c3f4be9e2cd2bc9bea6a3798ac5fa99d66f7eb449262492e88e41dfc7a234b4`

## Lineage

| Stage | Data | Run | Result on its own test set |
|---|---|---|---|
| 0. Base | CrowdHuman heads | [wesjos/YOLO26n-Crowdhuman-Head-Detection](https://huggingface.co/wesjos/YOLO26n-Crowdhuman-Head-Detection) | n/a |
| 1. `scut` (`lega_head_best.pt`) | SCUT-HEAD A+B train (2,543 images) | Kaggle T4, 30 epochs, 23 Nov 2026, `training/scut_head_finetune.ipynb` | SCUT Part A test: mAP50 0.757 → 0.949, count MAE 15.04 → 1.67 |
| 2. `bus` (`lega_bus_best.pt`) | XiamenBus train 786 + val 100, pseudo-boxes from head points (`training/make_xiamenbus_yolo.py`) | Kaggle T4, 60 epochs, imgsz 640, 24 Nov 2026, `training/bus_finetune.ipynb` | below |

Pseudo-boxes: we fitted head size against image position on 8,493 confident detector matches (median width/height error 16%). 43% of train heads take the detector's own box; the rest get a box of predicted size around the annotated point.

## Evaluation (XiamenBus test, 222 frames, 3,074 heads, scored against the original head points)

We picked the conf threshold and count calibration on **val** and report **test**.

| Model | Conf | Count MAE | Bias | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| base | 0.05 | 4.48 (calibrated 2.76) | −4.10 | 0.76 | 0.54 | 0.63 |
| scut | 0.05 | 5.58 (calibrated 3.07) | −5.56 | 0.86 | 0.51 | 0.64 |
| **bus** | **0.25** | **1.32** (calibrated 1.34) | +0.24 | 0.89 | **0.90** | 0.90 |

A CPU rerun with `benchmarks/eval_points.py` (`benchmarks/results/2026-11-24_xiamenbus_test_bus_cpu.json`) gives conf 0.25 → 1.32 and conf 0.3 → 1.31. Training curves: `benchmarks/results/2026-11-24_bus_v1/results.png` (still improving at epoch 60, no overfitting).

## Limits

- **Same-source test:** XiamenBus train and test share buses and cameras, so expect a larger error on Transjakarta cameras. The deciding test is a hand-labelled Transjakarta-like set, which we have not collected yet.
- **False positives on empty scenes:** it reported 3 and 1 heads on two empty TJ photos (a press collage and a TikTok clip), firing on grab-handle parts, a button and an LED-sign letter. Fixes to try: empty-bus background images in training, a per-camera ignore mask in the profile, a minimum box size per image row.
- **Misses:** it loses tiny heads at the far end of the aisle (test 00361: 4 true, 0 found).
- Pseudo-boxes approximate the heads, so treat mAP against them as a rough guide. Count error and point matching measure what Lega uses.

## Licence

The weights inherit AGPL-3.0 + CC-BY-NC-4.0 from the base model and Ultralytics, and XiamenBus states no licence for its images. Use them for research and the competition only.

## Candidate: `bus_v3` (`lega_bus_v3.pt`, not promoted)

Trained from `bus_v1` on a public bus CCTV mix, Transjakarta bus stop CCTV and TJ-style degraded copies (13 Dec 2026, `training/bus_v2_publicmix.ipynb`, `training/make_publicmix_yolo.py`). SHA-256 `f3e46d36b83814ceea35574474d1c1b045fb397d9d0c3a68300cf8f36de4aa5c`, conf 0.3.

| Slice | `bus_v1` | `bus_v3` |
|---|---|---|
| XiamenBus test, count MAE | 1.32 | 1.18 |
| Unseen bus cameras, recall (aisle_fisheye, standing_area, door_view) | 0.15, 0.39, 0.30 | 0.68, 0.49, 0.46 |
| TJ eye-level frames (72), recall | 0.48 | 0.18 |

Better on public bus cameras, worse on Transjakarta eye-level footage, where it finds 18% of the clicked heads. That view is not our ceiling camera, but no slice shows a clear gain on Transjakarta, so `bus_v1` stays the champion. Every run is in [../benchmarks/LEADERBOARD.md](../benchmarks/LEADERBOARD.md). The cabin stills are not labelled yet.
