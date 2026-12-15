# Lega: live bus crowding for Transjakarta bus stops

Team InfokanPiaoLiang · STACK 2026 (GDGoC ITB) · Case 2: Stronger Communities and Everyday Services

Lega tells passengers at a Transjakarta bus stop how full each upcoming bus is, and where inside it they will find room (women's area or mixed area). It counts passengers from the cabin CCTV that buses already carry, deletes the image after counting, and attaches a crowding level to each bus's arrival estimate.

> **This prototype runs on SIMULATED buses.** None of the bus data comes from Transjakarta, and every screen fed by simulated data shows a "SIMULATED DATA" banner. Not affiliated with or endorsed by PT Transjakarta.

## Core user flow

A simulated bus leaves a bus stop. The engine counts heads on a cabin frame and returns a level per area. The bus stop screen and the passenger view downstream show the bus with its level and "Measured at <stop>". The operator monitor shows the same bus.

## Status

Updated as the Final build progresses. Last update: 8 Dec 2026.

| Part | Status |
|---|---|
| Simulator for all 31 BRT routes from TJ's GTFS feed (`lega/sim.py`, `lega/gtfs.py`) | Works, simulated |
| Crowding API with live push (`lega/api.py`) | Works |
| Bus stop screen (`web/halte.html`) | Works on simulated data |
| Operator dashboard (`web/dashboard.html`) | Works on simulated data |
| Pinned route page (`web/pin.html`) | Works on simulated data. Web push not built yet. |
| Occupancy engine (`engine/`): head detector, floor mapping, zone levels | Works on still frames. Floor mapping tested on an example camera profile only. |
| Engine wired into the live flow | Planned for the Final build |
| Passenger view (`web/app.html`) | Works on simulated data, in Indonesian and English |
| GTFS-Realtime feed | Planned for the Final build |

## Repository layout

```
lega/        app package: API (FastAPI + Server-Sent Events) and corridor simulator
web/         bus stop screen, operator dashboard, shared stylesheet
data/        BRT routes from GTFS (routes/), trip list, shared simulator settings
tests/       app tests
engine/      occupancy engine package (lega-engine): detector, floor mapping, benchmarks, training scripts
             weights go in engine/models/ (see engine/models/README.md)
```

## Setup

Supported environment: Windows, macOS or Linux, Python 3.10 to 3.13, a current Chrome, Edge, Firefox or Safari.

App only (enough for the simulated demo):

```
pip install -r requirements.txt
python -m pytest -q
python -m uvicorn lega.api:app --port 8000
```

Then open:
- Bus stop screen: http://localhost:8000/halte.html?stop=G00034
- Operator dashboard: http://localhost:8000/dashboard.html
- Passenger view: http://localhost:8000/app.html (location needs HTTPS or localhost)
- Pinned route page: http://localhost:8000/pin.html
- Privacy: http://localhost:8000/privacy.html

Environment variables: `LEGA_SPEED` sets simulated seconds per real second (default 5). `LEGA_SEED` fixes the random seed so the demo repeats (default 7). `LEGA_OPERATOR_TOKEN` is the bearer token for the operator routes (`/api/fleet`, `/api/vehicles/...`). Without it they refuse every request, so set it before you start the server, for example `LEGA_OPERATOR_TOKEN=demo`. The dashboard asks for it once per tab.

`LEGA_CORS_ORIGINS` lists other sites, comma-separated, that may read the public API from a browser (default: none).

Engine (counting on frames):

```
pip install -e "./engine[dev]"
python -m pytest -q engine/tests
lega-engine weights
lega-engine count <folder of images> --out runs/count
```

Contributing: see [CONTRIBUTING.md](CONTRIBUTING.md) for branches, commits, checks and code rules.

## Demo access

- Public URL: to be added before Final Day. Host setup, deploy steps and teardown: [docs/deploy-aws.md](docs/deploy-aws.md).
- Local fallback: the setup above, no internet needed after install.

## Known limitations

- Buses, positions and passenger flows are simulated. Stops, door groups, travel times and headways of the 31 BRT routes come from the Transjakarta GTFS feed. Boarding rates per stop (hand-set on corridor 1, generated elsewhere) and bus capacity in `data/sim.json` are placeholders.
- The detector was trained and tested on XiamenBus (Chinese city-bus ceiling CCTV, 352 x 288 fisheye). On its 222 held-out test frames the count error is 1.32 heads per frame. Train and test frames share buses and cameras, and we expect a larger error on Transjakarta cameras. We have no Transjakarta cabin frames yet.
- The detector reports some false heads on empty buses and misses small heads at the far end of the aisle.
- Floor mapping uses an example camera profile. No real Transjakarta camera is calibrated.
- The model weights carry research-only licences (see THIRD_PARTY.md).
- The bus stop screen and the operator dashboard still have inline scripts, so their Content Security Policy allows `'unsafe-inline'` scripts. The pinned route page has none and forbids them. The other pages get the same strict policy once their scripts move to files.
- "Was this right?" answers go to the server log and an in-memory tally (`GET /api/feedback`). A restart clears the tally. They move to the database once it has a feedback table (#31).
- Rate limits live in the app's memory, so a restart resets them. Behind the HTTPS proxy they count real client IPs only when the app trusts the proxy's `X-Forwarded-For` header.

## Final Day record

| Item | Value |
|---|---|
| Starting commit | to be tagged `final-start` at check-in, 16 Dec 2026 |
| Final commit | to be tagged `final-submitted` at the cutoff |
| Final Day changes | to be filled at the cutoff |

## History of this repository

This repository started as a copy of the team's private development repositories, with internal documents removed (proposal sources, correspondence, survey files). Commit dates and authors are unchanged. Since 10 Dec 2026 the team works in this repository directly, and the Final build plan, ADRs and research notes live in `docs/`.

- App history comes from the private `lega` repository, from its first commit on 24 Nov 2026.
- The engine was developed 22 to 24 Nov 2026 outside git and first committed on 8 Dec 2026. Evidence of the earlier work: benchmark results dated 23 and 24 Nov in `engine/benchmarks/results/`, and the 1.32 result reported in our semifinal proposal (submitted 30 Nov 2026).

The committee may ask the team to show the private repositories.

## Team and contributions

| Member | Role | Contributions |
|---|---|---|
| Stevan Pohan | Leader, Product Manager | Problem framing, scope and timeline, Transjakarta outreach, passenger survey, proposal and video |
| Jeremy Sean | AI Engineer | Occupancy engine: dataset search, detector training and benchmark, floor mapping and zone levels |
| Takeshi Henderson | Software Engineer (full-stack) | Corridor simulator, API, bus stop screen, operator dashboard |

Final build contributions are added as they land.

## Third-party resources and AI assistance

Libraries, datasets and models with their licences: [THIRD_PARTY.md](THIRD_PARTY.md).

Claude (Anthropic) was used to help structure the proposal, improve the wording, and assist with coding (simulator, API, pages, engine, training notebooks, tests and docs). The team made all design decisions, verified the results, and answers for the code.

## Licence

Copyright 2026 Stevan Pohan, Jeremy Sean and Takeshi Henderson.

The code in this repository is licensed under the GNU Affero General Public License v3.0. See [LICENSE](LICENSE). Anyone who runs a changed version as a network service must publish its source under the same licence. For other terms, contact the team.

Route data in `data/routes/` comes from "GTFS Static Transjakarta" © 2026 PT Transportasi Jakarta, under CC BY 4.0, with our changes. See [THIRD_PARTY.md](THIRD_PARTY.md).

The model weights are not covered by this licence. They inherit AGPL-3.0 and CC BY-NC 4.0 and are for research and non-commercial use only. See [THIRD_PARTY.md](THIRD_PARTY.md).
