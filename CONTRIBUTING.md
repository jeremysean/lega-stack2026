# Contributing

How the team works in this repository. The engine has its own rule for replacing the default model: [engine/CONTRIBUTING.md](engine/CONTRIBUTING.md).

## Setup

```
pip install -r requirements.txt
pip install -e "./engine[dev]"
pre-commit install
```

`pre-commit install` runs the checks on every commit. Run them on all files with `pre-commit run --all-files`.

## Branches and pull requests

- `main` always runs the demo.
- One branch per task, named `<name>/<task>`, for example `jeremy/engine-capture` or `takeshi/pinned-page`.
- Open a pull request into `main` when the task works. Keep it small enough to review in 15 minutes.
- Every change reaches `main` through a pull request, and CI must pass. GitHub requires no approval, so you merge your own pull request once CI passes.
- Ask the other developer to review, and wait for an approval, when the pull request changes code they own, changes the demo flow, or changes `lega/models.py`. Docs, fixes and work inside your own area need no review.
- Merge with a merge commit (no squash), so each author's commits stay in the history.
- Merge into `main` at least once a day. Pull `main` into your branch before you open the pull request.
- Changes to `lega/models.py` (the shared data contract) need approval from both developers.

## Commits

Follow [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/). Pull request titles use the same format.

```
<type>(<scope>): <description>
```

- Type: `feat` (new feature), `fix` (bug fix), `docs`, `test`, `refactor`, `perf`, `build` (dependencies, packaging), `ci`, `chore`.
- Scope is optional and names the area: `engine`, `api`, `sim`, `web`, `data`.
- Description in the imperative mood, lower case, no full stop, 72 characters or less for the whole line: `feat(api): add levels endpoint`, `fix(web): stop stale reading on reconnect`.
- Add `!` after the type or scope for a breaking change, for example a change to the data contract: `feat(api)!: rename area_id to area`.
- Leave the second line blank. Use a body only to explain why, or what changed from before. Wrap it at 72 characters.
- One logical change per commit. Two fixes are two commits.
- Commit work that runs and passes the tests. Use `git stash` to park unfinished work.
- Never amend, rebase or force-push commits that are already pushed.
- Commit under your own name.

## Code

- Python 3.10 or newer, type hints on public functions.
- `ruff` formats and lints the code. CI fails on any finding.
- `mypy` checks the type hints (`mypy.ini`). CI fails on any error.
- CI reports test coverage and fails if it drops below the floor in `.github/workflows/ci.yml`.
- Every change to behaviour comes with a test. The core flow (bus departure to arrival list) has an end-to-end test that must keep passing.
- Delete dead code in the same pull request that makes it dead.

### Comments

- Comment only what the code cannot say: a reason, a constraint, a source. Example: `# 8 s settle: passengers still in the doorway inflate the count`.
- No comments that repeat the code, no section banners, no change notes ("added X"), no commented-out code.
- A `TODO` names its owner and reason: `# TODO(takeshi): retry once the PIS vendor shares its API`.
- Docstrings only where the name and types do not explain the behaviour. One line is usually enough.
- If code needs a comment to say what it does, rename or split it first.

### Keep it lean

- Load static data once at startup: levels, bus registry, camera profiles, the detector model.
- Run inference off the async event loop.
- Push updates where a stream exists. Do not poll.
- Add an abstraction only when it has two real uses.
- Let errors surface. Catch an exception only to handle it in a way the plan defines (for example, missing weights fall back to an "estimate" level).

## Data and privacy

- Never commit datasets, model weights, run outputs, executed notebooks or images with faces.
- Never commit secrets. Configuration comes from environment variables, documented in the README.
- Frames from cabin cameras stay in memory and are dropped after counting.

## Review checklist

- Does it do one thing, and does the description say why?
- Is there a test, and did CI pass?
- Is anything unused, duplicated or more general than needed?
- Would a teammate understand it without the author present?
