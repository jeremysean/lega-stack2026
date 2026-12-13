# Model card: `lega_bus_v3.pt` (champion, registry name `bus`)

**Task:** find heads in bus-cabin CCTV frames. Lega's zone and level estimate uses their count and positions.
**Architecture:** YOLO26n (Ultralytics), 1 class `head`, input 640 px, ~5.6 MB. CPU inference ~60–85 ms/frame.
**SHA-256:** `f3e46d36b83814ceea35574474d1c1b045fb397d9d0c3a68300cf8f36de4aa5c`
**Conf threshold:** 0.3, picked on the public-mix val.

## Lineage

| Stage | Data | Run | Result on its own test set |
|---|---|---|---|
| 0. Base | CrowdHuman heads | [wesjos/YOLO26n-Crowdhuman-Head-Detection](https://huggingface.co/wesjos/YOLO26n-Crowdhuman-Head-Detection) | n/a |
| 1. `scut` (`lega_head_best.pt`) | SCUT-HEAD A+B train (2,543 images) | Kaggle T4, 30 epochs, 23 Nov 2026, `training/scut_head_finetune.ipynb` | SCUT Part A test: mAP50 0.757 → 0.949, count MAE 15.04 → 1.67 |
| 2. `bus_v1` (`lega_bus_best.pt`) | XiamenBus train 786 + val 100, pseudo-boxes from head points (`training/make_xiamenbus_yolo.py`) | Kaggle T4, 60 epochs, imgsz 640, 24 Nov 2026, `training/bus_finetune.ipynb` | below |
| 3. `bus` (`lega_bus_v3.pt`) | Public mix, 6,621 train frames: XiamenBus 769, Mono fisheye aisle 968, PassengerHead door 1,447, bus-counter door 2,124, synthetic renders 313, Transjakarta bus stop CCTV 1,000. One TJ-style degraded copy of each (blurred faces, fisheye, low resolution, JPEG, motion blur, dim light, timestamp). `training/make_publicmix_yolo.py` | Kaggle T4, 80 epochs, imgsz 640, from `bus_v1`, 13 Dec 2026, `training/bus_v2_publicmix.ipynb` | below |

Pseudo-boxes (stage 2): we fitted head size against image position on 8,493 confident detector matches (median width/height error 16%). 43% of train heads take the detector's own box; the rest get a box of predicted size around the annotated point.

Stage 3 split: the uploaders' splits are ignored. Each clip and its near-identical frames go to one split, and the build stops if any val or test frame is a near-duplicate of a training frame (13 Dec 2026 audit). An earlier stage 3 run (`lega_bus_v2.pt`, 12 Dec) had copies of training frames in val and is not used.

## Evaluation

We picked the conf threshold on **val** and report **test**, scored against head points.

**XiamenBus test** (222 frames, 3,074 heads). Its cameras also appear in XiamenBus train, so it measures cameras the model has seen.

| Model | Conf | Count MAE | Bias | Precision | Recall |
|---|---|---|---|---|---|
| base | 0.05 | 4.48 (calibrated 2.76) | −4.10 | 0.76 | 0.54 |
| scut | 0.05 | 5.58 (calibrated 3.07) | −5.56 | 0.86 | 0.51 |
| bus_v1 | 0.25 | 1.32 | +0.24 | 0.89 | 0.90 |
| **bus (v3)** | **0.3** | **1.18** | −0.32 | 0.92 | 0.89 |

**Unseen bus cameras** (public Roboflow sets, no camera in training, conf 0.25; `benchmarks/eval_slices.py`). These picked v3 among the runs, so they are a selection set.

| Slice | Frames | bus_v1 recall | v3 recall | v3 count MAE (bias) | v3 recall, top quarter of frame |
|---|---|---|---|---|---|
| aisle_fisheye | 21 | 0.15 | **0.68** | 2.52 (−0.71) | 0.53 |
| standing_area | 36 | 0.39 | **0.49** | 2.67 (−2.67) | 0.0 |
| door_view | 82 | 0.30 | **0.46** | 1.22 (−1.15) | 0.0 |

Result files: `benchmarks/results/2026-12-13_bus_v3_publicmix/`, `2026-12-13_xiamenbus_test_bus_v3_cpu.json`, `2026-12-14_unseen_bus_v3.json` (rerun after #66 removed 8 heads labelled twice).

## Limits

- **No Transjakarta cabin CCTV in any test yet.** The hand-labelled TJ frames and cabin CCTV stills are the final test, scored once.
- **Far heads:** heads in the top quarter of door and standing-area frames are still mostly missed (recall 0.0 and 0.08), so crowded frames are undercounted.
- **False heads on empty frames:** 0.11 per empty door frame (bus_v1: 0.0). bus_v1 also found 3 and 1 heads on two empty TJ photos, on grab handles, a button and an LED-sign letter. Fixes to try: empty-bus background images, a per-camera ignore mask in the profile, a minimum box size per image row.
- Pseudo-boxes approximate the XiamenBus heads, so treat mAP against them as a rough guide. Count error and point matching measure what Lega uses.

## Licence

The weights inherit AGPL-3.0 + CC-BY-NC-4.0 from the base model and Ultralytics. XiamenBus states no licence for its images, and the Roboflow sets are CC BY 4.0 (credited in `docs/datasets.md`). Use them for research and the competition only.
