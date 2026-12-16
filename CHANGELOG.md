# Changelog

Changes since the semifinal, one line per merged pull request. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

The starting point is the tag [`semifinal-baseline`](https://github.com/jeremysean/lega-stack2026/releases/tag/semifinal-baseline): the app as submitted for the semifinal on 30 Nov 2026, plus the semifinal engine under `engine/`. [Compare everything since then](https://github.com/jeremysean/lega-stack2026/compare/semifinal-baseline...main).

## [Unreleased]

### Added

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
