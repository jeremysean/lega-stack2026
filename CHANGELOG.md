# Changelog

Changes since the semifinal, one line per merged pull request. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

The starting point is the tag [`semifinal-baseline`](https://github.com/jeremysean/lega-stack2026/releases/tag/semifinal-baseline): the app as submitted for the semifinal on 30 Nov 2026, plus the semifinal engine under `engine/`. [Compare everything since then](https://github.com/jeremysean/lega-stack2026/compare/semifinal-baseline...main).

## [Unreleased]

- Operator monitor can switch from the schematic map to a street map: Leaflet with OpenStreetMap tiles, the same routes and buses on top. The schematic stays the default and the fallback ([#111](https://github.com/jeremysean/lega-stack2026/pull/111)).
- Bus stop screen has a Kepadatan column of its own, with the bus drawing, the level word and the area chips or the whole-bus estimate. The screen fits any window height ([#110](https://github.com/jeremysean/lega-stack2026/pull/110), [#112](https://github.com/jeremysean/lega-stack2026/pull/112)).
- Women and mixed area pictograms are head and shoulders silhouettes ([#111](https://github.com/jeremysean/lega-stack2026/pull/111)).
- Web push for a pinned route: one notification when the next bus is 2 stops away. Off unless `LEGA_VAPID_PRIVATE_KEY` is set (#41).
- GTFS-Realtime VehiclePositions feed at `/gtfs-rt/vehicle-positions.pb`, with occupancy per bus and per area (#40).

- Readings can be kept in SQLite: set `LEGA_DB` to a file path. A retried capture overwrites its row (#31).

### Changed

- A bus stop screen can open a named physical display from `data/screens.json`, for example `halte.html?screen=senen-monas`. Senen TOYOTA Rangga has two displays that cover two platforms each, `GET /api/screens` lists them, and the bus stop picker offers them first.

- README and landing page text describe the Kepadatan column, the street map toggle and the test counts of 18 Dec, and the README Final Day record points to `semifinal-baseline`.
- README screenshots are retaken from the current screens: the light bus stop screen, the Stop Details passenger view and the network operator monitor.
- Door groups read "Platform K-L-M" instead of "Pintu K-L-M" or "Doors K-L-M" on the bus stop screen, the passenger view and the pinned page.

### Added

- Skip link at the top of the operator monitor that jumps past the route list to the alert queue ([#108](https://github.com/jeremysean/lega-stack2026/issues/108)).
- Bus dots on the routes that are not selected on the operator monitor map fill by level, a quarter for Seats to whole for Full, so the level no longer rests on colour alone. Found in the UI review ([#87](https://github.com/jeremysean/lega-stack2026/issues/87)).
- Landing page at `/` ([#96](https://github.com/jeremysean/lega-stack2026/issues/96)): a hero with the Senen bus stop art, the four screens in device frames, an animated flow from the cabin camera to the level shown to passengers, and a map of the system. It replaces the redirect to the bus stop screen.
- New logo: a bus front with four rising bars in the windshield, in one blue and white. It replaces the icon, the favicon, the Apple touch icon and the social card, and the install manifests gain 192 and 512 px PNG icons.
- Bus glyph redrawn from the semifinal mockup: raked windshield, window band, doors, roof pod and wheel arches, one solid colour per area, and a bellows between the two carriages of an articulated bus.
- Route badges (`lega-route-badge`) take the line colour of the route on the bus stop screen, the passenger view and the operator monitor.
- Operator monitor shows every route at once: a route list with a strip of buses per route, a schematic network map from stop coordinates, an alert queue across routes and KPI tiles. `GET /api/network` (operator token) feeds it, and `GET /api/routes` now lists each route's stops.
- Passenger stop view and pinned page follow the semifinal Stop Details mockup (`fig4_app_screens.png`): a white header with a back button, one panel of bus rows with route and plate chips, the destination, arrival minutes with clock time, and a crowding row with the glyph, level word, bar count and a chip per area. Both pages share one `lega-bus-card` element. The pinned page stays under the 50 KB budget.
- Passenger view in the TJ app's light style: route filter chips at a bus stop, bus cards with the glyph and the level per area, a Routes tab, and a route view that lists every stop with the buses between them (`GET /api/routes/{trip}/stream`).
- Smaller PT Sans files (93 KB to 20 KB, hinting removed) and a test that keeps the pinned page under 50 KB as the proxy serves it.
- `CHANGELOG.md` and the `semifinal-baseline` tag.
- Docker image of the app and simulator, pushed to GitHub Container Registry on every merge to `main`.
- Pinned route page (`web/pin.html`): pick a bus stop by location, pin one route and direction, and reopen its next 3 buses from the home screen ([#68](https://github.com/jeremysean/lega-stack2026/pull/68)).
- Design tokens in `web/tokens.css` with PT Sans served from the app. Every screen colour now comes from a token, and a test checks the contrast of each pair.
- Security headers with a CSP on every response, CORS limited to listed origins, a per-IP limit on stream connects, and the 404 and privacy pages ([#73](https://github.com/jeremysean/lega-stack2026/pull/73)).
- Passenger view (`web/app.html`): pick a bus stop, see each direction's next buses with the level per area and the door group, open a bus for its load and "Was this right?", in Indonesian and English ([#74](https://github.com/jeremysean/lega-stack2026/pull/74)).
- Bus stop screen follows concept C, the semifinal mockup: a table of Rute, Arah, Halte Terakhir, No Bus and Estimasi, with a bus drawn in the level of each area and a chip per area, built from six shared web components ([#35](https://github.com/jeremysean/lega-stack2026/issues/35)).
- Bus stop pickers on the bus stop screen, the passenger view and the pinned page are search boxes: type part of a name to find one of the 527 platforms.
- Area levels follow each area's own seats and standing places from the bus layout, so the simulator and the engine give the same level for the same count. An SB women's area now has 15 places and shows STANDING from 7 women (it showed it from 9 on 20 places) ([#78](https://github.com/jeremysean/lega-stack2026/pull/78)).
- Uncalibrated buses (tier T2) show one level for the whole bus, marked as an estimate, on the bus stop screen, the passenger view and the operator monitor. The simulator now gives a T2 bus one level for all three fields, as the engine does, so a new bus model with only its type needs a registry change and nothing else ([#42](https://github.com/jeremysean/lega-stack2026/issues/42)).

### Merged pull requests

Every pull request merged since the baseline, by number.

- [#1](https://github.com/jeremysean/lega-stack2026/pull/1) docs: add contributing guide, agent rules and CI checks
- [#12](https://github.com/jeremysean/lega-stack2026/pull/12) feat(api): add shared data contract and TJ levels
- [#13](https://github.com/jeremysean/lega-stack2026/pull/13) feat(sim): build route 1 from TJ GTFS
- [#14](https://github.com/jeremysean/lega-stack2026/pull/14) feat(sim): run all 31 BRT routes from GTFS
- [#15](https://github.com/jeremysean/lega-stack2026/pull/15) docs: start CHANGELOG from the semifinal baseline
- [#16](https://github.com/jeremysean/lega-stack2026/pull/16) feat(sim): add frame bank of stand-in cabin frames
- [#17](https://github.com/jeremysean/lega-stack2026/pull/17) feat(sim): add bus registry with a type and tier per bus
- [#18](https://github.com/jeremysean/lega-stack2026/pull/18) feat(sim): run the engine on departures with a capture worker
- [#19](https://github.com/jeremysean/lega-stack2026/pull/19) docs: license the code under AGPL-3.0
- [#30](https://github.com/jeremysean/lega-stack2026/pull/30) docs: move the Final plan, ADRs and research notes into the repo
- [#43](https://github.com/jeremysean/lega-stack2026/pull/43) docs: add clip 6 frames to the footage log
- [#44](https://github.com/jeremysean/lega-stack2026/pull/44) docs: move the TJ follow-up to Jeremy and mark item 29 cut
- [#45](https://github.com/jeremysean/lega-stack2026/pull/45) feat(engine): add camera coverage, seats-first estimate and TJ zone levels
- [#46](https://github.com/jeremysean/lega-stack2026/pull/46) docs: add AWS demo host notes with deploy and teardown steps
- [#47](https://github.com/jeremysean/lega-stack2026/pull/47) docs: ground the FULL level in Transjakarta's minimum service standard
- [#50](https://github.com/jeremysean/lega-stack2026/pull/50) fix(sim): keep leftover tick time so LEGA_SPEED is exact
- [#51](https://github.com/jeremysean/lega-stack2026/pull/51) docs: update repo history note and trim TJ correspondence details
- [#52](https://github.com/jeremysean/lega-stack2026/pull/52) feat(sim): capture once when the doors open as well as after departure
- [#54](https://github.com/jeremysean/lega-stack2026/pull/54) feat(engine): add ONNX Runtime detector and a fleet-rate load test
- [#55](https://github.com/jeremysean/lega-stack2026/pull/55) feat(engine): score the detector per unseen camera-view slice
- [#56](https://github.com/jeremysean/lega-stack2026/pull/56) ci: check types with mypy and report test coverage
- [#57](https://github.com/jeremysean/lega-stack2026/pull/57) Fix review findings in the simulator loop, weights fetch, CLI and GTFS import
- [#58](https://github.com/jeremysean/lega-stack2026/pull/58) docs: note which Jakarta operators already show crowding
- [#59](https://github.com/jeremysean/lega-stack2026/pull/59) docs: drop the unconfirmed LRT in-car monitor note
- [#60](https://github.com/jeremysean/lega-stack2026/pull/60) feat(sim): weight generated route demand by TJ corridor passengers
- [#61](https://github.com/jeremysean/lega-stack2026/pull/61) feat(demo): add a pre-rehearsal check of the running app
- [#62](https://github.com/jeremysean/lega-stack2026/pull/62) docs: record branch protection with CI required and no approvals
- [#63](https://github.com/jeremysean/lega-stack2026/pull/63) build: add Docker image and push it to GHCR
- [#64](https://github.com/jeremysean/lega-stack2026/pull/64) docs: TJ cabin CCTV test slice and training rule for open-licence TJ data
- [#65](https://github.com/jeremysean/lega-stack2026/pull/65) docs: record the agreed demo host, database and production sizing
- [#66](https://github.com/jeremysean/lega-stack2026/pull/66) feat(engine): score unseen-camera slices from public head-box datasets
- [#67](https://github.com/jeremysean/lega-stack2026/pull/67) feat(training): public bus mix with TJ bus stop CCTV, bus v3 champion
- [#68](https://github.com/jeremysean/lega-stack2026/pull/68) feat(web): add pinned route page
- [#69](https://github.com/jeremysean/lega-stack2026/pull/69) feat(api): add operator token, access log, caching and sim epoch
- [#71](https://github.com/jeremysean/lega-stack2026/pull/71) feat(sim): run the head detector in the live flow for corridor 1
- [#72](https://github.com/jeremysean/lega-stack2026/pull/72) feat(web): operator monitor with fleet table and pipeline health
- [#73](https://github.com/jeremysean/lega-stack2026/pull/73) feat(api): add security headers, CORS, stream rate limit, 404 and privacy pages
- [#74](https://github.com/jeremysean/lega-stack2026/pull/74) feat(web): add the passenger view
- [#75](https://github.com/jeremysean/lega-stack2026/pull/75) feat(web): add design tokens for every screen colour
- [#76](https://github.com/jeremysean/lega-stack2026/pull/76) feat(web): rebuild the bus stop screen for a 1080p panel
- [#77](https://github.com/jeremysean/lega-stack2026/pull/77) feat(web): use a search box for the bus stop pickers
- [#78](https://github.com/jeremysean/lega-stack2026/pull/78) feat(sim): use seats per zone for the area level cutoffs
- [#79](https://github.com/jeremysean/lega-stack2026/pull/79) feat(web): follow concept C for the bus stop screen
- [#80](https://github.com/jeremysean/lega-stack2026/pull/80) feat(web): show an uncalibrated bus as a whole-bus estimate on every client
- [#81](https://github.com/jeremysean/lega-stack2026/pull/81) fix(web): restore the passenger view styles
- [#82](https://github.com/jeremysean/lega-stack2026/pull/82) docs: rewrite the README for the final build
- [#83](https://github.com/jeremysean/lega-stack2026/pull/83) perf(web): subset PT Sans to 20 KB and gzip text at the proxy
- [#84](https://github.com/jeremysean/lega-stack2026/pull/84) fix(web): mark the bus stop table area as the main landmark
- [#85](https://github.com/jeremysean/lega-stack2026/pull/85) docs: describe the live demo and the measured start-up time in the README
- [#86](https://github.com/jeremysean/lega-stack2026/pull/86) docs(deploy): describe auto-deploy and how to freeze it
- [#88](https://github.com/jeremysean/lega-stack2026/pull/88) docs: label the TJ test footage on clear frames
- [#90](https://github.com/jeremysean/lega-stack2026/pull/90) test(engine): score bus models on clear TJ frames, add merge script
- [#92](https://github.com/jeremysean/lega-stack2026/pull/92) feat(web): bus glyph, route badges, light passenger view and an all-routes operator monitor
- [#93](https://github.com/jeremysean/lega-stack2026/pull/93) feat(web): rebuild the stop view and pinned page to the Stop Details mockup
- [#94](https://github.com/jeremysean/lega-stack2026/pull/94) docs(evidence): add the Senen Toyota Rangga photos for the pitch
- [#95](https://github.com/jeremysean/lega-stack2026/pull/95) feat(web): new bus-front logo for the icon, touch icon and social card
- [#97](https://github.com/jeremysean/lega-stack2026/pull/97) feat(web): add the landing page at /
- [#98](https://github.com/jeremysean/lega-stack2026/pull/98) docs: retake the README screenshots from the current screens
- [#99](https://github.com/jeremysean/lega-stack2026/pull/99) feat(api): keep readings in sqlite when LEGA_DB is set
- [#100](https://github.com/jeremysean/lega-stack2026/pull/100) Add meta description to the bus stop screen
- [#101](https://github.com/jeremysean/lega-stack2026/pull/101) Stop the app footer shifting as the views load
- [#102](https://github.com/jeremysean/lega-stack2026/pull/102) Pin the bus stop ticker to the bottom so it stops shifting
- [#103](https://github.com/jeremysean/lega-stack2026/pull/103) feat(api): serve GTFS-Realtime vehicle positions with occupancy
- [#104](https://github.com/jeremysean/lega-stack2026/pull/104) feat(web): notify a pinned route when the next bus is 2 stops away
- [#105](https://github.com/jeremysean/lega-stack2026/pull/105) Reserve space so the pinned page buttons and monitor header stop shifting
- [#106](https://github.com/jeremysean/lega-stack2026/pull/106) Indonesian copy: no pronoun, Area khusus wanita, translated concept line
- [#107](https://github.com/jeremysean/lega-stack2026/pull/107) Add phone check screenshots from the 18 Dec UI review
- [#110](https://github.com/jeremysean/lega-stack2026/pull/110) Bus stop screen: fit the window, and add halte.html?far=1 for reading from 6 m
- [#111](https://github.com/jeremysean/lega-stack2026/pull/111) feat(web): redraw the women pictogram and add a street map to the monitor
- [#112](https://github.com/jeremysean/lega-stack2026/pull/112) feat(web): add a Kepadatan column and drop the far=1 screen
