# Lega Final build plan (8 to 18 Dec 2026)

Team InfokanPiaoLiang. Written 8 Dec 2026, updated 10 Dec 2026 after the Final Day Pocket Book. Semifinal score 90.1 / 100.

**Status: agreed plan, tracked on GitHub (section 0). Every work item has an issue, and the team discusses it there.**

This file answers eight questions:

1. What do we build before the 18 Dec deadline, and how do we show the progress?
2. How would Lega run for a fleet of 5,000+ Transjakarta vehicles?
3. How do we handle many bus models when we cannot see a real Transjakarta camera?
4. What design system do the passenger view and the operator monitor share?
5. How do we run the work on GitHub (section 14)?
6. What must we check before the repo goes public (section 15)?
7. How big is Lega's load at Transjakarta scale, and which stack fits it (sections 3.2 and 3.9)?
8. How does the bus stop screen stay readable from far away (section 8.3)?

The decision behind the fleet design is in [ADR-003](adr/ADR-003-fleet-scale-capture-and-delivery.md).

## 0. Where status lives

This file holds the plan and the design reasoning. Status lives on GitHub, so it stays current and traceable:

- Work items: one issue per item, with an owner, labels and a due date.
- Progress: the project board "Lega Final build" and the pull requests that close each issue.
- What changed since the semifinal: [CHANGELOG.md](../CHANGELOG.md) and the tag `semifinal-baseline`.

Until 10 Dec this plan lived in the team's private `lega` repo, which is now archived (section 12).

### 0.1 What the Final Day Pocket Book changed (received 10 Dec)

Source: the STACK 2026 Final Day Pocket Book (organiser file, not in this repo). Where it differs from the 23 Nov handbook, the pocket book wins.

| Before | Pocket book | What we change |
|---|---|---|
| Final Day on 16 Dec with a build session | Final Day on Sat 19 Dec at Auditorium IPTEKS, CC Timur ITB, Bandung. Pitching only. No build session. | Section 9 now lists progress evidence. Build ends 18 Dec. |
| Criterion "Final Day Execution" 10% | Criterion "Development Progress" 10%: substantive, traceable progress from the semifinal version to the 18 Dec submission | Issues, pull requests, tags and a CHANGELOG are the evidence (section 9) |
| Freeze on 15 Dec | Deadline 18 Dec 23:59 WIB: repository link (required), deployment link (optional), deck link (required, as a Google Drive PDF, Canva or Google Slides link) | Three more build days. Freeze 17 Dec evening. Submit by 18 Dec 21:00. |
| Deck at most 15 slides | 15 slides excluding cover and appendix. English. 16:9. GDGoC ITB logo top-left and STACK 2026 logo top-right on every slide, same size and position, never stretched or recoloured. Logos at s.id/AssetsSTACK2026. | Update the deck outline in #26 |
| Repo public before submission | Every link must open for anyone with the link and stay open during judging | Item 23 finishes by 17 Dec |
| Demo on a hotspot | Offline event. Teams bring laptop, charger and adapters. Pitch and Q&A in English. Judges may ask any member. | Local fallback is the main demo path. Bring a hotspot and an HDMI adapter. |

---

## 1. What the Final round scores

Final rubric (Final Day Pocket Book, Evaluation Criteria):

| Criterion | Weight | What it means for the build |
|---|---|---|
| Functionality and Reliability | 30% | One core flow works every time in the demo. This is the biggest item. |
| Problem Fit and Usefulness | 20% | The flow serves the passenger at a bus stop. Show the TJ written answer and the survey. |
| Technical Quality | 15% | Architecture, maintainability, data handling. Contracts, tests, a real database, privacy rules in code. |
| Usability and Accessibility | 10% | Clear levels, feedback, colour-blind safe, large type on the bus stop screen. |
| Validation and Impact | 10% | Credible tests, honest limits. Test on camera views the model never saw, including empty buses. |
| Development Progress | 10% | Substantive, traceable progress from the semifinal version to the 18 Dec submission. Issues, pull requests, tags and a CHANGELOG show it (section 9). |
| Pitch and Technical Understanding | 5% | Every member can explain their part. |

Product requirements we must meet (Handbook, Final Phase, and Pocket Book): one complete core user flow, repo access for judges, setup instructions and supported environment, demo access, third-party and AI credits, known limitations with simulated parts named, the semifinal starting commit and the final commit, progress since the semifinal and member contributions in the README. A web product needs a reachable deployment or a reliable local setup. Deck: at most 15 slides excluding cover and appendix, in English. Pitch: 10 minutes presentation and live demo, 10 minutes Q&A.

The Final Day Pocket Book (received 10 Dec) replaces the 23 Nov handbook where they differ. Section 0.1 lists the changes.

### What the judges asked us to fix

| Judge note | Our answer in the Final build |
|---|---|
| The Xiamen test does not match Transjakarta camera angles. Test on camera layouts never used in training, including empty buses and blocked aisles. | Build a held-out "unseen layout" test set (section 6). Report empty-bus false alarms and blocked-aisle misses as their own rows. |
| The biggest risk is Transjakarta's skin in the game: no CCTV frames and no TJ app integration. | Design every TJ touchpoint as a swappable adapter on open standards (GTFS-Realtime, RTSP/ONVIF snapshot, REST). Show the adapters running on stand-in data. Send the follow-up email. |
| The survey has 15 passengers, all men. The women's area is one of our values. | Run a short passenger test with women before 16 Dec (section 7). |
| Video uploaded at 720p. | Record the demo backup video at 1080p. |

---

## 2. Should we clone the TJ app?

No clone of the app's screens. Transjakarta owns the TJ app, and its login, top-up and trip planner screens do not serve our flow.

We do follow TJ's visual language (decided 10 Dec). In production the bus stop screen and the app card are TJ surfaces, and passengers already know TJ's conventions: navy surfaces, red route badges, pink for the women's area, the column order of the current bus stop screen. Rules that keep this honest:
- No TJ logo, and no TJ name in a product header.
- Every surface carries a footer: "Concept for Transjakarta. Not affiliated."
- `lega-sim-banner` shows whenever the data is simulated.
- Colours come from public photos and our semifinal mockups. We copy no TJ app assets.

We build three thin clients on one API, and one integration surface for Transjakarta:

| Surface | Who uses it | Form | Status |
|---|---|---|---|
| **Lega passenger view** | Passenger on a phone at or near a bus stop | Mobile-first web app (PWA, installable from the browser) in TJ's visual language under the Lega name | New |
| **Pinned route page** | Passenger who waits at the same bus stop for the same route every day | One small PWA page per pin, saved to the home screen, plus web push (section 2.1) | New |
| **Bus stop screen** | Passengers waiting inside the bus stop | Web page on a 16:9 screen, concept C layout, sized for viewing distance (section 8.3) | Exists, restyle |
| **Operator monitor** | Control room staff | Desktop web page | Exists, extend |
| **Integration surface** | Transjakarta's app team and PIS vendor | GTFS-Realtime feed + REST API + one embeddable web component `<lega-crowding>` | New |

How to present the TJ app in the pitch: show the existing static mockups from the semifinal proposal labelled "Mockup: how a TJ app card could show Lega". Then show the `<lega-crowding>` component running live inside a plain neutral demo page. This tells judges that TJ can add Lega with one feed or one component, and it keeps us honest about what is ours.

### 2.1 Pinned route at a long bus stop

User story (Jeremy's own observation at Senen Toyota Rangga): the bus stop is long, and it has one screen at each end. The east end shows buses heading east and the west end shows buses heading west. A passenger waiting at the far end for a westbound bus sees only the eastbound list. Take photos of both ends before 13 Dec. They become pitch evidence. Item 29 (screen geometry and short runs on the same trip) was cut on 11 Dec.

Flow:
1. The passenger opens Lega. The phone's location suggests the nearest bus stop. The passenger confirms it.
2. The passenger picks the route and the direction once and taps "Pin".
3. Lega creates a page such as `/pin/senen-toyota-rangga/2?dir=west` and offers "Add to home screen".
4. The pinned icon opens straight to the next 2 or 3 buses on that route: minutes away, level per area, "Measured at".
5. Optional: web push when a pinned bus is 2 stops away. Example: "Route 2 west: next bus in 3 min, Seats available."

Rules:
- Location only suggests the bus stop. The passenger always confirms the direction, because indoor GPS error (often 10 to 30 m) cannot tell the two ends of a long bus stop apart.
- Pins live in the browser's local storage. Lega keeps no account and no location history.
- The pinned page loads under 50 KB and opens one SSE stream for one route and one direction.
- iOS delivers web push only to a page installed on the home screen. Android Chrome works from the browser.

### 2.2 Native app decision

We build no native app for the Final.

| Option | Verdict | Reason |
|---|---|---|
| Web app + pinned page + web push | **Build** | One link opens on any judge's phone. Reliable local fallback. Same code as the bus stop screen and monitor. |
| Native home-screen widget (Android, iOS) | Mockup only | iOS needs a Mac, Xcode and Apple signing to install, and iOS refreshes widgets on its own budget (often 15 min or more). A bus 3 minutes away needs faster updates. |
| iOS Live Activity, Android ongoing notification | Mockup only | Fits best inside the TJ app, which is native and already installed. We show it as what the TJ app can add from the Lega feed. |
| Flutter app (web + Android APK) with `home_widget` for an Android widget | Stretch, only if both conditions hold | (a) the core flow and the engine items are done by 14 Dec, and (b) a member has 2 free days. Jeremy knows Flutter but owns the engine critical path. The widget layout itself still needs native Android code. |

---

## 3. Fleet-scale design (target architecture)

This section is design. The prototype builds the same interfaces at demo depth (section 5).

### 3.1 Requirements

Functional:
- For each bus, produce a crowding level per area (women's area, mixed area) after each stop departure.
- Attach the level to the bus's arrival estimate at every downstream stop.
- Push levels to the operator monitor, the bus stop screens and the TJ app backend.
- Keep an aggregate history for analysis (load per route, stop, hour, bus type).

Non-functional:
- Freshness: a level reaches clients within 30 s of the doors closing. Buses take 1 to 3 minutes between BRT stops.
- Privacy (TJ written answer, point 4): aggregate output only, no identification, restricted access, secure storage, use limited to the stated purpose, protection against unauthorised access.
- Cost: no GPU required on buses. Inference fits in the control centre.
- Portability: we do not know Transjakarta's internal stack, so every integration point is an adapter on an open standard.

Constraints:
- 3 members, 8 build days left on 11 Dec (deadline 18 Dec 23:59 WIB).
- No real Transjakarta frames yet.
- Each fleet differs: some buses stream CCTV live, some record locally (TJ written answer, point 1).

### 3.2 Load estimate

Assumptions (upper bounds, to be replaced with TJ figures):

| Input | Value | Source |
|---|---|---|
| Vehicles operated | 5,000+ | Public sources, includes Mikrotrans minibuses |
| Buses in service at the same moment, peak | 4,000 (upper bound) | Assumption |
| Time between stop departures | about 2 min | Our route 1 timing |
| Cabin cameras per bus used for counting | 3 on average (1 on older single bus, 2 on older articulated, 6 on new single) | On-site check, 26 Nov |
| Frame size after resize | 640 x 360 JPEG, about 40 KB | Assumption |

Derived:

| Quantity | Peak value |
|---|---|
| Stop departures | 4,000 / 120 s = about 33 per second |
| Frames to process | 33 x 3 = about 100 per second (200 with a re-capture budget) |
| Inference compute at 80 ms per frame on one CPU core (measured on a laptop) | 100 x 0.08 s = 8 CPU-seconds per second, so 8 cores (16 at 200 frames/s). Planned at 50% load for headroom: 16 to 32 cores. ONNX or OpenVINO INT8 export should cut this by 2 to 4x (item 24 measures it). One mid-range GPU covers it with room to spare. |
| Network into the control centre | 100 x 40 KB = 4 MB/s, about 32 Mbit/s |
| Network per bus | 3 frames per 2 min, about 1 KB/s |
| Same fleet with continuous video at 1 Mbit/s per camera | 4,000 x 3 x 1 Mbit/s = 12 Gbit/s |
| Readings stored | about 2 million rows per day at most, about 300 bytes each. With time-series compression, about 25 GB per year |
| Passenger reads, upper bound | Public reports give about 1 million trips per day. Assume 20,000 passenger views open at the same moment at peak. |
| Distinct answers behind those reads | One per bus stop and direction (a few hundred), each changing about once a minute |
| Bus stop screens | A few hundred to about a thousand |

Conclusion: event-triggered snapshots cost about 1/400 of the bandwidth of continuous video, and one control-centre server handles the whole fleet's inference. Lega needs no new hardware on the buses that already stream to the control centre.

The write path is small. About 33 readings per second fits one PostgreSQL server with no sharding and no Kafka on day one. Only the read path grows with passengers, and every passenger at the same bus stop gets the same answer, so reads come from a short cache and one SSE channel per bus stop (section 3.9). The hard problems are freshness, ordering, camera faults and privacy. Sections 3.8.1 and 3.10 cover them.

### 3.3 When to capture

Bus events trigger every capture.

```
doors open at stop S    grab 1 frame per counting camera   (load on arrival)
doors close at stop S   (door signal, or GPS leaves the stop geofence)
   + 8 s settle          passengers find a place, the aisle clears
   grab 1 frame per counting camera (timeout 2 s per camera)
   if confidence low:    grab once more 5 s later, keep the better reading
   if the segment to the next stop is longer than 3 min:
                          grab again at mid-segment
at the terminus, empty:  grab once as a zero check for that camera (drift and blockage alarm)
```

Why this rule:
- Crowding only changes at stops, so a reading after each departure is all a passenger downstream needs.
- Load scales with service automatically. Peak hours have more departures and get more readings. Off-peak gets fewer. No separate peak schedule is needed.
- The 8 s settle avoids counting passengers still moving through the door.
- The terminus zero check is free ground truth: an empty bus should read zero. A camera that reads 4 at an empty terminus is blocked, moved, or miscalibrated.
- The arrival frame gives the load on every segment between stops, and the change at each stop. It doubles the snapshot count, which section 3.2 already covers with its 200 frames/s budget.

Limit: two snapshots give the **net** change at a stop. Ten passengers boarding and ten alighting look the same as one and one. Section 3.12 covers how to count boardings and alightings separately.

### 3.4 Where to run the model

| Bus type of connection | Where inference runs | What leaves the bus |
|---|---|---|
| CCTV already streams to the control centre | Control centre (central inference) | Nothing new. The grabber pulls a snapshot from the existing video system. |
| CCTV records only on the bus | Small edge box beside the bus recorder (option, only if TJ wants these buses) | Only the reading as JSON, about 300 bytes. No image leaves the bus. |
| No usable camera | Nowhere | Door counts if available (fallback B), or no level ("No data" shown) |

Same engine container for both places (x86 for the control centre, ARM build for an edge box). Central first because it needs no hardware purchase. Details and trade-offs in ADR-003.

### 3.5 Which AI is enough

| Step | Model | Why it is enough |
|---|---|---|
| Count heads | YOLO26n head detector, 5.6 MB, already fine-tuned on bus CCTV (count error 1.32 on XiamenBus test) | Runs on CPU in 60 to 85 ms. A ceiling camera sees heads best. We report a level with 4 steps, so a count error of 1 to 2 passengers rarely changes the level. |
| Count to level | Plain arithmetic: load factor = estimated passengers / TJ capacity for that bus type | Transjakarta judges crowding by capacity per bus type (written answer, point 5). No model needed. |
| Split by area | Homography from a per-layout camera profile | Geometry, no model. Only where a layout profile exists. |
| Hidden passengers | Per-layout visibility factor (share of the cabin each camera sees), fitted from door counts or labelled frames | One number per layout, no model. |

What we do not use: video tracking, density-map networks, large vision-language models, face or gender recognition. They cost more compute and add privacy risk for no gain at a 4-step level.

Production note: the current weights inherit AGPL-3.0 and CC BY-NC terms. For a Transjakarta deployment, retrain a detector under a permissive licence (for example RT-DETR or YOLOX under Apache-2.0) on data Transjakarta allows.

### 3.6 Many bus models: the profile registry

Five capacity types come from Transjakarta (SB 65, MB 30, AB 115, MAXI 79, LE 64). Many manufacturers build each type, and camera mounts differ. We store this as four linked tables:

```
bus_type      code (SB, MB, AB, MAXI, LE), seats, hand_grips, capacity      from TJ written answer
layout        camera set, floor plan, area polygons, visibility factor      one per "same body, same camera mounts"
bus_model     manufacturer, body, bus_type, layout                          many models can share one layout
vehicle       fleet number, bus_model, cameras in service                   one per bus
```

Each layout is calibrated once, never each bus. A few dozen layouts can cover thousands of buses.

Each reading carries a **capability tier**, so an uncalibrated bus still gives passengers something useful:

| Tier | What we know about the bus | What Lega shows | Confidence |
|---|---|---|---|
| T3 | Layout calibrated | Level per area (women's, mixed) | High |
| T2 | Bus type known, layout not calibrated | One level for the whole bus, from count / type capacity, with a default visibility factor | Medium |
| T1 | Only door counts | One level from door in/out counts | Medium |
| T0 | Nothing usable | "No data" | n/a |

This answers "is one CCTV setting transferable?" directly. Whole-bus levels transfer to any bus of a known type without calibration. Area levels need one calibration per layout, done from one empty-bus frame per camera.

### 3.7 What we keep and what we delete

| Data | Kept where | How long | Notes |
|---|---|---|---|
| Raw frame | In memory of the inference worker only | Seconds. Dropped after inference. Never written to disk. | Default for all production traffic |
| Calibration frame (empty bus) | Encrypted store inside TJ network | Until the layout changes | No passengers in it |
| Evaluation sample | Encrypted store inside TJ network, faces blurred at capture | 30 days, then deleted automatically | Opt-in, logged, a small share of frames, used to measure accuracy |
| Reading (counts, level, confidence, model and profile version) | Time-series table | 13 months at full detail | Aggregate. No image, no identity. |
| Hourly aggregates per route, stop, bus type | Same database, continuous aggregate | Kept for analysis | Feeds data science |
| Access log (who read what) | Append-only table | 2 years | TJ point 4 |

### 3.8 Getting data to the TJ app, the bus stop screens and the control room

```
                  Transjakarta network
 +-------------------------------------------------------------------------+
 |  Vehicle events (AVL, GTFS-RT, door signal)   Video system (live CCTV)  |
 |          |                                           |                  |
 |   [event adapter]                              [frame adapter]          |
 |          |                                           |                  |
 |          +--------> capture queue (stream) <---------+                  |
 |                            |                                            |
 |                   [inference workers] x N   frames dropped here         |
 |                            |                                            |
 |                       readings stream                                   |
 |                       /     |      \                                    |
 |        [time-series DB] [latest-state cache] [GTFS-RT builder]          |
 |                             |                       |                   |
 |                       [Lega API: REST, SSE]   feed.pb every 15 s        |
 |                      /       |        \             |                   |
 |      operator monitor  bus stop screens   TJ app backend (pulls feed)   |
 +-------------------------------------------------------------------------+
                                              |
                                        TJ app on phones
```

Delivery channels:

| Consumer | Channel | Update rhythm |
|---|---|---|
| TJ app | TJ's own backend pulls our GTFS-Realtime VehiclePositions feed (`occupancy_status`, `occupancy_percentage`, and `multi_carriage_details` per area or carriage). Phones never call Lega directly. | Feed rebuilt every 15 s, the norm for GTFS-RT feeds |
| Bus stop screens | SSE push from the Lega API, or the PIS vendor pulls the REST API | Push on each new reading |
| Operator monitor | SSE push | Push on each new reading |
| Analysts | Daily Parquet export to object storage, plus read-only SQL views | Daily |
| Other TJ systems, if TJ runs a message bus | Readings topic (Kafka-compatible) | Each reading |

"Real time" here means: a passenger sees a level that is at most one stop old, and it arrives within 30 s of that stop. Latency budget:

| Step | Budget |
|---|---|
| Settle after doors close | 8 s |
| Grab frames | 2 s |
| Queue + inference | 2 s |
| Write + push | 1 s |
| GTFS-RT rebuild (worst case wait) | 15 s |
| **Total** | **28 s** |

The bus stop screen and the operator monitor get each reading by SSE, so their budget is 13 s. Only the TJ app waits for the GTFS-RT rebuild.

### 3.8.1 Bus stops close to each other

Some runs between bus stops take about a minute in clear traffic: Tosari to Bundaran HI, Kwitang to Senen, Grogol to Roxy. The risk is a bus reaching the next bus stop before the reading from the previous one is on screen.

Service level objective (SLO): p95 time from doors closing to the bus stop screen stays below the shortest run between two bus stops on the corridor. Item 29 was cut on 11 Dec, so the three runs come from GTFS scheduled times (expected 45 to 90 s). Item 24 measures the p95 at fleet rate.

Rules for when the bus is faster anyway:
- Readings are ordered by `stop_sequence` within a trip, never by arrival time. A late reading from Tosari never replaces a reading from a later bus stop.
- The queue keeps only the newest capture job per vehicle. A newer capture replaces an older job still waiting.
- A bus leaves the arrival list when AVL says it arrived. Vision never decides that.
- Until the new reading lands, the screen shows the last one with its source, for example "Measured at Karet". This stays true, because crowding only changes at bus stops.
- The arrival snapshot (item 20) gives a second reading at the next bus stop, so one slow reading costs one stop at most.

### 3.9 Stack at fleet scale

We do not know Transjakarta's internal stack. So we present the stack we would recommend for this load, built on plain, widely used parts, with an adapter at every TJ touchpoint.

**Where it runs.** We assume no TJ infrastructure. The default is TJ's own servers in the control centre, where the cabin CCTV already streams, so frames never leave the building. The same Docker images also run in an Indonesian data centre or a Jakarta cloud region (AWS, Google Cloud and Microsoft all have one). No part of the stack needs a cloud-only service.

Sizing for 4,000 buses in service at peak (section 3.2):

| Part | Load | Machines |
|---|---|---|
| Inference workers | 16 to 32 CPU cores, fewer after ONNX (item 24) | 1 to 2 servers, or 1 with a mid-range GPU |
| API + Redis | The TJ app backend pulling the GTFS-RT feed every 15 s, about 1,000 bus stop screens, the operator monitor, and up to 20,000 open passenger views and pinned pages. Behind them sit a few hundred distinct answers, one per bus stop and direction. | 2 VMs |
| PostgreSQL | About 33 writes per second, about 25 GB a year | Primary + replica |

That is about 5 machines in a rack TJ already runs. Each open passenger view holds one SSE stream. A new reading is published once per bus stop channel through Redis pub/sub, so the API cost grows with open streams and stays flat as readings grow. The 20,000 streams on 2 VMs is an estimate we have not measured yet. For comparison, the readings tier on AWS Jakarta (EC2, ElastiCache, RDS Multi-AZ) costs about $800 a month on demand. The deck appendix uses this for the "what if cloud" question.

| Layer | Prototype (built) | Fleet scale (designed) | Why |
|---|---|---|---|
| Event and capture queue | In-process `asyncio.Queue` behind a `CaptureQueue` interface | Redis Streams. Kafka only if TJ already runs it. | Same producer and consumer code. One process needs no broker. |
| Inference workers | ONNX Runtime on CPU (item 24), one worker | N worker processes pulling from one queue. The frames of one departure run as one batch. | No GPU needed. Scale by adding processes. |
| Readings store | SQLAlchemy on SQLite in WAL mode (item 4). The EC2 demo moves to PostgreSQL in Docker Compose by 16 Dec if every Must works. | PostgreSQL with native partitioning by day (`pg_partman`), same models | One SQL database for readings, registry and access log. Plain PostgreSQL runs on any host and any managed service. Old partitions drop or move to Parquet in one step. |
| Latest state | In-memory dict per vehicle | Redis hash per vehicle | Clients read the latest level in O(1) |
| API | FastAPI, Pydantic models, SSE. One process, because the SSE broadcaster lives in memory. | Several processes behind a load balancer, SSE fan-out through Redis pub/sub | Typed contract and OpenAPI docs for TJ |
| Read path | `Cache-Control: max-age=5` and ETag on public GET routes. One SSE channel per bus stop and direction. | Same, plus a reverse proxy or CDN cache | Every passenger at one bus stop gets the same answer |
| Feeds | GTFS-Realtime protobuf (`gtfs-realtime-bindings`) | Same | The standard transit apps already read |
| Analytics | None | Daily Parquet export to S3-compatible storage | Data science tools read Parquet directly |
| Packaging and hosting | Docker image from GHCR on one AWS EC2 `t3.small` in Jakarta, the demo host (`docs/deploy-aws.md`), plus `uvicorn` on the demo laptop | Docker Compose, then Kubernetes or TJ's own platform | Runs inside TJ's network on their servers |
| Observability | `/api/health`, which returns 503 after 10 s without a good simulator tick (#57) | `/metrics`, JSON logs with a reading ID, Prometheus and the alerts in 3.10 | See 3.10 |

Parallel inference: the demo needs one worker. At fleet scale, parallel means several worker processes pulling from one queue. At 100 frames per second we need no threads inside one process, no GPU and no model server such as Triton. Item 24 shows this with measured throughput for 1, 2 and 4 workers.

### 3.10 Rules the code enforces

Privacy and access (from TJ written answer, point 4):
- The frame adapter hands frames to the worker in memory. A test fails if any code path writes a frame to disk outside the evaluation sampler.
- Role-based access: `passenger` (public levels), `operator` (fleet view), `analyst` (aggregates), `admin` (registry and calibration). Every request by a non-public role goes to the access log.
- Purpose limitation written into the README and the API terms: crowding information and service planning only.
- Secrets come from environment variables. Nothing secret in git.
- In the prototype, operator, analyst and admin routes need a bearer token read from an environment variable.
- Rate limits per IP on the feedback POST and on SSE connects.
- CORS allows our own origins only. Security headers: CSP, `X-Content-Type-Options`, HSTS through the host's HTTPS.

Quality of readings:
- Each reading carries model version, profile version, tier and confidence.
- A reading older than 5 minutes shows as stale. Older than 15 minutes shows "No recent data".
- If door totals and camera totals disagree by more than one level, confidence drops to low.
- Idempotency: a reading's key is `vehicle_id + trip_id + stop_sequence`. A retried capture overwrites instead of duplicating.

Operations (what the monitor alarms on):
- Camera last-frame age above 10 min while the bus is in service.
- Terminus zero check above 2 passengers for 3 runs in a row.
- Inference p95 above 2 s, queue lag above 10 s.
- Share of low-confidence readings per layout above 30% in an hour.

### 3.11 What the data enables later

Each reading row holds route, trip, vehicle, bus type, stop, time, passengers per area, load factor and confidence. With a few weeks of rows, analysts can:
- Build load profiles by route, stop, hour and day type, and find the peak load point of each corridor.
- Measure how often a full bus is followed within 5 minutes by a bus with seats (the bunching gap Lega exists for).
- Measure women's area use against mixed area use by time of day.
- Check whether a level shown at a bus stop changed passenger behaviour (did the next bus fill more after Lega said the first was full?).
- Feed a load forecast for the seat tip (board one stop earlier) and for schedule planning.
- Cross-check against TJ tap-in counts per stop to calibrate the visibility factor per layout.

### 3.12 Boardings and alightings (research mode, future work)

Snapshots measure load. Boardings and alightings per stop need one of these methods:

| Method | How | Cost | When |
|---|---|---|---|
| Door-camera line counting | The new single bus has one camera facing each of its 4 doors. While the doors are open (20 to 40 s), the worker reads a short clip at about 10 frames/s, tracks each head and counts crossings of a door line in each direction. Training data: PassengerHead door-camera frames. | About 300 frames per door per stop, 100 to 400 times a snapshot | Research mode on a rotating sample, for example 5% of buses with door cameras. Edge box or central worker. |
| Tap-in balance | Alightings = load on arrival + boardings - load on departure. Boardings come from bus stop gate tap-ins in the time window before the bus leaves. | No extra frames | Needs TJ tap-in data. Approximate, because a gate tap-in does not record which bus the passenger takes. |
| Door sensors (infrared or stereo counters) | Hardware counters above each door | Hardware per bus | Only if TJ already has them on some fleets |

Uses for research: boardings and alightings per stop and hour, dwell time against boardings (a direct cause of bunching), where passengers leave the bus, rough origin and destination patterns.

Privacy: line counting tracks a head for a few seconds inside one clip and keeps only the two totals. No track survives the clip.

Final build: design only. Demo on one PassengerHead clip only if the core flow is finished.

---

## 4. Constraint: no Transjakarta footage yet

Facts:
- The PPID written answer (by 1 Dec) gave capacity per bus type and privacy rules. It gave no camera specifications and no frames.
- The answer says live versus local recording depends on each fleet.
- We cannot count on frames arriving before 18 Dec.

Plan without footage:
1. Build every TJ-dependent part as an adapter with a stand-in source (frame bank, video file, simulator). The demo swaps sources by config.
2. Use TJ's capacity table now. This gives tier T2 levels for every bus type without any TJ camera.
3. Build the "unseen layout" test set from sources the model never trained on (section 6), and report it honestly.
4. If TJ sends clips, a short clip per bus type is enough to calibrate one layout and to run the test. The pipeline accepts a video file on day one.

---

## 5. Prototype scope by 17 Dec

### 5.0 Service scope (decided 10 Dec)

TJ's GTFS feed holds 241 routes in seven services (facts and sources in [TJ_PUBLIC_DATA.md](TJ_PUBLIC_DATA.md)). Lega covers BRT.

| Service | Routes | Bus types | Lega |
|---|---|---|---|
| BRT (numbered corridors and their variants) | 31 | SB, AB, MAXI | In scope. Dedicated lanes, enclosed bus stops with screens, large buses with cabin CCTV, a women's area, and the worst crowding and bunching. |
| Angkutan Umum Integrasi (non-BRT city routes) | 64 | LE, MB | Next step. Street-side stops have no screens, so passengers see Lega in the TJ app only. |
| Transjabodetabek, Royaltrans | 18, 13 | Mixed | Next step, as above |
| Mikrotrans | 98 | Minibus | Out. No women's area, and a full minibus is visible from the kerb. |
| Rusun, Bus Wisata | 14, 3 | Mixed | Out |

What the demo shows:

- **All 31 BRT routes run in the simulator** (item 31). Any BRT bus stop shows its next buses with route number and level. Routes, stops, travel times and headways come from TJ's GTFS feed through `python -m lega.gtfs`.
- **Corridor 1 is the scripted path for the core flow below.** It is the busiest corridor (1.99 million passengers in May 2026) and runs articulated, single and maxi buses.
- **One engine serves every route.** The detector counts heads, and the level depends on the bus type and layout. Nothing in the engine is tied to a route. A new route needs only its GTFS trips.

Two facts from the feed shape the build:

- 336 of the 536 BRT platforms are served by more than one BRT route. Arrivals at a bus stop must merge buses from every route that calls there, as TJ's current bus stop screens do.
- A bus stop has several screens, and each screen covers one or a few doors. In the feed each platform is a door group, and `platform_code` lists its doors (for example `K-L-M`). 529 of 536 BRT platforms have one. So one bus stop screen shows the platforms it covers, with every route that stops at those doors. The semifinal mockup already has a route column, and its sample rows show route 1 only. Example: Juanda has four platforms, and doors D-E-F serve routes 2, 2A, 3, 7F, 8 and 10H. A public video of Juanda shows one monitor above door B and one above door E on the same side, which matches one screen per platform: `?stop=G00116` (A-B-C) and `?stop=G00117` (D-E-F).
- The feed's direction tags mix loop trips (`L`), short turns (`P`) and regular trips (`R`). The main trip per route and direction is picked by hand once and kept in a list in the repo.

Core flow to make reliable (Functionality, 30%):

> A simulated bus leaves Karet. The capture worker takes a frame from the frame bank for that bus's layout. The engine counts heads and returns a level per area. Within 30 s the Lega passenger view at Tosari and the bus stop screen at Bundaran HI show the new level with "Measured at Karet". The operator monitor shows the same bus with its tier and confidence.

### 5.1 Work items

Status as of 10 Dec. Item numbers stay fixed, because section 14 turns each open item into one GitHub issue.

| # | Item | Owner | Depends on | Done when | Status |
|---|---|---|---|---|---|
| 1 | Contracts: `Reading`, `Arrival`, `Vehicle` Pydantic models in `lega/models.py`, `data/levels.json` from TJ capacity | Jeremy + Takeshi | none | Models merged, `GET /api/levels` serves the levels | Open |
| 2 | Bus registry: `bus_type`, `layout`, `bus_model`, `vehicle` seeded with the TJ capacity table and 3 layouts (older single, new single, older articulated) | Jeremy | 1 | Every simulated bus has a type and a tier | Open |
| 3 | Capture worker: `EventSource` (simulator), `FrameSource` (frame bank, video file, RTSP snapshot), engine call, reading out. Frames never touch disk. Stand-in frames picked by the simulated load. | Jeremy | 1, 2 | Integration test: departure event in, reading out, no file written | Open |
| 4 | Persistence: SQLAlchemy models on SQLite in WAL mode, idempotent upsert | Takeshi | 1 | Readings survive a restart | Open |
| 5 | API v1: arrivals, stream, fleet, vehicle detail, levels, health. Role check on operator routes. Access log. | Takeshi | 1 | `tests/test_api.py` covers every route | Open |
| 6 | GTFS-Realtime feed: `GET /gtfs-rt/vehicle-positions.pb` with occupancy per carriage or area | Takeshi | 5 | Feed parses with `gtfs-realtime-bindings` in a test | Open (Should) |
| 7 | Lega passenger view (PWA): pick stop, arrival list with level per area, bus detail, "Was this right?" yes or no | Takeshi (UI), Stevan (copy) | 5, 10 | Works on a 375 px phone. Lighthouse accessibility score 90 or higher. | Open |
| 8 | Bus stop screen in concept C style and tokens, one screen per door group with a route column (section 5.0) | Takeshi | 5, 10 | Readable at the measured viewing distance (section 8.3). Passes the distance test in section 7. Shows every route at its doors. | Open |
| 9 | Operator monitor: corridor strip, fleet table with tier and confidence, bunching alert | Takeshi + Jeremy | 5 | Levels readable without colour | Open |
| 10 | Design tokens and components (section 8) in `web/tokens.css` and `web/components/` | Takeshi | none | All clients use tokens only, no raw hex in page CSS | Open |
| 11 | Analytics page from stored readings | Jeremy | 4 | | Cut to the deck |
| 12 | Unseen layout test (section 6) | Jeremy | none | Result rows in `engine/benchmarks/LEADERBOARD.md` | Open |
| 13 | Passenger test with women (section 7) | Stevan | 7, 8 | At least 8 participants, 4 or more women, notes and changes logged | Open |
| 14 | Deployment: public demo URL on AWS EC2 in Jakarta (Docker, simulated data, `docs/deploy-aws.md`) + local fallback (`uvicorn`, no Docker needed) | Takeshi | 5 | A fresh clone runs in under 10 minutes by the README | Open |
| 15 | README: setup, environment, demo access, limits, simulated parts, credits, Final Day record | Stevan + all | all | Meets every Product Requirement line | Skeleton done 8 Dec |
| 16 | CI: lint and tests on every pull request | Jeremy | none | Green check on pull requests | Done in PR #1 |
| 17 | Deck (15 slides excluding cover and appendix, both logos on every slide) and 1080p backup demo video | Stevan | 13 | PDF ready 17 Dec. Outline in #26. | Open |
| 18 | Pinned route page (section 2.1): stop suggestion by location, route and direction pick, pin, home screen install, one-route stream | Takeshi | 5, 10 | A pin made on a phone reopens from the home screen to its 2 to 3 buses | Open |
| 19 | Web push for a pinned route (Android first) | Takeshi | 18 | A push arrives when the pinned bus is 2 stops away | Open (Should) |
| 20 | Arrival snapshot in the capture worker and the reading schema (`phase`: arrival or departure) | Jeremy | 3 | Each simulated stop produces two readings | Open |
| 21 | Submission repo | Jeremy | none | Judges' repo builds and runs from its README | Done 9 Dec, public step in section 15 |
| 22 | GitHub setup: labels, issues, project board (section 14) | Jeremy | plan approved | Every open item has an issue with an owner | Partly done 10 Dec. Takeshi's issues follow his review. |
| 23 | Make the repo public (section 15) | Jeremy | 15 | Checklist in section 15 complete by 17 Dec | Open |
| 24 | ONNX export and load test: replay the simulator at fleet rate against 1, 2 and 4 worker processes | Jeremy | 3 | `engine/benchmarks/LOAD_TEST.md` holds throughput and p95 door-close-to-screen latency per worker count, and ONNX against PyTorch latency | Open |
| 25 | Security and launch baseline (section 16) | Takeshi | 5 | Every "Do" row in section 16 checked | Open |
| 26 | Tag `semifinal-baseline` and start `CHANGELOG.md` | Jeremy | none | Tag on the last semifinal commit. Each merged PR adds one CHANGELOG line. | Open |
| 27 | Video clip source in the live flow (was Final Day task 1) | Jeremy | 3 | A simulated departure grabs from a clip with the 8 s settle rule, and the passenger view updates within 30 s | Open (Should) |
| 28 | Uncalibrated bus tier end to end (was Final Day task 2) | Jeremy + Takeshi | 2, 7, 8, 9 | A new bus model with only its TJ type shows a whole-bus level marked "estimate" on every client. Registry change only. | Open (Should) |
| 29 | Bus stop screen geometry and short-run timings | Stevan | none | Screen diagonal, mount height and waiting distance at 2 bus stops. Stopwatch times for Tosari to Bundaran HI, Kwitang to Senen, Grogol to Roxy. | Open |
| 30 | Public TJ cabin footage for the test set (rules in section 6) | Jeremy | none | 30 to 50 frames, each logged with its source URL, faces blurred, kept outside the public repo | Done 10 Dec: 31 frames, [TJ_FOOTAGE_LOG.md](TJ_FOOTAGE_LOG.md). Articulated frames at high load still missing. |
| 31 | All 31 BRT routes in the simulator (section 5.0): main trip per route and direction picked from GTFS, one simulated corridor per trip, arrivals merged per bus stop across routes, route number on every arrival | Jeremy (simulator, data) + Takeshi (API, clients) | 5 | Any BRT bus stop picked in the passenger view shows its next buses with route numbers. Corridor 1 still runs the engine flow. | Open. Route 1 from GTFS done 10 Dec on branch `jeremy/gtfs-route`. |

### 5.1.1 Priority

The plan has more items than 3 people can finish well in 8 days. A half-finished item scores nothing. A polished core flow is worth 30%.

| Priority | Items | Rule |
|---|---|---|
| Must | 1, 2, 3, 4, 5, 7, 8, 9, 10, 12, 13, 14 (local fallback first), 15, 17, 18, 20, 22, 23, 24, 25, 26, 29, 30, 31 | Finish before starting any "Should" |
| Should | 6 GTFS-RT feed, 19 web push, 27 video clip source, 28 uncalibrated tier | Start only when every Must works in a full rehearsal |
| Cut to the deck | 11 analytics page, PostgreSQL in Compose, camera health on the monitor, door counting demo, Flutter app | Describe as next steps with the design numbers |

### 5.2 Schedule (from 11 Dec)

8 to 10 Dec went into the repo, the model release and the working rules. The pocket book moved the deadline to 18 Dec 23:59 WIB, so the build runs 11 to 17 Dec and 18 Dec is kept for fixes and submission. If item 3 is not stable by the end of 13 Dec, Jeremy drops item 20, item 31 stays at corridor 1, and Takeshi drops item 18 to protect the core flow.

Deploy early: a skeleton deploy on 12 Dec finds hosting problems while there is time to fix them.

| Date | Jeremy (AI) | Takeshi (full-stack) | Stevan (PM) |
|---|---|---|---|
| Thu 10 Dec | Repo, release, guidelines (done). Plan update after the pocket book. TJ follow-up sent in the PPID thread. | Accept invite, review PR #1 | Review this plan. Download the slide logos. |
| Fri 11 Dec | Item 1: contract PR #12 ready for review. Item 2. Items 22 and 26. | Review #12 (item 1). Item 5. | Recruit test participants (4 or more women). Senen photos. |
| Sat 12 Dec | Item 3: engine in the live flow | Item 4. Item 14 skeleton deploy. Item 10 starts. | Passenger test script, display copy, icon test cards |
| Sun 13 Dec | Item 20. Item 31 simulator side. Item 30 footage search. | Item 10, item 7 | Update the deck outline in #26 for the pocket book rules |
| Mon 14 Dec | Item 24 ONNX export and load test. Item 12 test set and labels. | Item 8 sized by section 8.3, item 18 | Test sessions start on the passenger view and the bus stop screen |
| Tue 15 Dec | Item 12 results. Item 9 engine side. | Item 9, item 25 | Test sessions, change log, deck draft |
| Wed 16 Dec | Fixes from tests. Item 27 if every Must works. | Item 14 final deploy. Fixes from tests. Item 6 or 19 if every Must works. | README limits, progress section and contributions. Deck v2. |
| Thu 17 Dec | Full rehearsals, tag `demo-rc1`. Item 23. Freeze in the evening. | Full rehearsals, deploy check on a phone hotspot | Deck PDF, 1080p backup video |
| Fri 18 Dec | Fixes from rehearsal only. Tag `final-submitted`. | Same | Submit the three links by 21:00 WIB. Open each one in a private browser window. |
| Sat 19 Dec | Final Day in Bandung. Registration 07.30 WIB. Bring laptop, charger, hotspot, HDMI adapter. | Same | Same |

---

## 6. Validation plan (Validation and Impact, 10%)

Unseen layout test set, as Judge 1 asked. No frame here is used in training, and none is a near-duplicate of a training frame (leak check on 13 Dec, closest scene similarity 0.73):

| Slice | Source | Frames (heads) | Why |
|---|---|---|---|
| Standing area | [bus-head-detector](https://universe.roboflow.com/baiel-shakirov-s-workspace/bus-head-detector-20cf8) (Roboflow, CC BY 4.0), camera `hiv00400` | 36 (197) | Unseen layout, standing passengers |
| Door view | Same dataset, door cameras | 82 (182), 9 of them empty | Closest public angle to a TJ door camera |
| Bus aisle, fisheye | [Bus Head Detection](https://universe.roboflow.com/hihi159753/bus-head-detection-qlwge) (Roboflow, CC BY 4.0), real camera frames only | 21 (183) | Unseen layout, low light |
| TJ cabin CCTV | Neutral TV news clips of TJ cabin cameras, faces blurred. So far 1 clip (`nHsBe3Q0mNk`) | 6 so far (heads to label) | Real TJ camera angle |
| TJ eye level | Our clear frames from passenger, bus fan and ride vlog videos: 40 from clips 1 to 9 and 47 from clips 13 to 18 (`docs/TJ_FOOTAGE_LOG.md`) | 87 | TJ cabins at every level. Level labels and kappa come from this slice |
| Empty bus | The 9 empty door view frames and the empty frames among the TJ eye level frames | about 20 | False heads |
| Blocked aisle | Frames where front passengers hide the rear, picked from the slices above | 20 | Far-aisle misses |
| TJ footage, if it arrives | Clips from PPID | any | Real target |

The slices live in `engine/data/unseen/<slice>/` and are built by `benchmarks/import_roboflow.py`. PHD (carriage CCTV) was dropped on 12 Dec: its download needs a Baidu account, and a Baidu account needs a Chinese phone number. Bus Passenger Detection (seat-facing, person boxes) was dropped too: it has no downloadable version.

The TJ cabin CCTV slice is small. Almost every TJ cabin CCTV clip on the news shows an incident, and incident clips are out (rules below). Its 6 frames come from one clip and one camera, and frames from one clip are close copies of each other. We report it per head, with the frame, head and clip counts next to the number, as a direction only. Each extra neutral clip adds a camera view, so more clips (#24) help more than more frames from the same clip.

Training data for the bus model. These come from other buses and other cameras than the test slices:

| Source | Images | View | Use |
|---|---|---|---|
| XiamenBus | 886 | Ceiling cameras, one bus fleet | Train and val |
| [Bus Seat Detection Head Only](https://universe.roboflow.com/mono-0ijem/bus-seat-detection-head-only-ksk2u) (version 5, no augmentation) | 1,174 | Ceiling camera down the aisle, several buses | Train and val |
| [PassengerHead](https://universe.roboflow.com/traffic-light-lhgbt/passengerhead) | 1,879 | Top-down at a door | Train and val |
| [bus-counter](https://universe.roboflow.com/eskenders-workspace/bus-counter-bne6l) | 2,298 | Overhead inside a bus, front, middle and rear cameras | Train and val |
| Synthetic renders from Bus Head Detection (`Screenshot_*`) | 311 | Rendered cabin | Train only |
| [TJ bus stop CCTV](https://universe.roboflow.com/achmad-dzidan-bth73/head-0nbge) (Roboflow, CC BY 4.0) | 1,000 | One platform camera at a TJ bus stop, day and night | Train only |

All are CC BY 4.0 with head boxes. Roboflow augmented copies are cut to one per source frame. The TJ bus stop set is train only, since it is one camera and any val frame would be a neighbour of a training frame. For the same reason it is never a test slice. Its camera sits on a bus stop platform and every TJ test slice sits inside a bus, so the TJ cabin slices still measure an unseen camera.

A retrained model replaces the champion only if it beats it on the test slices above and does not get worse on the XiamenBus test.

Metrics: level accuracy (4 steps), within-one-level rate, count error, false heads per empty frame, recall in the top quarter of the frame. Labels by two team members with agreement (kappa), using `benchmarks/eval_levels.py`.

Report rule: show each slice as its own row. Never merge them into one flattering number. Present XiamenBus numbers only with their caveat (its test shares cameras with its training set).

Rules for TJ footage (item 30):
- Footage we collect ourselves (news clips, passenger and bus fan videos, the TJ eye level frames, PPID clips) is evaluation only. Never train on it.
- A public dataset with an open licence may be used for training, even when it shows TJ scenes. Name the source and licence, and keep the frames out of `lega-stack2026`. The TJ bus stop CCTV set above is the only one so far. A third party uploaded it, so TJ never released it themselves.
- Use news segments and official TJ uploads with neutral cabin scenes only. Skip incident and harassment clips (theft, crashes, harassment), because they show victims who never agreed to this use. Blurring does not change that.
- Label on clear frames (changed 16 Dec). The engine sees clear frames in production, and blur cuts what the champion finds from 47% to 26% of visible heads, so a blurred test understates it. Clear frames stay on a local disk outside every repo, go to nobody outside the team and are deleted after the Final. Record each frame's SHA-256 in `docs/tj_clear_frames.sha256`. Keep the blurred set for the champion's blurred baseline and for anything shown outside the team, including the deck and the video.
- Log the source URL and timestamp of each frame.
- An empty-bus frame we take ourselves at a terminus, with no passenger in view, is also fine and helps the calibration demo.

---

## 7. Passenger test (closes Judge 2's gap)

- 8 or more regular TJ passengers, 4 or more women, at least 1 passenger who needs space (older, with a child, with luggage).
- Task: "Your bus stop is Tosari. You want a seat in the women's area. Which bus do you take?" on the passenger view and on the bus stop screen.
- Measure: task success, time to decide, the level each person reads from the screen, and one open question.
- Distance test for the bus stop screen: show it on a TV at the viewing distance measured in item 29. Each participant gets 3 seconds per row to answer "which bus has seats in the women's area?"
- Icon comprehension, in the style of ISO 9186-1: show each level and area icon alone, without its word, and ask what it means. Treat about two in three correct as the minimum, and redesign any icon below it.
- Log every change made from the test in the README.
- Report as a small usability test. It does not replace a survey.

---

## 8. Design system (shared by the three clients)

Start from what exists: `web/style.css` level colours, the semifinal mockups, the 4-step level bar as signature. Following TJ's visual language (section 2), all clients use PT Sans as the semifinal mockups do.

### 8.1 Tokens (`web/tokens.css`)

| Group | Tokens | Rule |
|---|---|---|
| Level | `--level-seats`, `--level-standing`, `--level-crowded`, `--level-full`, `--level-nodata` | Each level also has a word and a bar count (1 to 4). Colour never carries meaning alone. |
| Level on dark and light | `--level-*-fg` text pairs | 4.5:1 contrast for text, 3:1 for icons. Bus stop screen text aims for 7:1 because of daylight glare. Fixes the current amber 1.9:1 and green 2.97:1 failures. |
| Area | `--area-women`, `--area-mixed` | Pink block and the word "Wanita" for the women's area, as TJ marks it. Pictogram shapes never carry meaning alone, because they blur at distance. |
| Surface | `--surface-screen` (navy, bus stop), `--surface-app` (light), `--surface-ops` (light, dense) | One theme per client |
| Type | `--font-ui: "PT Sans"`, phone scale 12 / 14 / 16 / 20 / 28 / 40 / 64 | Passenger view and monitor use the phone scale. The bus stop screen has its own scale from section 8.3. |
| Space | 4 px base: 4, 8, 12, 16, 24, 32, 48 | |
| Radius, shadow, motion | `--radius-sm/md/lg`, 2 elevations, 150 ms and 250 ms | Respect `prefers-reduced-motion` |

### 8.2 Components (`web/components/`, plain web components, no build step)

| Component | Used in | Variants and states |
|---|---|---|
| `lega-level` | all | seats, standing, crowded, full, no data. States: fresh, stale (older than 5 min, greyed with time), low confidence (dashed outline + "estimate") |
| `lega-bus-glyph` | all | single, articulated (per carriage), women-only bus (one level) |
| `lega-area-badge` | all | women, mixed |
| `lega-route-badge` | all | route number in its line colour (2A takes the colour of line 2) |
| `lega-measured-at` | all | "Measured at Karet, 1 min ago" |
| `lega-arrival-row` | passenger view, bus stop screen | compact (phone), large (screen) |
| `lega-feedback` | passenger view | idle, sent, error. Yes or no only. |
| `lega-sim-banner` | all | always shown on simulated data |
| `lega-camera-health` | operator monitor | ok, stale, blocked, uncalibrated (tier shown as text) |
| `lega-crowding` | integration demo | wraps `lega-arrival-row` for a third-party page, reads the public API |

Accessibility rules: level updates announce through `aria-live="polite"` on the passenger view only (the bus stop screen updates silently). Every interactive element is reachable by keyboard. Touch targets 44 px or more. Indonesian labels on the bus stop screen, Indonesian and English on the passenger view.

### 8.3 Bus stop screen sized for distance

The screen hangs above the boarding door on a TV bracket, and passengers read it from several metres away. Sign makers use a rule of thumb of 1 inch of character height per 10 ft of viewing distance, so height is about distance / 120.

| Viewing distance | Character height | 43" 1080p screen | 55" 1080p screen |
|---|---|---|---|
| 3 m | 25 mm | about 50 px | about 39 px |
| 6 m | 50 mm | about 100 px | about 79 px |
| 9 m | 75 mm | about 150 px | about 118 px |

A 43" 16:9 panel is 535 mm tall, so one pixel at 1080p is 0.50 mm. A 55" panel is 685 mm tall, 0.63 mm per pixel.

The semifinal mockup `halte_screen_lega.png` uses about 18 px for the area badges and about 27 px for the level word at 1080p. On a 43" screen those read from 1 to 2 m only.

Rules:
- Item 29 was cut on 11 Dec, so there is no measured distance. Design for 6 m on a 43" screen: level words and area labels at 100 px or more.
- Show 3 buses, not 5. The level per area is the largest element in each row. Last bus stop and bus number get smaller or move to a second line.
- Use cues that survive distance: the filled-bar count (1 to 4), large words, and the pink block for the women's area. The window details of the bus glyph and the single and paired pictograms disappear at distance, so they never carry meaning alone.
- Text contrast 7:1 or higher.
- Check with the distance test and the icon comprehension test in section 7.

Update 16 Dec: the bus stop screen follows the concept C mockup (`halte_screen_lega.png` in the semifinal figures) in place of the three bus layout above. It shows five buses in the real Transjakarta table: Rute, Arah with a bus drawn in the level of each area and a chip per area, Halte Terakhir, No Bus and Estimasi. Passengers already know that table. The sizes are the mockup's, scaled to the window: about 26 px for the level word and 20 px for the chips at 1080p, readable from about 1 to 2 m. The 100 px rule and the 7:1 text rule above are not met. Every colour pair still passes 4.5:1, which `tests/test_tokens.py` checks.

Update 17 Dec: the team has no TV at the viewing distance, so the distance check uses the same visual angle on a laptop. A 43" screen seen from 6 m spans 9.1 degrees. A 15.6" laptop (345 mm wide) spans the same angle from 2.2 m, and a 24" monitor from 3.3 m. Open `halte.html` full screen at 1920 by 1080, step back to that distance and read the level words and bus numbers. Any TV or classroom projector at hand is a bonus. Record the result with a photo on #35.

---

## 9. Development Progress evidence (10%)

Final Day has no build session. This criterion scores substantive, traceable progress from the semifinal version to the 18 Dec submission. Judges should be able to follow it without asking us.

| Evidence | Where | Owner |
|---|---|---|
| Tag `semifinal-baseline` on the last semifinal commit | `lega-stack2026` | Jeremy (item 26) |
| One issue per work item, closed by its pull request with `Closes #n` | `lega-stack2026` issues | All |
| `CHANGELOG.md`, one line per merged pull request | Repo root | Author of each PR |
| Tags `demo-rcN` after each full rehearsal, `final-submitted` at submission | `lega-stack2026` | Jeremy |
| README section "Progress since the semifinal": what changed, why, which judge note it answers, with links to the PRs | README | Stevan (item 15) |
| Before and after numbers: unseen layout test, ONNX latency, load test, changes from the passenger test | Deck slide "Development Progress & Next Steps" | Stevan with Jeremy |

The former Final Day tasks are now items 27 (video clip source), 28 (uncalibrated tier) and 19 (web push).

---

## 10. Production standards for this code

Applied to all new code in `lega-stack2026`. The day-to-day rules (branches, commits, comments, lean code) are in its `CONTRIBUTING.md` and `AGENTS.md`.
- Pydantic v2 models at every boundary. Configuration from environment variables, documented in the README.
- No bare `except`, no swallowed errors. Timeouts on every frame grab.
- Structured logs with a reading ID. No frame data and no personal data in logs.
- Tests for every change in behaviour. One end-to-end test for the core flow. A contract test for the GTFS-RT feed if item 6 lands.
- Ruff lint and format, CI on every pull request.
- Comments only for reasons the code cannot show. Short docstrings only where the name and types leave behaviour unclear.
- No emojis in code, logs or docs.

---

## 11. Open questions for the team

1. Frontend: stay with plain HTML and web components (no build step, simplest fallback) or move to a framework? This plan assumes plain web components. Takeshi decides by 11 Dec. Flutter only under the conditions in section 2.2.
2. Public demo host: answered 11 Dec on #20. One AWS EC2 `t3.small` in Jakarta runs the app and the simulator, with Fly as the fallback. It is the demo host. Production runs on TJ's own servers (section 3.9).
3. Committee: the pocket book answers how judges get the repo (links through the STACK website by 18 Dec 23:59 WIB). Still open: the submission page and the pitching order. Stevan watches the committee channel.

Answered since 8 Dec: Jeremy handles all correspondence with Transjakarta. The judges' repo will be public before submission (section 15).

---

## 12. What stays private

Since 10 Dec the team works in this repo only. The earlier private repo `jeremysean/lega` is archived and read-only. It keeps material that must not become public:

| Material | Why it stays private |
|---|---|
| Letters and emails with Transjakarta (PPID request and replies) | Correspondence with a third party. The facts we use from TJ's written answer (capacity per bus type, privacy rules) are cited in this repo. |
| Raw passenger survey responses | Respondents' answers. Only aggregate results are used. |
| Bus stop photos and TJ cabin footage frames | They can show people. Footage frames are kept outside every repo (section 6). |
| Proposal sources and semifinal handover notes | Earlier rounds. The submitted proposal went to the committee. |

The committee may ask the team to show the archived repo.

---

## 13. Repository

Everything lives in `jeremysean/lega-stack2026`: code, CI, working rules, this plan, ADRs (`docs/adr/`) and research notes (`docs/`). It is private now and public before submission (section 15). Engine data and weights stay git-ignored in `engine/`. Weights are published as GitHub Releases `engine-vX.Y.Z`. The deck lives in Canva or Google Drive, and its link goes in the submission.

| Work | How |
|---|---|
| Code, tests, CI | Issue, then branch `<name>/<task>` off `main`, then a pull request with `Closes #n`. CI passes, then the author merges. The other developer reviews contract, demo flow and cross-area changes (CONTRIBUTING.md). |
| Docs: README, CHANGELOG, THIRD_PARTY, this plan, benchmark results | Same pull request flow as code |
| Non-code tasks (photos, tests with passengers, deck) | An issue each, closed with a comment that records the result |

- History is real. App commits start 24 Nov, the engine's first commit is 8 Dec, and the docs in `docs/` were added on 10 Dec. No backdated commits. The README says how the repo was built.
- No staging branch. `main` must always run the demo, CI guards it, and the demo laptop runs a tag.

---

## 14. GitHub workflow and setup

Set up on 10 Dec (item 22). The 10 issues of the private repo moved here on 10 Dec as #20 to #29. Takeshi's 12 issues were created on 10 Dec as #31 to #42.

### 14.1 What we use

| Feature | Use | Why |
|---|---|---|
| Issues | One per open work item, with an owner | Each pull request closes its issue with `Closes #n`, so progress is traceable for Development Progress |
| Project board | [Lega Final build](https://github.com/users/jeremysean/projects/2), private, linked to this repo | One view of who does what. Status: Todo, In progress, In review, Done. Field: Due. The issue assignees are the owners. |
| Labels | `engine`, `api`, `web`, `validation`, `docs`, `judge-feedback`, `must`, `should`, `bug`. Other GitHub defaults removed. | `judge-feedback` marks the items that answer the semifinal judges. `must` and `should` follow section 5.1.1. |
| Releases | `engine-vX.Y.Z` for each model the demo uses | `engine-v0.1.0` exists (semifinal champion). A retrained model gets the next version. |
| Tags | `semifinal-baseline` on the last semifinal commit, `demo-rcN` after each full rehearsal, `final-submitted` at submission | The demo laptop runs the last `demo-rc` tag. The tags make progress traceable for Development Progress. Before each rehearsal and before tagging, `python -m lega.demo_check` must print ALL PASS against the running app. |
| Actions | CI on every pull request | Added in PR #1 |
| Branch protection on `main` | Ruleset "Protect main", turned on when the repo goes public (a private repo on the free plan cannot enforce it): no deletion, no force push, changes only through a pull request, CI check `check` must pass. Approvals required: 0 (decided 12 Dec). | Authors merge their own PR once CI passes, as CONTRIBUTING.md says. Review is asked for when a PR touches the other developer's code, the demo flow or `lega/models.py`. Nobody bypasses the ruleset, the repo owner included. |

Not used: milestones (the board shows progress), wiki (paid for private repos, and docs belong in the repo), Discussions, Pages, a staging branch.

### 14.2 Issues

Every task is an issue here. Issues become public with the repo, so they hold task titles, owners and pass tests only. Private material stays out (section 12).

Created on 10 Dec (#11 added the same day for item 31):

| Issue | Title | Owner | Item | Due |
|---|---|---|---|---|
| #2 | Define shared data contract and TJ capacity levels | Jeremy (Takeshi confirms fields) | 1 | 11 Dec |
| #3 | Seed bus registry with TJ bus types and three layouts | Jeremy | 2 | 11 Dec |
| #4 | Run the engine in the live flow on stand-in frames | Jeremy | 3 | 13 Dec |
| #5 | Add arrival snapshot to the capture worker | Jeremy | 20 | 13 Dec |
| #6 | Test the detector on unseen camera views and empty buses | Jeremy | 12 | 15 Dec |
| #7 | ONNX export and load test | Jeremy | 24 | 14 Dec |
| #8 | Tag the semifinal baseline and start CHANGELOG | Jeremy | 26 | 11 Dec |
| #9 | Video clip source in the live flow (Should) | Jeremy | 27 | 16 Dec |
| #10 | README for submission | Stevan | 15 | 16 Dec |
| #11 | Run all BRT routes from GTFS in the simulator | Jeremy, Takeshi | 31 | 13 Dec |
| #20 | Review Final build plan and SWE issues | Takeshi, Stevan | 22 | 11 Dec |
| #21 | Send TJ follow-up on sample frames | Jeremy | section 4 | 11 Dec |
| #22 | Senen Toyota Rangga photos for the pitch | Jeremy | section 2.1 | 12 Dec |
| #23 | Measure bus stop screen geometry and time short runs | Stevan | 29 | Cut 11 Dec |
| #24 | Collect public TJ cabin footage for the test set | Jeremy | 30 | 13 Dec (done 10 Dec) |
| #25 | Passenger test with at least 4 women | Stevan | 13 | 15 Dec |
| #26 | Deck PDF and 1080p backup video | Stevan | 17 | 17 Dec |
| #27 | Full demo rehearsals and demo-rc tags | All | section 5.2 | 17 Dec |
| #28 | Make lega-stack2026 public | Jeremy | 23 | 17 Dec |
| #29 | Watch for the submission page and pitching order | Stevan | section 11 | 18 Dec |
| #31 | Persist readings in SQLite | Takeshi | 4 | 12 Dec |
| #32 | API v1 with typed models and tests | Takeshi | 5 | 12 Dec |
| #33 | Design tokens and shared components | Takeshi | 10 | 13 Dec |
| #34 | Passenger view | Takeshi | 7 | 13 Dec |
| #35 | Bus stop screen sized for viewing distance | Takeshi | 8 | 14 Dec |
| #36 | Pinned route page | Takeshi | 18 | 14 Dec |
| #37 | Operator monitor | Takeshi, Jeremy | 9 | 15 Dec |
| #38 | Security and launch baseline | Takeshi | 25 | 15 Dec |
| #39 | Public demo deployment and local fallback | Takeshi | 14 | 16 Dec |
| #40 | GTFS-Realtime feed (Should) | Takeshi | 6 | 16 Dec |
| #41 | Web push for a pinned route (Should) | Takeshi | 19 | 16 Dec |
| #42 | Uncalibrated bus tier end to end (Should) | Jeremy, Takeshi | 28 | 16 Dec |

### 14.3 Working rhythm (async)

- No fixed meetings. Questions, decisions and blockers go in issue and pull request comments, so they stay traceable.
- Move your card on the board when you start, open a pull request, or finish.
- Each developer merges to `main` at least once a day through a pull request with CI passing.
- Stevan pulls `main` daily, tests the flow on a phone and files issues for what breaks.
- Changes to `lega/models.py` need both developers' approval.

---

## 15. Before the repo goes public

`lega-stack2026` is private now. Jeremy makes it public by 17 Dec (item 23), so the link opens for anyone during judging. Checklist first:

| Check | Why | Action |
|---|---|---|
| Model weights on a public release | `lega_bus_best.pt` inherits AGPL-3.0 and CC BY-NC 4.0, and XiamenBus states no imagery licence. A public release redistributes it to anyone. | Decide before publishing: keep `engine-v0.1.0` public with the research-only notice, or delete the asset and give judges the file another way |
| Code licence | Without a licence file, a public repo is "all rights reserved", and `engine/README.md` still says "keep the repo private" | Add a `LICENSE` (AGPL-3.0 matches Ultralytics) and update the engine README |
| Commit history | Old commit messages name the proposal and PPID. They hold no content. | Accept as is, or reword messages with `git filter-repo` while keeping dates and authors |
| Secrets | Anything committed by mistake becomes public | Run `gitleaks detect` over the full history |
| Images | No faces, no TJ logo, no screenshots with a member's name | Check every image file in the repo |
| Issues and pull requests | They become public with the repo | Keep private material out (section 12) |
| README | Says the private repos can be shown on request | Keep the line. It stays true. |
| Branch protection | Public repos get more drive-by traffic | Turn on the `main` ruleset right after the flip: pull requests only, CI must pass, no force push or deletion, 0 required approvals (section 14.1). |

---

## 16. Launch checklist for the public demo

From a common launch checklist for web apps, sorted for Lega. Item 25 covers every "Do" row.

| Check | Decision | How |
|---|---|---|
| HTTPS | Do | The host gives HTTPS. PWA install, geolocation, service worker and web push all need it. |
| No secrets in the frontend | Do | The VAPID private key and the operator token stay on the server. `gitleaks` over the full history (section 15). |
| Favicon, PWA manifest icons, meta title and description, social preview image | Do | One set for the passenger view |
| Colour contrast, image alt text, mobile layout | Do | Section 8 rules. Lighthouse accessibility 90 or higher. |
| Page load speed | Do | Pinned page under 50 KB. Lighthouse performance check on a throttled phone profile. |
| Custom 404 page, broken link check | Do | |
| One clear call to action | Do | The passenger view opens on "Pick your bus stop" |
| CORS, security headers, operator token | Do (missing from the common list) | Section 3.10 |
| Form validation | Adapt | Pydantic on the feedback endpoint. Feedback is yes or no only. |
| Spam protection | Adapt | Rate limits per IP on the feedback POST and SSE connects |
| Privacy policy | Adapt | One short page: no account, no location stored, no images kept, use limited to crowding information (TJ written answer, point 4) |
| Analytics | Adapt | None in the prototype. If added later, a cookieless counter only. |
| Robots and sitemap | Adapt | `noindex` on the operator monitor. No sitemap. |
| Image compression | Adapt | SVG for icons and bus glyphs. Compress the few photos. |
| Terms and conditions | Skip | One footer line: prototype on simulated data |
| Cookie consent banner | Skip | Lega sets no cookies and no trackers. The privacy page says so. |
