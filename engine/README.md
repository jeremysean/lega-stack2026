# lega-engine

The occupancy engine behind **Lega** (STACK 2026, Team InfokanPiaoLiang). You give it bus-cabin CCTV frames; it returns a head count and a crowding level for each zone (women's area, mixed area). The engine drops each frame after counting, so only numbers leave it.

The rider-facing app (simulator, API, bus stop screen, dashboard) lives in a separate repo, **lega**, and pins tagged releases of this one.

> This is a research prototype for the competition. We have not tested it on Transjakarta cameras yet; see [Limits](#limits).

## Current champion

| Model | Trained on | XiamenBus test (222 bus-cabin frames, 3,074 heads) |
|---|---|---|
| `lega_bus_best.pt` (`bus`) | CrowdHuman → SCUT-HEAD → XiamenBus pseudo-boxes | **count MAE 1.32 heads/frame** (10.7%), precision 0.89, recall 0.90 at conf 0.25 |
| `lega_bus_v3.pt` (`bus_v3`, candidate) | `bus_v1` → public bus CCTV mix + TJ bus stop CCTV + TJ-style copies | count MAE 1.18, precision 0.92, recall 0.89 at conf 0.3. Recall on 3 unseen bus cameras 0.46 to 0.68, but **0.18 on Transjakarta eye-level frames against 0.48 for `bus_v1`**. Not promoted |
| `yolo26n_crowdhuman_head.pt` (`base`) | CrowdHuman | count MAE 4.48 (6.2 on CPU at conf ≥ 0.1), recall 0.54 |

[benchmarks/LEADERBOARD.md](benchmarks/LEADERBOARD.md) holds every run; [docs/model_card.md](docs/model_card.md) covers training and caveats.

## Install

You need Python 3.10 or newer. A CPU runs inference at 60–85 ms per frame.

```
pip install -e ".[dev]"          # package + benchmark/test tools
lega-engine weights              # lists the weight files and whether each is present
lega-engine weights --fetch base # downloads the base model from Hugging Face
```

Hugging Face does not host the champion. Download `lega_bus_best.pt` from this repo's **GitHub Releases** into `models/`, or retrain it with [training/README.md](training/README.md). Without it, the engine loads `base` and prints a warning. To keep weights in another folder, set `LEGA_MODELS_DIR=/path/to/models`.

To run without installing, use `python -m lega_engine ...` from the repo root with `PYTHONPATH=src`.

## Use

```
lega-engine count path/to/frames --out runs/count          # heads per image + previews with heads blurred
lega-engine estimate --profile profiles/example_new_single.json --frame front=f.jpg --frame rear=r.jpg
lega-engine --weights base --conf 0.3 count path/to/frames  # other weights: bus | scut | base | path.pt
```

```python
import cv2
from lega_engine import HeadDetector, Profile, estimate

det = HeadDetector()                       # champion, CPU (LEGA_DEVICE=0 for GPU)
heads = det.detect(cv2.imread("front.jpg"))
levels = estimate(Profile.load("profiles/example_new_single.json"), {"front": heads})
```

`estimate` projects each head onto the floor plan through a per-camera homography at head height. It counts the head in a zone that camera **owns**, so overlapping cameras count each person once. It then converts persons per m² into a level: `SEATS_AVAILABLE`, `STANDING`, `CROWDED` or `FULL`, matching GTFS-Realtime occupancy. We invented the profile in `profiles/` as an example, and the level thresholds stay placeholders until we cite a standard.

A profile with a `coverage` block links to a layout in `layouts/` and a recall curve. Each zone then also reports passengers, seated, standing, capacity, load factor and whether its seats are full, corrected for heads the cameras miss. Its level follows the TJ capacity of its bus type (see [docs/coverage.md](docs/coverage.md)). Repeat `--frame` for a camera to give a burst of frames from one stop. `estimate_burst` takes the median per zone and marks seats full only when most frames agree.

## Repository layout

```
src/lega_engine/     the package: detect.py (detector), occupancy.py (zones/levels), weights.py (registry),
                     evaluation.py (scoring rule), cli.py
profiles/            camera profiles, one per bus model
benchmarks/          fetch_data.py, eval_points.py, results/ (JSON + training curves), LEADERBOARD.md
training/            dataset preparation + Kaggle notebook generators (training/README.md)
docs/                datasets.md (sources, licences), model_card.md
tests/               pytest
models/  data/       weights and datasets; git ignores both
```

## Data sources

[docs/datasets.md](docs/datasets.md) lists every dataset with its link, licence and role. The main three: [CrowdHuman](https://www.crowdhuman.org/) (inside the base model), [SCUT-HEAD](https://github.com/HCIILAB/SCUT-HEAD-Dataset-Release) and [XiamenBus](https://github.com/AIOTGzg/PA-CAE). The repo contains no dataset files.

## Contributing

Team members can add their own approaches later. Work on a branch and run the benchmark; your model replaces the default when it beats the champion on the frozen test set. Details: [CONTRIBUTING.md](CONTRIBUTING.md).

```
pytest -q
```

## Limits

- **Domain:** we trained and tested on XiamenBus (Chinese city buses, 352×288 fisheye CCTV). Its train and test frames share buses and cameras, so expect more than 1.32 heads of error on Transjakarta cameras.
- **False alarms on empty buses:** the model counts some small dark objects as heads, such as grab-handle parts, buttons and letters on an LED sign. On two empty TJ photos it reported 3 and 1 heads.
- **Misses:** it loses heads 5–8 px tall at the far end of the aisle.
- Seat occupancy and door counting do not exist yet.

## Licences and credits

The code is licensed under AGPL-3.0, the same licence as Ultralytics. See [LICENSE](../LICENSE). Third-party parts carry their own terms. The base head model by [wesjos](https://huggingface.co/wesjos/YOLO26n-Crowdhuman-Head-Detection) is AGPL-3.0 + CC-BY-NC-4.0 (trained on CrowdHuman), [Ultralytics](https://github.com/ultralytics/ultralytics) is AGPL-3.0, and XiamenBus states no licence for its images. You may use the models for research and the competition. A Transjakarta deployment needs a retrain on licensed data.

Claude (Anthropic) helped write the code, notebooks and docs. The team reviews them and answers for them.
