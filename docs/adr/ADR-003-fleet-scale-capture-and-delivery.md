# ADR-003: Event-triggered snapshots, central inference, open-standard delivery

**Status:** Proposed
**Date:** 8 Dec 2026
**Deciders:** Stevan Pohan (leader), Jeremy Sean, Takeshi Henderson

## Context

Lega reached the STACK 2026 Final (semifinal score 90.1). Judges named Transjakarta access as the biggest risk. Transjakarta's written answer (PPID, by 1 Dec) says:

- Cabin CCTV connects to the control centre, but live streaming versus local recording depends on each fleet's system.
- Crowding is judged against capacity per bus type: SB 65, MB 30, AB 115, MAXI 79, LE 64.
- Any system must process data in aggregate, restrict access, store data securely and limit use to its stated purpose.

Transjakarta operates 5,000+ vehicles from several manufacturers. We do not know its internal software stack. We have no Transjakarta frames.

Questions this ADR settles: when to capture, where to run the model, what to store, and how levels reach the TJ app, bus stop screens and the control room.

## Decision

1. **Capture on bus events.** One snapshot per counting camera when the doors open (load on arrival), one 8 s after the doors close (load on departure), one retry on low confidence, one mid-segment capture on segments over 3 min, one zero check at the terminus. Snapshots give net change per stop. Boardings and alightings need door-camera line counting, which runs only as a sampled research mode (about 5% of buses with door cameras).
2. **Infer centrally by default.** Inference workers in the control centre pull snapshots from the existing video system. An edge box is an optional adapter for buses that only record locally, and it sends only the reading.
3. **Drop frames after inference.** Frames live in worker memory only. A small, opt-in, face-blurred evaluation sample is the single exception, with a 30-day automatic deletion.
4. **Store readings only.** Readings go to PostgreSQL with TimescaleDB, kept 13 months in full and as hourly aggregates after that.
5. **Deliver on open standards.** GTFS-Realtime VehiclePositions with occupancy fields for the TJ app backend, REST and SSE for screens and the control room, daily Parquet for analysts.
6. **Level by TJ capacity.** Load factor = estimated passengers / capacity of the bus type. Area split only where a layout profile exists. Every reading carries a capability tier (T0 to T3).
7. **Pinned routes for passengers.** A passenger pins one bus stop, route and direction. The pinned page and web push read one route's stream from the public API. Native widgets and lock-screen cards belong in the TJ app, fed by the same GTFS-Realtime feed.

## Options Considered

### Option A: Event-triggered snapshots, central inference (chosen)

| Dimension | Assessment |
|---|---|
| Complexity | Medium. Needs an event adapter and a snapshot adapter for TJ's video system. |
| Cost | About 100 to 200 frames/s at fleet peak. One CPU server or one mid-range GPU. No bus hardware. |
| Scalability | Scales with departures. Add workers behind a queue. |
| Team familiarity | High. Python, FastAPI, the existing engine. |

**Pros:** no purchase for buses that already stream. Frames stay inside TJ's network. About 32 Mbit/s into the control centre at peak.
**Cons:** depends on the video system offering a snapshot or stream per camera. Buses that only record locally get no reading.

### Option B: Continuous video analytics

| Dimension | Assessment |
|---|---|
| Complexity | High. Stream decoding for 10,000+ cameras. |
| Cost | About 12 Gbit/s of video and GPU servers to decode and infer. |
| Scalability | Poor at fleet size. |
| Team familiarity | Low. |

**Pros:** smoother counts between stops.
**Cons:** crowding only changes at stops, so the extra frames add cost and privacy exposure for no passenger benefit.

### Option C: Edge inference on every bus

| Dimension | Assessment |
|---|---|
| Complexity | High. Device fleet management, updates, power, heat. |
| Cost | One device per bus, thousands of units. |
| Scalability | Good for bandwidth. Hard for operations. |
| Team familiarity | Low. |

**Pros:** works without a live video link. No image leaves the bus.
**Cons:** hardware purchase and maintenance across 5,000+ vehicles. Model updates must reach every bus.

## Trade-off Analysis

Option A matches what Transjakarta already has (cameras linked to the control centre on at least part of the fleet) and needs no new hardware there. Option C keeps privacy strongest but turns a software pilot into a hardware programme. We keep it as an adapter for buses without a live link, running the same engine container. Option B fails on cost.

Delivery on GTFS-Realtime and REST means Transjakarta's app team and PIS vendor can integrate without knowing our internals, which matters because we do not know their stack.

## Consequences

- **Easier:** piloting on one corridor with buses that already stream. Adding a bus type through the registry. Analysts get clean aggregate data from day one.
- **Harder:** calibrating area levels per layout. Handling buses whose video system has no snapshot interface.
- **Revisit:** Kafka versus Redis Streams once real event rates are known. Edge boxes if TJ wants buses that only record locally. Detector licence before any deployment (retrain under Apache-2.0).

## Action Items

1. [ ] `data/levels.json` and `bus_type` seed from TJ's capacity table
2. [ ] `EventSource` and `FrameSource` interfaces with simulator, frame bank, video file and RTSP snapshot implementations
3. [ ] Test that fails if a frame is written to disk outside the evaluation sampler
4. [ ] Reading schema with tier, confidence, model and profile versions, idempotent key
5. [ ] GTFS-Realtime feed with a parse test
6. [ ] Access log and role check on operator, analyst and admin routes
7. [ ] Ask TJ's security and IT unit which fleets stream live and what snapshot interface their video system offers
