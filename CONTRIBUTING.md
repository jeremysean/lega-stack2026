# Contributing

One person develops this repo today. These rules let other team members add approaches without breaking what the app uses.

## Branches

- **`main` holds the champion.** `pytest -q` passes on `main`, and `weights.CHAMPION` names the best model in `benchmarks/LEADERBOARD.md`.
- **Work on short-lived branches:** `exp/<name>-<idea>` for experiments (e.g. `exp/jeremy-empty-bus-negatives`) and `fix/<what>` for fixes. Rebase on `main` often, and delete the branch once you merge or abandon it.
- **Land benchmark and tooling changes on `main` first** (scoring rule, test sets, `eval_points.py`), so every branch faces the same measurement.

## Making a new champion

Open a PR with:
1. The training recipe under `training/` (notebook generator or script).
2. A result file in `benchmarks/results/` from `benchmarks/eval_points.py` on the frozen test set, using a conf you **picked on a validation split**.
3. A new row in `benchmarks/LEADERBOARD.md`, plus the weights' SHA-256 in `src/lega_engine/weights.py`.
4. An updated `docs/model_card.md` if the model takes the title.

Your model takes the title when it lowers count MAE on the frozen test set and holds up on false alarms (empty buses) and recall. Then merge, set `CHAMPION`, tag a release (`v0.2.0`, …) and attach the `.pt` file to the GitHub Release. The app repo pins that tag.

## Rules

- **Keep test splits out of training and threshold tuning.**
- **Write no personal paths.** Kaggle notebooks find their input by marker files under `/kaggle/input`. Local scripts take repo-relative paths, `LEGA_MODELS_DIR` or CLI arguments.
- **Edit the notebook generators (`training/make_*_notebook.py`) and regenerate the `.ipynb`.** Commit both; a test fails when they drift apart.
- **Keep data, weights and face images out of git.** Blur faces in previews, slides and the video.
- Add every new dataset source to `docs/datasets.md`.

## Versioning

Bump `MAJOR.MINOR.PATCH` in `pyproject.toml` and `lega_engine.__version__`. MINOR covers a new champion or feature, PATCH a fix, and MAJOR any change to the shape of `HeadDetector`, `Profile` or `estimate`, since the app calls them.
