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
