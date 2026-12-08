# Training

We train on **Kaggle** (free T4 GPU). On our own machines we prepare data, smoke-test the notebooks on CPU and evaluate.

| File | What |
|---|---|
| `make_scut_notebook.py` → `scut_head_finetune.ipynb` | Stage 1: base → SCUT-HEAD A+B (30 epochs, ~40 min on T4) |
| `make_xiamenbus_yolo.py` | Turns XiamenBus head points into YOLO pseudo-boxes; writes `training/upload/lega_xiamenbus_yolo.zip` |
| `make_bus_notebook.py` → `bus_finetune.ipynb` | Stage 2: SCUT model → XiamenBus (60 epochs, ~20 min on T4) |
| `run_notebook_local.py` | Runs a notebook's code cells on your machine (`LEGA_SMOKE=1` = 1 epoch, 8 images per split) |

Edit the `make_*_notebook.py` generators and regenerate the `.ipynb`; a test checks that they match.

## No personal paths

The notebooks contain no Kaggle username or dataset slug. They find their input by **marker files** anywhere under `/kaggle/input`:

| Notebook | Looks for | Optional override (settings cell / env var) |
|---|---|---|
| `scut_head_finetune` | SCUT-HEAD in Supervisely (`meta.json`) or VOC (`Annotations/` + `JPEGImages/`) layout, unpacked or `.tar`; downloads from Hugging Face if you attach nothing | `SCUT_DIR` |
| `bus_finetune` | `data.yaml` next to `points_test.json` (unpacked or `.zip`), and `lega_head_best.pt` | `DATA_DIR`, env `LEGA_DATA`, `LEGA_WEIGHTS` |

Each person uploads a private copy under any name (or gets one shared), attaches it and runs. Set `DATA_DIR` when you attach more than one matching input.

## Stage 2 step by step

```
pip install -e ".[dev]"
python benchmarks/fetch_data.py xiamenbus          # 66 MB -> data/xiamenbus/
lega-engine weights                                 # needs 'scut' and 'base' in models/
python training/make_xiamenbus_yolo.py              # -> data/xiamenbus_yolo/ + training/upload/lega_xiamenbus_yolo.zip (57 MB)
LEGA_SMOKE=1 LEGA_DATA=data/xiamenbus_yolo LEGA_WEIGHTS=models python training/run_notebook_local.py training/bus_finetune.ipynb
```

On Kaggle:
1. *Datasets → New Dataset*: upload `lega_xiamenbus_yolo.zip`, **Private**.
2. *Code → Import Notebook*: `training/bus_finetune.ipynb`. *Add Input*: that dataset. Accelerator **GPU T4**, Internet **On**. *Run All*.
3. Download the outputs into `training/output/<run>/` (git-ignored), then:
   - weights → `models/`
   - `metrics.json` + `results.png` → `benchmarks/results/<date>_<name>/` (committed)
   - `python benchmarks/eval_points.py --weights models/<file>.pt --name <date>_<name>` to confirm on CPU
   - add a row to `benchmarks/LEADERBOARD.md`

Keep `test_examples.png` and executed notebooks out of git: they show passengers' faces.
