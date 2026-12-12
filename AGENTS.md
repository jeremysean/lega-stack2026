# Agent instructions

Rules for AI coding agents working in this repository. The team's full guide is [CONTRIBUTING.md](CONTRIBUTING.md). Follow it. The points below are where agents most often go wrong.

## Project

Lega shows passengers how full each upcoming Transjakarta bus is. `lega/` is the FastAPI app and corridor simulator, `web/` the plain HTML/JS clients, `engine/` the occupancy engine (head detector, floor mapping, levels). Buses are simulated. Every screen fed by simulated data must say so.

Run checks before you finish:

```
ruff check . && ruff format --check .
mypy
python -m pytest -q tests
python -m pytest -q engine/tests
```

## Write less

- Make the smallest change that does the task. Do not refactor, rename or reformat code outside it.
- Comment only a reason, a constraint or a source the code cannot show. No comments that restate the code, no section banners, no change notes, no commented-out code.
- Docstrings only where name and types leave the behaviour unclear. One line. No `Args:` or `Returns:` blocks that repeat the type hints.
- No helper with a single call site unless it removes real complexity. No base class, factory or config option without two real uses.
- No `try/except` that hides a failure or returns `None`. Let errors surface unless the task defines a fallback.
- No emojis, no marketing words in names (`enhanced_`, `robust_`, `smart_`).

## Do not waste work at runtime

- Load static files and the detector model once, never per request.
- Keep blocking work (inference, file reads) off the async event loop.
- Use the existing Server-Sent Events push. Do not add polling.

## Web clients

- Plain HTML, JS and web components. No framework, no build step.
- Colours, type and spacing come from `web/tokens.css`. No raw hex in page CSS.
- A level always has a word and a bar count. Colour never carries meaning alone.
- Touch targets are 44 px or more. Everything interactive works by keyboard.
- Every screen carries "Concept for Transjakarta. Not affiliated." No TJ logo.

## Data and privacy

- Never write a camera frame to disk outside the evaluation sampler.
- Never add datasets, weights, run outputs or images with faces to git.
- Never hardcode secrets.

## Contract

`lega/models.py` is the shared data contract between the engine side and the app side. Do not change it unless the task asks for it, and say so in the summary.

## GitHub

- Do not push, open or merge pull requests, comment on issues or pull requests, or change repository settings unless asked.

## Before you finish

- Tests added or updated for any change in behaviour.
- Ruff and both test suites pass.
- Summarise what changed and why in plain sentences. Suggest a commit message that follows CONTRIBUTING.md.
