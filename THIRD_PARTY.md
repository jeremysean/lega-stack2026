# Third-party resources

## Libraries

| Library | Use | Licence |
|---|---|---|
| FastAPI, Uvicorn | API server | MIT, BSD-3-Clause |
| pytest | Tests | MIT |
| Ultralytics | Detector training and inference | AGPL-3.0 |
| OpenCV | Image handling, homography | Apache-2.0 |
| NumPy | Arrays | BSD-3-Clause |

## Models

| Model | Use | Licence |
|---|---|---|
| YOLO26n CrowdHuman head detector by wesjos (Hugging Face) | Base model for fine-tuning | AGPL-3.0 and CC BY-NC 4.0 (trained on CrowdHuman) |
| `lega_bus_best.pt` (ours) | Champion head detector, fine-tuned on SCUT-HEAD then XiamenBus | Inherits the terms above. Research and competition use only. |

## Datasets

The repository contains no dataset files. Full list with links and roles: [engine/docs/datasets.md](engine/docs/datasets.md).

| Dataset | Use | Licence |
|---|---|---|
| CrowdHuman | Inside the base model | CC BY-NC 4.0 |
| SCUT-HEAD | Fine-tuning stage 1 | See its release page |
| XiamenBus (github.com/AIOTGzg/PA-CAE) | Fine-tuning stage 2 and frozen test set. Test split frames also stand in for cabin cameras in the simulated demo (`data/frame_bank.json` lists names and counts only). | No imagery licence stated |

## Transjakarta information

Bus capacity per bus type comes from PT Transjakarta's written answer to our information request (PPID, December 2026). The project is not affiliated with or endorsed by PT Transjakarta.

Stops, door groups, positions, travel times and headways of the 31 BRT routes in `data/routes/` come from PT Transjakarta's public GTFS feed (https://gtfs.transjakarta.co.id/files/file_gtfs.zip, files dated 20 Nov 2026, trips listed in `data/brt_trips.json`). The feed states no licence. The repository keeps only these extracts, and `python -m lega.gtfs` rebuilds them from a downloaded copy.

## Deployment note

Because of the licences above, the current weights suit research and this competition only. A deployment would need a detector retrained on data and code whose licences permit it.

## AI assistance

Claude (Anthropic) helped write the code, notebooks and docs. The team reviews them and answers for them.
