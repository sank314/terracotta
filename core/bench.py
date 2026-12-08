"""
Terracotta Bench: the public tasks and the leaderboard shown on /bench.

Both files are built offline (bench/build_tasks.py and bench/run.py) and
committed, so the site only reads them. The private tasks never ship with
the site.
"""

import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCH_DIR = os.path.join(BASE_DIR, "data", "bench")


def _load(name, default):
    try:
        with open(os.path.join(BENCH_DIR, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


PUBLIC_TASKS = _load("public_tasks.json", [])
SUMMARY = _load("summary.json", {})
RESULTS = _load("results.json", {})
FORECAST = _load("forecast.json", {})


def leaderboard():
    """Rows for the table: models first (best accuracy on top), then baselines."""
    rows = [r for r in RESULTS.get("rows", []) if r.get("all")]
    models = sorted((r for r in rows if r["kind"] == "model"), key=lambda r: -r["all"]["accuracy"])
    baselines = [r for r in rows if r["kind"] == "baseline"]
    return models, baselines
