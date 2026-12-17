# ADR-002: A small design system and a self-contained repo for the MVP

**Status:** Proposed
**Date:** 24 Nov 2026
**Deciders:** Stevan Pohan (leader), Jeremy Sean, Takeshi Henderson

## Context

We asked whether the MVP (`lega/`) has a proper design system and a proper repo. We reviewed the code on 24 Nov 2026, after the engine moved to `lega-engine/`.

**What exists**

| Area | State |
|---|---|
| Code | `lega/api.py` (99 lines, FastAPI + SSE), `lega/sim.py` (230 lines), `data/route1.json`, `tests/test_sim.py` (4 tests) |
| UI | `web/halte.html` (103 lines), `web/dashboard.html` (45 lines), one `web/style.css` (69 lines), no build step |
| Tokens | 11 CSS variables: navy, ink, muted, four level colours, women, door, badge |
| Level semantics | Text + icon meter + colour, from the Moovit/TfL and NS references (proposal §4.2) |

**What we found**

*Design system*
1. **Level definitions live in four places.** `sim.py` holds `LEVELS` and `GTFS_RT`, `halte.html` holds `LEVEL` (English and Bahasa labels, bar count, class), `dashboard.html` holds `CLS`, and `lega-engine` holds its own `LEVELS`. Renaming a level or adding a fifth means four edits, and nothing checks that they match.
2. **Tokens cover colour only, and partially.** The stylesheet hard-codes nine more colours (`#fff2a8`, `#8a93a6`, `#3a4560`, `#5b6475`, `#e1e4ea`, `#f7f8fa` and others). It has no type scale or spacing scale: font sizes run 11, 13, 14, 16, 24, 26, 28, 30, 34 and 38 px.
3. **Contrast on the bus stop screen passes WCAG AA.** Level words on navy measure 4.4–8.5:1 (bold 28 px counts as large text, so 3:1 suffices), muted text 7.0:1, the freshness stamp 5.6:1.
4. **The dashboard fails for colour-blind operators.** Bus dots carry the level by colour alone. The amber dot on the light background measures 1.9:1 and the green 2.97:1, both under the 3:1 minimum for graphics. The bus stop screen avoids this because it pairs colour with a word and a bar count.
5. **`aria-live="polite"` on the bus stop rows** makes a screen reader re-read every row each 2 s push.
6. **The rider's mobile view does not exist.** The proposal's ✓ ✗ feedback prompt, which supplies free labels for the model, has nowhere to live.

*Repo*
7. **No API contract.** Endpoints return plain dicts. The ADR-001 claim that "the `arrivals` contract stays the same" when real data replaces the simulator has no schema or test behind it.
8. **No API tests.** `tests/` covers the simulator only; nobody exercises `/api/stops/{id}/arrivals`, the 404 path or the SSE stream.
9. **Import-time state.** `api.py` builds the corridor when Python imports the module, which makes clean tests and a second corridor awkward.
10. **Broken reference.** The README cites `docs/adr/ADR-001`, but `docs/` sits outside the repo, in `STACK/docs/`. Once pushed, the link points nowhere, and the HANDOVER and ADRs stay off GitHub.
11. **No packaging or CI.** `requirements.txt` only, and the app runs only from its own folder.
12. **Pages build HTML with `innerHTML` from API data.** The data comes from our config today, so the risk is low. Once TJ data flows in (stop names, bus IDs), this becomes an injection path.

**Forces:** the proposal is due 30 Nov and the Final Day build session is 16 Dec. Three people, one of them on the engine. The video must show the bus stop screen and dashboard. Judges score Solution Design (25%) and Technical Feasibility (20%).

## Decision

Keep plain HTML, CSS and FastAPI (ADR-001), and add the minimum that makes the MVP consistent and testable:

1. **One level spec, served by the API.** Add `data/levels.json` (id, order, English, Bahasa, GTFS-RT status, colour token, bar count), have `sim.py` load it, add `GET /api/levels`, and let both pages render from it. A test in each repo checks the engine's `LEVELS` against this list.
2. **A token file and a one-page design spec.** Split `web/tokens.css` (colours, type scale of 6 steps, spacing scale of 5 steps, radii) from component CSS, replace the hard-coded colours, and write `docs/design.md`: tokens, the level component (word + meter + colour), the bus strip, freshness stamp, simulated-data banner and accessibility rules.
3. **Pydantic response models** for `/api/stops`, `/arrivals`, `/fleet` and `/levels`, so FastAPI publishes an OpenAPI schema that serves as the contract.
4. **API tests** with FastAPI's `TestClient`: shapes, the 404 path, `simulated: true` on every response, and one SSE event.
5. **Move `STACK/docs/adr/` and `HANDOVER.md` into `lega/docs/`.** Keep handbook PDFs and `.docx` templates out of git; they belong to the organisers.
6. **Fix the dashboard:** give each level a shape or a number inside the dot (1–4), and darken amber and green dot fills on the light background to reach 3:1.

## Options Considered

### Option A: Light design system on the current stack (chosen)

| Dimension | Assessment |
|---|---|
| Complexity | Low: 1 JSON file, 1 CSS file, ~4 models, ~6 tests |
| Cost | About one day of one person's time |
| Scalability | Enough for 3 screens; the level spec scales to the mobile view and GTFS-RT export |
| Team familiarity | High: same HTML/CSS/FastAPI |

**Pros:** removes the four-way level duplication; gives judges and the Final Day build a written contract; keeps no build step, so anyone can open the pages.
**Cons:** hand-written CSS stays hand-written; components remain string templates in JS.

### Option B: Adopt a frontend framework and component library (React + Tailwind or shadcn/ui)

| Dimension | Assessment |
|---|---|
| Complexity | Medium–high: Node toolchain, bundler, rewrite of both pages |
| Cost | 2–4 days, during proposal week |
| Scalability | Best for many screens and contributors |
| Team familiarity | Mixed |

**Pros:** real components, typed props, a ready accessibility baseline.
**Cons:** rewrites working pages days before the deadline; adds a build step to the demo; scores nothing by itself (Handbook p. 9: a tool "does not automatically earn additional points").

### Option C: Leave it as is

| Dimension | Assessment |
|---|---|
| Complexity | None |
| Cost | None now; paid later in drift |
| Scalability | Breaks at the first level change or the mobile view |
| Team familiarity | High |

**Pros:** zero time spent.
**Cons:** keeps findings 1, 4, 7, 8 and 10; the dashboard stays unreadable for colour-blind operators; the "same contract" claim in ADR-001 stays untested.

## Trade-off Analysis

The MVP's weak points sit in consistency and contracts, not in rendering technology. Option B spends days on rendering, which already works, and leaves the contract question open. Option A targets the duplicated level spec, the missing schema and the dashboard's colour-only encoding at a cost of about a day. We revisit Option B if the mobile rider view grows past two screens after Final Day.

## Consequences

- **Easier:** adding a level, a language or the mobile view; swapping the simulator for engine output (one schema to match); showing judges an OpenAPI page; onboarding teammates from `docs/design.md`.
- **Harder:** a level change now needs a schema update plus test updates in both repos, which is the point.
- **Revisit:** framework choice once the rider mobile view and ✓ ✗ feedback get built; `innerHTML` rendering before any TJ data reaches the pages.

## Action Items

1. [ ] `data/levels.json` + `GET /api/levels`; `sim.py`, `halte.html` and `dashboard.html` read from it
2. [ ] Contract test: engine `LEVELS` equals the app's level ids (in `lega-engine/tests`, against a copy of `levels.json`)
3. [ ] `web/tokens.css` with colour, type and spacing scales; remove hard-coded colours
4. [ ] `docs/design.md`: tokens, components, accessibility rules
5. [ ] Pydantic response models; check `/docs` (OpenAPI) renders
6. [ ] `tests/test_api.py` with `TestClient`
7. [ ] Dashboard: level number or shape in each dot; dot fills at ≥3:1 on the light background
8. [ ] Bus stop rows: replace row-level `aria-live` with one summary line announced on change
9. [x] Move `docs/adr/` and `HANDOVER.md` into `lega/docs/`; fix the README link (24 Nov; the proposal folders moved too)
10. [ ] Escape API strings before `innerHTML` (or build nodes with `textContent`) before TJ data arrives
11. [ ] Later: `pyproject.toml` and a GitHub Actions job running `pytest` in both repos
