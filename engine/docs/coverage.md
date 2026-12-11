# Camera coverage

How much of each zone the cabin cameras can count, before we have a single Transjakarta CCTV frame. The result is the expected share of passengers in a zone that the detector counts. It replaces the placeholder visibility factors in `data/registry.json`.

## Method

1. **Layout.** Each bus type is a top view of the passenger area in metres: zones, doors, seat strips along both walls and the cabin cameras. Files are in `engine/layouts/`.
2. **Camera mount.** Each camera has a position, a facing direction, a height, a downward tilt, a lens width and an image size.
3. **Projection.** Every 10 cm floor cell is projected into each camera that owns its zone. A seated head sits at 1.15 m, a standing head at 1.6 m, and a head is 0.22 m tall. The projection gives the head's size in pixels at the detector input, after the resize to `imgsz`.
4. **Detection chance.** A measured curve turns head size into the chance the detector finds that head. A cell's chance is the best chance among its cameras.
5. **Coverage.** A zone's coverage is the mean chance over its cells, with seats and standing floor also reported apart.
6. **Sensitivity.** Height, tilt, lens width and camera position each move one at a time across a plausible range.

The recall curve already includes occlusion. It is measured on real, often crowded bus frames where seat backs, poles and other passengers hide heads, so the model does not add a separate occlusion term.

## Inputs and where they come from

| Input | Value | Source | Grade |
|---|---|---|---|
| Cameras per bus type and where they sit | Older single: 1 at the front looking back. New single: front looking back, rear looking forward, 4 door cameras. Older articulated: 1 at the front of each carriage looking back | Team on-site check, 26 Nov 2026 (semifinal Figure 2) | A, positions approximate |
| Women's area | Front of the bus. On the articulated bus, from the driver to door 2 | Same check, TJ public data | A |
| Bus length | 12 m single, 18 m articulated | TJ bus types | A |
| Door and zone positions | Scaled from Figure 2 | Our own drawing | B |
| Detection by head size | 69% at 24 to 28 px, 86% at 32 to 40 px, 94% at 40 to 50 px, 98% from 50 px | Champion on 222 XiamenBus test frames, `benchmarks/results/2026-12-11_recall_by_size_xiamenbus_test.json` | A for 24 px and up |
| Below 24 px | Falls to zero at 8 px | Assumption. XiamenBus has no smaller heads | C |
| Mount height, tilt, lens, image | 2.2 m, 30 degrees down, 100 degrees wide, 1280 x 720 | Assumption. Asked from Transjakarta (PPID request item A.2) | C, covered by the sensitivity run |

XiamenBus test boxes come from a head-size-by-position model fitted on detected heads (`training/make_xiamenbus_yolo.py`), not from hand-drawn boxes. The sizes are estimates, so the curve's x-axis carries that uncertainty too.

## Results

Expected share of passengers counted, at the current detector input of 640 px. "Range" is the lowest and highest value across the sensitivity sweep. "At 1280" runs the same detector at a 1280 px input.

| Layout | Zone | Coverage | Range | Never seen | At 1280 |
|---|---|---|---|---|---|
| Older single (1 camera) | Women | 0.64 | 0.48 to 0.77 | 27% | 0.72 |
| | Mixed | 0.16 | 0.08 to 0.29 | 29% | 0.54 |
| New single (2 cabin cameras) | Women | 0.64 | 0.48 to 0.77 | 27% | 0.72 |
| | Mixed front | 0.39 | 0.22 to 0.57 | 0% | 0.82 |
| | Mixed rear | 0.52 | 0.39 to 0.63 | 4% | 0.83 |
| Older articulated (2 cameras) | Women | 0.42 | 0.31 to 0.52 | 10% | 0.73 |
| | Mixed front | 0.03 | 0.00 to 0.15 | 9% | 0.41 |
| | Mixed rear | 0.36 | 0.26 to 0.46 | 12% | 0.67 |

Full numbers: `benchmarks/results/2026-12-11_coverage.json`. Top-view maps: `docs/coverage/*.png` (dark blue is counted almost always, pale is rarely counted, red is outside every camera's view).

## What it means

- **Far heads are the gap.** On a 720p image shrunk to 640 px, a head 4 m from the camera is about 15 px tall and one 7 m away about 8 px. Both are below the measured range, which starts at 24 px.
- **Running the detector at 1280 px is the cheapest fix.** It raises every zone, most of all the far ones. The cost is about 4 times the compute per frame, from 60 to 85 ms to roughly 250 to 350 ms on CPU, which still fits one reading per door-close event.
- **The cells right under each camera are never seen.** A tilted ceiling camera cannot see the floor below it. On the single buses that is the 27% of the women's area next to the driver.
- **The articulated joint is barely counted.** Only the front camera owns it, and it sits about 8 m away.
- **Coverage becomes the visibility factor per zone.** The engine divides the head count by it. The sensitivity range is the error band to report with each level.

## Seats fill first

Dividing the head count by coverage works while a zone is quiet. In a crowd the far floor is where most heads are missed, and that is also where the count matters most. Passengers sit before they stand, which gives a second estimate from the floor the camera sees well.

1. **Near cells.** A cell is near when the detector finds at least 85% of heads there (`NEAR_P`). Each zone gets its near seats, its near standing floor and the mean detection chance over those cells.
2. **Seats full.** Heads detected in the near cells are divided by that mean chance. If the result is more than the near seats, every seat in the zone is taken.
3. **Standing.** The heads left over after the near seats, divided by the near standing floor, give a standing density. That density times the zone's whole standing floor gives the standing passengers, blind cells included.
4. **Otherwise** the zone keeps the plain estimate: heads divided by coverage, seated first up to the seat count.

Each zone is decided alone. Standing in a mixed zone never marks the women's area full, and the reverse holds too.

In the engine, a camera profile turns the rule on with a `coverage` block: the layout file, the recall curve and `x_offset_m`, the distance from the bus front to the start of the profile's floor. `estimate` then reports passengers, seated, standing, capacity, load factor and `seats_full` per zone and per group. A group's seats are full only when every zone in it is full. The plain estimate also marks seats full once it reaches the seat count.

**Seats and capacity.** Each layout names its TJ bus type with the seats, hand grips and capacity from the TJ written answer (PPID, point 5). A zone gets the share of seats that matches its share of the seat strips, and the share of hand grips and standing places that matches its share of the standing floor. The zone shares add up to the TJ numbers for the whole bus.

**Levels.** A zone or group uses the same rule as `data/levels.json`, applied to its share of the bus:

| Level | Passengers |
|---|---|
| `SEATS_AVAILABLE` | below the seats, and the seats are not marked full |
| `STANDING` | below the seats plus half the hand grips |
| `CROWDED` | below the capacity |
| `FULL` | at the capacity or above |

The cutoff at half the hand grips is our own choice. TJ gave no figure for it. Profiles without a `coverage` block keep the placeholder thresholds in persons per m².

**Smoothing.** `estimate_burst` takes several frame sets from the same stop, a second or so apart. It reports the median per zone and marks seats full only when more than half of the frames say so. One or two heads drifting in and out of the near cells then cannot flip a zone. Smoothing across stops would blur real boarding and alighting, so the engine does not do it.

| Layout (TJ type) | Zone | Seats | Hand grips | Capacity | Near seats | Near standing floor |
|---|---|---|---|---|---|---|
| Older single (SB) | Women | 6.5 | 8.4 | 14.8 | 2.4 | 1.0 m² |
| | Mixed | 22.5 | 27.6 | 50.2 | 0 | 0 |
| New single (SB) | Women | 6.3 | 8.5 | 14.8 | 2.7 | 1.0 m² |
| | Mixed front | 8.0 | 9.7 | 17.7 | 0 | 0 |
| | Mixed rear | 14.7 | 17.7 | 32.4 | 2.7 | 1.0 m² |
| Older articulated (AB) | Women | 16.7 | 30.8 | 47.5 | 2.3 | 1.0 m² |
| | Mixed front | 3.4 | 7.4 | 10.8 | 0 | 0 |
| | Mixed rear | 19.9 | 36.8 | 56.6 | 2.3 | 1.3 m² |

Limits of the rule:

- **The near area is small.** About 2.5 seats and 1 m² of floor per camera, so one or two heads move the result. A burst of 3 to 5 frames per stop is the guard.
- **Zones with no near cells cannot use it.** The mixed zone of the older single bus and the mixed front zones of the other two layouts sit too far from any camera. They stay on the plain estimate and its wide error band.
- **Passengers do not always sit first.** Short trips, bags on seats and passengers waiting by the door break the assumption. The passenger test (#25) and real TJ frames can check how often.
- **Seats are spread evenly along the strips.** The real seat plan per bus type would place them exactly.
- **Head positions come from the head-plane mapping.** A seated head and a standing head at the same image point land on different floor cells, so calibration error moves heads between seat and standing cells.

## Limits and next steps

- Mount height, tilt and lens are assumed. One real empty-bus frame per layout fixes them, and the same frame calibrates the engine's head-plane points.
- The curve is measured on a 352 x 288 camera upscaled to 640. A 1280 input on a 720p camera is outside that setting. The XiamenBus sizes it relies on are estimates.
- Coverage treats all passengers alike. In a crush, standing passengers hide more of the seated ones than the XiamenBus frames show, so coverage at FULL is likely lower than in the table.
- Reproduce: `python benchmarks/recall_by_size.py ...` then `python benchmarks/coverage_map.py ...` (usage in each script).
