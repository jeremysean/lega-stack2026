# ADR-001: One stack, two depths: prototype now, target architecture in the proposal

**Status:** Proposed
**Date:** 24 Nov 2026
**Deciders:** Stevan Pohan (leader), Jeremy Sean, Takeshi Henderson

## Context

The semifinal proposal (§4.5) describes the stack Lega would run on inside Transjakarta: Python occupancy engine, FastAPI, PostgreSQL, Server-Sent Events, web clients, a GTFS-Realtime feed, Docker. The prototype built on 23 Nov uses a subset: an in-memory simulator, FastAPI, Server-Sent Events and plain HTML/JS pages, with no database and no Docker.

Question raised: is the proposal describing a "production stack" while we build a "simple stack", and is that a problem?

Forces:

- **Rules.** The handbook forbids presenting planned features as completed (General Rules 6–7). Judges score Technical Feasibility (20%) on "architecture, technology choices, data and achievable scope".
- **Time.** Proposal due 30 Nov; Final Day build session 16 Dec. Three members.
- **Hardware.** No GPU on the dev laptop; C: has ~5 GB free, D: ~29 GB.
- **Risk.** The hardest and most valuable part is the occupancy model, not the web stack (team view, 24 Nov).
- **Licences.** The available pretrained head detectors are Ultralytics models under AGPL-3.0, one also under CC-BY-NC-4.0 (non-commercial) because it was trained on CrowdHuman.

## Decision

Keep **one stack** and build it to **two depths**:

1. **Prototype depth (now → 16 Dec):** the same languages, framework and interfaces as the target, with heavy parts stubbed: in-memory state instead of PostgreSQL, a simulator instead of TJ's fleet feed, still frames instead of the video system, and a pretrained head detector run on CPU.
2. **Target depth (proposal, labelled as design):** PostgreSQL, live video grabber, GTFS-Realtime export, Docker deployment inside TJ's network, and a detector whose licence TJ can use.

The proposal states which depth each component is at (§4.1 table and §5.2 progress table). Effort goes to the occupancy engine first, because it carries the most risk and the most value.

## Options Considered

### Option A: Same stack, two depths (chosen)

| Dimension | Assessment |
|---|---|
| Complexity | Low now; grows only where needed |
| Cost | Free; CPU only |
| Scalability | Prototype: one corridor. Target: designed for fleet scale |
| Team familiarity | Python + web basics |

**Pros:** no rewrite between prototype and target (the API contract and engine interface stay the same); honest progress reporting is easy; time goes into the model.
**Cons:** the prototype does not prove database, deployment or live-video parts; judges may ask "what's real?", so the answer must be clear.

### Option B: Build the full target stack now

| Dimension | Assessment |
|---|---|
| Complexity | High (DB schema, migrations, Docker, video ingestion) |
| Cost | Time: most of the remaining 3 weeks |
| Scalability | Better on paper |
| Team familiarity | Lower |

**Pros:** looks complete.
**Cons:** no real camera feed or fleet data to connect to, so most of it would run on simulated input anyway; takes time from the model; no score benefit ("Using a particular tool… does not automatically earn additional points", Handbook p. 9).

### Option C: Shrink the proposal to the prototype stack

| Dimension | Assessment |
|---|---|
| Complexity | Lowest |
| Cost | None |
| Scalability | Weak story for a city-wide service |
| Team familiarity | High |

**Pros:** proposal and code match one-to-one.
**Cons:** loses the "how would this run at Transjakarta" argument that Technical Feasibility rewards; privacy design (frames stay inside TJ network) has no home.

## Trade-off Analysis

The risk in this project is "can a camera-based count produce a trustworthy level in a packed bus", not "can we run FastAPI with a database". Option A spends effort where the risk is, keeps interfaces stable so the target components can replace stubs one at a time, and stays honest as long as every component is labelled with its depth. Option B spends effort on parts that have nothing real to connect to yet. Option C undersells feasibility.

## Consequences

- **Easier:** focusing on the model; replacing the simulator with real data later (same `arrivals` contract); answering "what is done" in the video and pitch.
- **Harder:** we must keep the §4.1 and §5.2 tables accurate every time something changes.
- **Licence:** the pretrained detectors we use for testing are AGPL-3.0 (and one CC-BY-NC). Acceptable for a competition prototype and research. For a TJ deployment we must either buy an Ultralytics licence, or retrain an Apache/MIT-licensed detector (e.g. RT-DETR in a permissive implementation) on data TJ may use. The proposal already flags this (§4.4).
- **Revisit** after Final Day: database choice (PostgreSQL vs a time-series store) once real reading volumes are known.

## Action Items

1. [x] Prototype: simulator, API, bus stop screen, dashboard (23 Nov)
2. [ ] Occupancy engine v0: pretrained head detector + camera profile + floor mapping + zone levels on still frames (started 24 Nov)
3. [ ] Collect a small Transjakarta-like test set (50–100 frames, faces blurred) and label levels
4. [ ] Run the early detector test; put the result in proposal §6.1
5. [ ] Keep proposal §4.1 / §5.2 tables in sync with this ADR
6. [ ] Before any TJ pilot: resolve detector licence
