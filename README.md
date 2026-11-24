# Lega: live bus occupancy for Transjakarta halte (prototype)

Team InfokanPiaoLiang · STACK 2026 (GDGoC ITB) · Case 2

> **This prototype runs on SIMULATED data.** None of it comes from Transjakarta, and every page shows a "SIMULATED DATA" banner.

## Status (24 Nov 2026)

| Part | Status |
|---|---|
| Corridor simulator, route 1 Blok M → Kota (`lega/sim.py`) | Works, simulated |
| Occupancy API with live push (`lega/api.py`) | Works |
| Halte display (`web/halte.html`): ETA, stops away, "as of" halte, level, women's / mixed zones | Works on simulated data |
| Operator dashboard (`web/dashboard.html`): corridor strip, bunching alert | Works on simulated data |
| Tests (`tests/`) | 4 simulator tests pass |
| Occupancy engine | Moved to the **lega-engine** repo on 24 Nov 2026 |
| Mobile rider view, ✓ ✗ feedback, GTFS-Realtime export | **Not started** |

## Run

From this folder:

```
pip install -r requirements.txt
uvicorn lega.api:app --reload
```

Then open:
- Halte display: http://localhost:8000/halte.html?stop=bundaran-hi (pick any halte from the dropdown)
- Operator dashboard: http://localhost:8000/dashboard.html

Two environment variables control the demo: `LEGA_SPEED` sets simulated seconds per real second (default 5), and `LEGA_SEED` fixes the random seed so the demo repeats (default 7).

Tests: `python -m pytest -q`.

## Occupancy engine (separate repo)

The **lega-engine** repo (sibling folder `../lega-engine`) turns cabin CCTV frames into head counts and zone levels. It holds the detector, camera profiles, training notebooks, benchmarks and dataset sources. Its current model misses by 1.32 heads per frame on the XiamenBus bus-CCTV test set. The simulated demo runs without it. Once the app reads camera frames, it will install a tagged engine release (see `requirements.txt`) and call:

```python
from lega_engine import HeadDetector, Profile, estimate
```

The engine's models carry AGPL-3.0 / CC-BY-NC-4.0 licences, which limit them to research and the competition (see [ADR-001](docs/adr/ADR-001-prototype-vs-target-stack.md)).

## How the simulation works

- Buses leave Blok M about every 4 minutes, with random variation.
- Riders arrive at each halte, and boarding takes longer as more riders wait. A late bus meets more riders, dwells longer and falls further behind; the bus behind it catches up and carries fewer riders. The simulator models this bunching mechanism, so the "packed bus, then emptier bus" pattern comes out of the rules with no script.
- When a bus leaves a halte, the simulator emits a reading for the women's area, the mixed area and the whole bus. The occupancy engine will emit the same reading from cabin camera frames.
- Levels: Seats / Standing / Crowded / Full, mapped to GTFS-Realtime occupancy status.

## Placeholders to replace (see `data/route1.json`)

- **Stop order** for route 1: check it against the TJ app.
- **Boarding rates, alighting shares, travel times, `demand_scale`**: illustrative values, tuned for the demo.
- **Bus capacity (30 seats / 85 total) and women's-area share (30%)**: replace with the manufacturer's rated figures.
- **Level thresholds**: placeholders until we cite a standing-density standard (proposal reference [11]).

## API

- `GET /api/stops`: list of halte
- `GET /api/stops/{id}/arrivals`: next buses with ETA, stops away, measurement halte, levels per zone, `simulated: true`
- `GET /api/stops/{id}/stream`: the same data, pushed every 2 s (Server-Sent Events)
- `GET /api/fleet`: every bus on the corridor with its load level and bunching flag

## Proposal and team docs

Everything for the STACK semifinal lives in [`docs/`](docs/). Start with [`docs/HANDOVER.md`](docs/HANDOVER.md): status, deadlines and next steps.

- Proposal: `docs/semifinal/proposal_draft.md`; render with `python docs/semifinal/build_proposal.py` (needs `pip install markdown pypdf` and Microsoft Edge on Windows; prints the content-page count).
- Figures and display mockups: `docs/semifinal/figures/` (`make_mockups.py` rebuilds the halte and app mockups).
- Transjakarta PPID request: `docs/semifinal/ppid/` (`build_ppid.py`). Video script: `docs/semifinal/video_script.md`.
- Evidence: `docs/evidence/` (bunching tally + screenshots), survey and load-log protocol in `docs/semifinal/evidence_survey_and_load_log.md`.

Generated PDFs/HTML are not committed; rebuild them. Reference photos (`resource/`, `image/`) and the organiser's handbooks stay outside git.

## Third-party resources and AI assistance

FastAPI, Uvicorn, pytest. The lega-engine README lists the engine's credits. Claude (Anthropic) helped write the simulator, API, pages and tests; the team reviews the code and answers for it.
