<div align="center">

<img src="web/lega-icon.svg" alt="Lega logo" width="96">

# Lega

**See how full the next Transjakarta bus is, and where inside it there is room.**

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![YOLO26](https://img.shields.io/badge/detector-YOLO26n-111F68)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![License AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue)

Team InfokanPiaoLiang · STACK 2026 (GDGoC ITB) · Case 2: Stronger Communities and Everyday Services

</div>

> **This prototype runs on simulated buses.** None of the bus data comes from Transjakarta, and every screen fed by simulated data shows a "SIMULATED DATA" banner. Not affiliated with or endorsed by PT Transjakarta.

**Live demo:** https://lega.living or https://www.lega.living (simulated data, taken down after the Final). The link opens the landing page, which links to the four screens.

<p align="center">
  <img src="docs/images/bus-stop-screen.png" alt="The bus stop screen: a table of buses on route 1 toward Kali Besar Barat with columns for route, direction, Kepadatan (a bus drawn in the level of its areas, a level word and a chip per area), last stop, bus number and minutes to arrive" width="900">
</p>

<table>
  <tr>
    <td align="center"><img src="docs/images/passenger-view.png" alt="The passenger view on a phone, Stop Details: the next buses toward Kali Besar Barat with the arrival time, the level of the bus as a word and a bar count, and a chip for the women's area and the mixed area" width="260"></td>
    <td align="center"><img src="docs/images/operator-monitor.png" alt="The operator monitor: KPI tiles, a route list with a strip of buses per route, a network map with a dot per bus coloured by level (schematic, or a street map on OpenStreetMap), and an alert queue" width="620"></td>
  </tr>
  <tr>
    <td align="center">Passenger view</td>
    <td align="center">Operator monitor</td>
  </tr>
</table>

The images are captures of the running simulator at 1920 x 1080, 390 x 844 and 1280 x 800. The pages show Indonesian, since that is the passengers' language.

## What it does

A crowded bus looks the same as an empty one from the bus stop. Passengers on a Transjakarta corridor wait without knowing whether the next bus has a seat, standing room or no room, or whether the women's area at the front has space.

Lega counts heads on the cabin CCTV that buses already carry, turns the count into a level (seats, standing, crowded, full) for the whole bus and for each area, and shows it at the bus stop and on the passenger's phone before the bus arrives. A level always comes as a word and a bar count, so colour never carries the meaning alone.

## Features

- **Simulator for all 31 BRT routes** (49 corridors, 527 platforms) built from Transjakarta's GTFS feed, with bus types and capacity from Transjakarta's written answer.
- **Bus stop screen** for a 1080p panel: the table passengers already know, with a Kepadatan column that shows a bus drawn in the level of each area, a level word and a chip per area. The screen fits any window height. A screen can cover several door groups.
- **Passenger view** for phones, in Indonesian and English: pick a bus stop or use your location, see the next buses by direction, open one for its load per area, and answer "Was this right?".
- **Pinned route page**: pin one route and direction at a bus stop and reopen it from the home screen. Web push is off unless a VAPID key is set.
- **Operator monitor** behind a token: every route at once with a strip of buses per route, a schematic or street network map, a fleet table with tier and confidence, an alert queue for bunching, pipeline health.
- **Live push** to every screen over Server-Sent Events.
- **Occupancy engine** (`engine/`): a YOLO26n head detector, floor mapping from image to cabin zones, and zone levels. With `LEGA_ENGINE=1` the app runs it on stand-in cabin frames for corridor 1.
- **Capability tiers**: a bus with a calibrated camera layout (T3) gets a level per area. A bus known only by type (T2) gets one level for the whole bus.

## How it works

```mermaid
flowchart LR
    GTFS[TJ GTFS feed] --> SIM[Corridor simulator]
    SIM -- bus at a stop --> CAP[Capture worker]
    CAP -- cabin frame --> ENG[Occupancy engine]
    ENG -- head count and level --> SIM
    SIM --> API[FastAPI + SSE]
    API --> HALTE[Bus stop screen]
    API --> APP[Passenger view]
    API --> OPS[Operator monitor]
```

A simulated bus calls at a stop and leaves it. The capture worker takes a cabin frame, the engine counts heads and maps them to zones, and the level for each area goes to the API. The screens receive it by push. The levels follow the seats, hand grips and capacity of each bus type from Transjakarta's table.

A real response from `GET /api/stops/G00034/arrivals`:

```json
{
  "route": "1",
  "direction": "Toward Kali Besar Barat",
  "bus_id": "1-R07-047",
  "eta_min": 1,
  "stops_away": 1,
  "measured_at_stop": "Tosari",
  "measured_ago_s": 38,
  "levels": { "women": "STANDING", "mixed": "STANDING", "bus": "STANDING" },
  "load_pct": { "women": 35, "mixed": 59 },
  "bus_type": "AB",
  "tier": "T2",
  "simulated": true
}
```

## Tech stack

| Part | Technology |
|---|---|
| App and simulator | Python 3.10 or newer (the Docker image uses 3.12), FastAPI, Uvicorn, Pydantic |
| Push | Server-Sent Events |
| Clients | Plain HTML, JavaScript and web components. No framework, no build step. PT Sans served from the app. |
| Detector | Ultralytics YOLO26n, ONNX Runtime export, OpenCV |
| Data | Transjakarta GTFS static feed (CC BY 4.0), TJ capacity table, TJ passenger totals |
| Checks | pytest, Node test runner, ruff, mypy, pre-commit |
| Delivery | GitHub Actions CI, Docker image pushed to GHCR on every merge to `main` |

## Quick start

```bash
git clone https://github.com/jeremysean/lega-stack2026.git
cd lega-stack2026
pip install -r requirements.txt
LEGA_OPERATOR_TOKEN=demo python -m uvicorn lega.api:app --port 8000
```

On Windows PowerShell, set the token first with `$env:LEGA_OPERATOR_TOKEN = "demo"`. The simulator warms up for 5 simulated hours at start, which takes 15 to 25 seconds. Then open:

| Page | URL |
|---|---|
| Landing page | http://localhost:8000/ |
| Bus stop screen | http://localhost:8000/halte.html?stop=G00034 |
| Passenger view | http://localhost:8000/app.html |
| Pinned route page | http://localhost:8000/pin.html |
| Operator monitor | http://localhost:8000/dashboard.html (asks for the token) |
| Privacy | http://localhost:8000/privacy.html |

The passenger view asks for your location only on a button press, and the browser allows that on `localhost` or HTTPS only. To run in Docker: `docker build -t lega .` then `docker run -p 8000:8000 lega`.

| Variable | Default | Purpose |
|---|---|---|
| `LEGA_SPEED` | `5` | Simulated seconds per real second |
| `LEGA_SEED` | `7` | Random seed, so a demo repeats |
| `LEGA_DB` | unset | Path of a SQLite file that keeps the latest 6 hours of readings. Unset, nothing is stored. |
| `LEGA_VAPID_PRIVATE_KEY` | unset | Turns web push on for the pinned page. `python -m lega.push` prints a new key. |
| `LEGA_OPERATOR_TOKEN` | unset | Bearer token for the operator routes. Unset, they refuse every request. |
| `LEGA_CORS_ORIGINS` | none | Other sites, comma-separated, that may read the public API from a browser |
| `LEGA_ENGINE` | unset | `1` runs the detector on stand-in frames for corridor 1. Needs `engine/` installed and its weights and data. |

The engine on its own:

```bash
pip install -e "./engine[dev]"
lega-engine weights                          # lists the weight files and whether each is present
lega-engine count <folder of images> --out runs/count
```

The champion weights are a GitHub release asset, see [engine/models/README.md](engine/models/README.md). Host setup and teardown for the demo: [docs/deploy-aws.md](docs/deploy-aws.md). The demo runs on AWS behind Caddy with HTTPS and redeploys itself about 3 minutes after a merge to `main`. It is taken down after the Final.

## API overview

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/api/stops` | none | Every BRT platform with its routes and door group |
| GET | `/api/stops/{ids}/arrivals` | none | Next buses at one or more platforms, with levels |
| GET | `/api/stops/{ids}/stream` | none | The same board as Server-Sent Events |
| GET | `/api/stops/{ids}/trips` | none | Route and direction of every trip a passenger can board there |
| GET | `/api/routes` | none | Simulated trips |
| GET | `/api/levels` | none | Level cutoffs per bus type |
| GET | `/api/health` | none | Simulator and engine health |
| POST | `/api/feedback` | none, rate limited | "Was this right?" answer |
| GET | `/api/feedback` | none | Tally of the answers since the last restart |
| GET | `/api/fleet` | operator token | Corridor view for the monitor |
| GET | `/api/vehicles/{id}` | operator token | One bus with its tier and reading |

`{ids}` takes one platform ID or several separated by commas. Responses carry security headers and a content security policy, and public reads can be cached for 5 seconds.

## Project structure

```
lega/        FastAPI app, corridor simulator, GTFS import, capture worker, bus registry, data contract (models.py)
web/         bus stop screen, passenger view, pinned page, operator monitor, shared components and tokens
data/        BRT routes from GTFS, trip list, level cutoffs, bus registry, frame bank list
engine/      occupancy engine package (lega-engine): detector, floor mapping, benchmarks, training scripts
tests/       app tests (pytest) and page logic tests (Node)
docs/        build plan, decision records, public data notes, deploy notes, footage log, screenshots
```

## Testing

```bash
ruff check . && ruff format --check .
mypy
python -m pytest -q tests
node --test tests/*.test.mjs
python -m pytest -q engine/tests
```

CI runs these on every pull request, then builds the Docker image and smoke-tests it.

On `main` on 18 Dec 2026 the suites held 273 app tests, 18 page logic tests and 62 engine tests. All pass in CI. A few skip when weights or data are missing, such as the engine test that needs the Ultralytics weights. The tests cover the simulator and its demand, the registry and level cutoffs, the API routes, token check and rate limits, the data contract, the design token contrast pairs, and the engine's geometry and scoring. They do not cover the page markup in a browser. Contrast is checked from the tokens, and no Lighthouse run is recorded.

## Status and limitations

- **Simulated data.** Buses, positions and passenger flows are simulated. Stops, door groups, travel times and headways come from the Transjakarta GTFS feed. Boarding rates and bus capacity in `data/sim.json` are placeholders, and so is the assignment of bus models to routes.
- **The detector has not seen a Transjakarta camera.** It was trained and tested on XiamenBus (Chinese city-bus ceiling CCTV, 352 x 288 fisheye). On its 222 held-out frames the count error is 1.32 heads per frame, with train and test frames from the same buses and cameras. On public bus cameras it never saw, recall was 0.15 to 0.39. A larger error is expected on Transjakarta. [engine/benchmarks/LEADERBOARD.md](engine/benchmarks/LEADERBOARD.md) lists every run.
- **False and missed heads.** The detector reports some false heads on empty buses and misses small heads at the far end of the aisle.
- **Floor mapping** uses an example camera profile. No real Transjakarta camera is calibrated.
- **GTFS-Realtime** VehiclePositions are served at `/gtfs-rt/vehicle-positions.pb` for simulated buses.
- **Web push** on the pinned page is off unless `LEGA_VAPID_PRIVATE_KEY` is set. It has not been tried on a phone.
- Feedback answers go to the server log and an in-memory tally, and a restart clears the tally. Readings are stored only when `LEGA_DB` is set, and the screens still read from memory.
- **Rate limits** live in the app's memory, so a restart resets them. The Docker image trusts the proxy's `X-Forwarded-For` header, so the demo counts real client IPs. Running uvicorn yourself behind a proxy needs `--forwarded-allow-ips`.
- **The operator monitor** still has an inline script, so its content security policy allows inline scripts. The other pages have none and forbid them.
- **Screens at a distance.** The bus stop screen follows the concept C mockup, so its level words are small at 1080p. They are readable from about 1 to 2 m. On 18 Dec the team checked a laptop at the distance that matches 6 m on a 43 inch screen, in a bright room. The colours were clear and the level words and the area chips could not be read. A real screen at 6 m has not been tried. A far reading mode was built on 18 Dec and removed the same day, when the Kepadatan column replaced it. The passenger distance test has not run.
- **Passenger survey, no usability test yet.** A two minute form in Indonesian, open 26 to 30 Nov and 17 to 18 Dec 2026. It has 30 responses and 21 completed by passengers who ride at least once a week: 15 men in the first round, 6 women in the second, 20 aged 18 to 24, none needing extra space. 86 percent had boarded a very full bus in the last month, and 81 percent then saw a lighter bus of the same route soon after. 57 percent would wait for the lighter bus when shown both levels. 12 of 21 found text plus a coloured bus picture easiest to understand. 19 of 21 found a separate women's area level useful, and 18 of 21 were comfortable with the cabin cameras. The sample is small, young and answered a hypothetical scenario. The task test on the screens, the icon test and a passenger who needs extra space (plan section 7) have not run.
- **Changes made from the survey: none.** The answers matched the design (text plus a coloured bus, a level per area), so no screen changed because of them.
- **Screens per bus stop.** A bus stop screen shows one GTFS platform (one door group), or several when listed by hand. The GTFS does not say which physical display faces which platforms. Only Senen TOYOTA Rangga has a checked grouping, in `data/screens.json`: `halte.html?screen=senen-monas` covers G00106 and G00107, and `?screen=senen-pulo-gadung` covers G00108 and G00109. Every other bus stop shows one platform per screen, which may not match its real displays.
- **Model weights** carry research-only licences, see [THIRD_PARTY.md](THIRD_PARTY.md).

## Final Day record

The Final Day Pocket Book has no build session, so the Final build started right after the finalists were announced. The team worked in this repository from 10 Dec 2026.

| Item | Value |
|---|---|
| Starting commit | [`0289c07`](https://github.com/jeremysean/lega-stack2026/commit/0289c07), tagged `semifinal-baseline`: the semifinal app plus the engine, 8 Dec 2026. The first Final build commit is on 10 Dec 2026. |
| Final commit | to be tagged `final-submitted` at submission, 18 Dec 2026 |
| Final Day changes | [Compare `semifinal-baseline` with `main`](https://github.com/jeremysean/lega-stack2026/compare/semifinal-baseline...main), and one line per merged pull request in [CHANGELOG.md](CHANGELOG.md) |

## History of this repository

This repository started as a copy of the team's private development repositories, with internal documents removed (proposal sources, correspondence, survey files). Commit dates and authors are unchanged. Since 10 Dec 2026 the team works in this repository directly. The Final build plan, ADRs and research notes are in `docs/`.

- App history comes from the private `lega` repository, from its first commit on 24 Nov 2026.
- The engine was developed 22 to 24 Nov 2026 outside git and first committed on 8 Dec 2026. Evidence of the earlier work: benchmark results dated 23 and 24 Nov in `engine/benchmarks/results/`, and the 1.32 result reported in our semifinal proposal (submitted 30 Nov 2026).

The committee may ask the team to show the private repositories.

## Team and contributions

| Member | Role | Contributions |
|---|---|---|
| Stevan Pohan | Leader, Product Manager | Problem framing, scope and timeline, Transjakarta outreach, passenger survey, proposal and video |
| Jeremy Sean | AI Engineer | Occupancy engine: dataset search, detector training and benchmark, floor mapping and zone levels |
| Takeshi Henderson | Software Engineer (full-stack) | Corridor simulator, API, bus stop screen, operator dashboard |

Final build contributions are added as they land. Each change is in the pull requests and in [CHANGELOG.md](CHANGELOG.md).

## Third-party resources and AI assistance

Libraries, datasets and models with their licences: [THIRD_PARTY.md](THIRD_PARTY.md). Data sources and how much each is trusted: [docs/TJ_PUBLIC_DATA.md](docs/TJ_PUBLIC_DATA.md).

Claude (Anthropic) was used to help structure the proposal, improve the wording, and assist with coding (simulator, API, pages, engine, training notebooks, tests and docs). The team made all design decisions, verified the results, and answers for the code.

How to contribute: [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

Copyright 2026 Stevan Pohan, Jeremy Sean and Takeshi Henderson.

The code in this repository is licensed under the GNU Affero General Public License v3.0. See [LICENSE](LICENSE). Anyone who runs a changed version as a network service must publish its source under the same licence. For other terms, contact the team.

Route data in `data/routes/` comes from "GTFS Static Transjakarta" © 2026 PT Transportasi Jakarta, under CC BY 4.0, with our changes. See [THIRD_PARTY.md](THIRD_PARTY.md).

The model weights are not covered by this licence. They inherit AGPL-3.0 and CC BY-NC 4.0 and are for research and non-commercial use only. See [THIRD_PARTY.md](THIRD_PARTY.md).
