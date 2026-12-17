# Third-party resources

## Libraries

| Library | Use | Licence |
|---|---|---|
| FastAPI, Uvicorn | API server | MIT, BSD-3-Clause |
| gtfs-realtime-bindings, protobuf | GTFS-Realtime feed | Apache-2.0, BSD-3-Clause |
| pywebpush, py-vapid, cryptography | Web push for a pinned route | MPL-2.0, MPL-2.0, Apache-2.0 or BSD-3-Clause |
| SQLAlchemy | Optional store of readings | MIT |
| Leaflet 1.9.4, in `web/vendor/leaflet/` | Street map on the operator monitor | BSD-2-Clause |
| pytest | Tests | MIT |
| Ultralytics | Detector training and inference | AGPL-3.0 |
| OpenCV | Image handling, homography | Apache-2.0 |
| NumPy | Arrays | BSD-3-Clause |

## Fonts

| Font | Use | Licence |
|---|---|---|
| PT Sans (ParaType), regular and bold, in `web/fonts/`. Subset to Basic Latin, Latin-1 and common punctuation, hinting removed, 20 KB for both (`pyftsubset --unicodes=U+0020-007E,U+00A0-00FF,U+2013,U+2014,U+2018,U+2019,U+201C,U+201D,U+2022,U+2026 --layout-features=kern,liga --no-hinting --drop-tables+=hdmx,gasp --flavor=woff2`) | All screens | SIL Open Font License 1.1, text in `web/fonts/OFL.txt` |

## Models

| Model | Use | Licence |
|---|---|---|
| YOLO26n CrowdHuman head detector by wesjos (Hugging Face) | Base model for fine-tuning | AGPL-3.0 and CC BY-NC 4.0 (trained on CrowdHuman) |
| `lega_bus_v3.pt` (ours) | Candidate head detector, `lega_bus_best.pt` fine-tuned on public bus CCTV from Roboflow Universe (CC BY 4.0, listed in engine/docs/datasets.md) and XiamenBus. Not the champion | Inherits the terms above. Research and competition use only. |
| `lega_bus_best.pt` (ours) | Champion head detector, fine-tuned on SCUT-HEAD then XiamenBus | Inherits the terms above. Research and competition use only. |

## Datasets

The repository contains no dataset files. Full list with links and roles: [engine/docs/datasets.md](engine/docs/datasets.md).

| Dataset | Use | Licence |
|---|---|---|
| CrowdHuman | Inside the base model | CC BY-NC 4.0 |
| SCUT-HEAD | Fine-tuning stage 1 | See its release page |
| XiamenBus (github.com/AIOTGzg/PA-CAE) | Fine-tuning stage 2 and frozen test set. Test split frames also stand in for cabin cameras in the simulated demo (`data/frame_bank.json` lists names and counts only). | No imagery licence stated |

## Map tiles

The street map on the operator monitor loads tiles from tile.openstreetmap.org at view time. Map data © OpenStreetMap contributors, ODbL 1.0, shown as an attribution on the map. Only the operator monitor loads them, and only when the operator picks the street map.

## Transjakarta information

Bus capacity per bus type comes from PT Transjakarta's written answer to our information request (PPID, December 2026). The project is not affiliated with or endorsed by PT Transjakarta.

Stops, door groups, positions, travel times and headways of the 31 BRT routes in `data/routes/` come from "GTFS Static Transjakarta" © 2026 PT Transportasi Jakarta, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Source: the TJ PPID page https://ppid.transjakarta.co.id/informasi/berkala, feed https://gtfs.transjakarta.co.id/files/file_gtfs.zip, files dated 20 Nov 2026.

We changed the data. `python -m lega.gtfs` keeps one trip per BRT route (listed in `data/brt_trips.json`), turns its stop times into travel times between stops, and keeps the shortest headway from `frequencies.txt`. It adds boarding rates and alighting shares per stop that are not from Transjakarta (hand-set on corridor 1, placeholders elsewhere). The repository keeps only these extracts, and the same command rebuilds them from a downloaded copy of the feed.

## Deployment note

Because of the licences above, the current weights suit research and this competition only. A deployment would need a detector retrained on data and code whose licences permit it.

## AI assistance

Claude (Anthropic) helped write the code, notebooks and docs. The team reviews them and answers for them.
