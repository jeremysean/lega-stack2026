# models/

Weights go here, and git ignores them (5 MB each; AGPL / CC-BY-NC licences). `lega-engine weights` lists which files you have and checks each against its SHA-256 in `src/lega_engine/weights.py`.

| Name | File | Get it |
|---|---|---|
| `bus` (champion) | `lega_bus_v3.pt` | GitHub Release of this repo, or `training/bus_v2_publicmix.ipynb` |
| `bus_v1` (champion until 13 Dec 2026) | `lega_bus_best.pt` | GitHub Release `engine-v0.1.0`, or `training/bus_finetune.ipynb` |
| `scut` | `lega_head_best.pt` | GitHub Release, or `training/scut_head_finetune.ipynb` |
| `base` | `yolo26n_crowdhuman_head.pt` | `lega-engine weights --fetch base` |

Set `LEGA_MODELS_DIR` to use another folder.
