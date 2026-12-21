# Terracotta Bench

378 time-locked tasks: one Phase 2 or 3 trial each, described only by its design, graded by what the registry says happened.

| File | What it is |
|---|---|
| `build_tasks.py` | Builds the tasks from `data/benchmark_candidates.csv` and the raw registry records |
| `tasks/private_tasks.jsonl` | 348 held-back tasks with answers. Never publish or put on the site |
| `../data/bench/public_tasks.json` | The 30 public tasks shown on `/bench` |
| `run.py` | Scores baselines and models, writes `../data/bench/results.json` for the site |
| `models.example.json` | Template for the models to score |

## Score the models

1. `cp bench/models.example.json bench/models.json`, then fill in each exact model id and the training cutoff its provider publishes.
2. Put the API keys in `.env` on your own machine: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GOOGLE_API_KEY`. Never commit or share them.
3. Trial run first: `python3 bench/run.py --models --limit 5`. It prints scores and writes nothing.
4. Full run: `python3 bench/run.py --models`. Commit `data/bench/results.json` and push; the site's leaderboard updates on deploy.

Every raw answer is saved in `bench/results/raw/` (not committed), so a run can be stopped and resumed without paying twice.

## Rules that keep it honest

- A model is scored only on trials that were still running at its training cutoff. Registry results are posted long after companies announce them, so "posted after the cutoff" lets answers leak. Today that leaves 0 tasks for mid-2026 models and 26 for August 2025 models; the newest models need the live forecast record.
- An answer the script can't read counts as a 50% guess.
- Changing the prompt means bumping `PROMPT_VERSION` in `run.py` and re-running every model.
- The Anthropic and OpenAI calls were checked in a live trial run on Dec 8, 2026. The Google call has not been run yet.
- The dossiers were built by script and scanned for leaks; no person has reviewed them yet.

## The forecast record

`forecast.py` asks models about trials that have not read out, saves each prediction once with its time, and grades it when the trial ends. This is the only clean test for the newest models.

1. `python3 bench/forecast.py predict --limit 5` is a trial run that prints five answers per model and saves nothing.
2. `python3 bench/forecast.py predict` logs a prediction for every open trial each model hasn't answered. Add `--phase3` to do only Phase 3 trials.
3. Commit `bench/forecast/predictions.jsonl` and `data/bench/forecast.json` and push the same day. The commit date is your proof of when the predictions were made.
4. Post the fingerprint the command prints somewhere public and dated.
5. Every week or two: `python3 bench/forecast.py fetch` adds newly eligible trials, and `python3 bench/forecast.py resolve` grades the ones that ended. Then `predict`, commit and push again.

Never edit `predictions.jsonl` by hand. To grade a trial from a press release before the registry updates, add a row to `bench/forecast/outcomes_manual.csv` with the columns `task_id,outcome,date,source_url,note`, then run `resolve`.

## The live board (December 2026 redesign)

The forecast record is now an open board with several kinds of entrant.

| Command | What it does | Cost |
|---|---|---|
| `python3 bench/forecast.py rule` | Logs the no-AI phase rule's forecast for every open trial. It is the bar every entrant has to beat. | Free |
| `python3 bench/forecast.py add-entry FILE.csv --id team-x --name "Team X" --kind team --method "..."` | Logs an outside entrant's forecasts. The CSV has `task_id` and `p_fail`, and optionally `reason`. Nothing is logged unless every row is valid. | Free |
| `python3 bench/forecast.py resolve` | Checks the registry and grades trials that have ended. | Free |
| `python3 bench/forecast.py publish` | Rebuilds `data/bench/forecast.json` and `data/bench/open_trials.json`. | Free |

Rules the code enforces:

- **The log only grows.** `bench/forecast/locks.jsonl` holds every fingerprint ever published. `publish` stops with an error if any earlier fingerprint no longer matches the start of `predictions.jsonl`. If that happens, restore the file from git; never edit it by hand.
- **Already-public results are not scored.** `bench/forecast/known_results.csv` lists trials whose result was public before the forecast, each with the entrant's own words as the evidence. They are shown on the site and left out of every score. Add to this list only before a trial is graded.
- **The combined forecast** is the plain average of the AI entrants on a trial. It is worked out at publish time from locked forecasts.

Always `git pull` before running any of these, and commit `bench/forecast/` and `data/bench/` together afterward.

## Audit report

`python3 bench/report.py --model gpt-oss-120b --cutoff 2024-06-30` turns the predictions saved by
`python3 bench/run.py --cached --file bench/models.open.json` into `data/bench/sample_report.json`,
which the site shows at `/report/sample`. It calls no model. It reports the score next to the simple
rules, a trial-by-trial comparison with the phase rule, calibration, results by phase and disease
area, the memory check, and the wrong calls on the public tasks. Private tasks are counted but never named.
