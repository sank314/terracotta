"""
Terracotta Bench: what the scoreboard pages show.

Every file here is built offline (bench/build_tasks.py, bench/run.py and
bench/forecast.py) and committed, so the site only reads them. The private
tasks never ship with the site.
"""

import datetime as dt
import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCH_DIR = os.path.join(BASE_DIR, "data", "bench")
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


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
OPEN_TRIALS = _load("open_trials.json", {})
SAMPLE_REPORT = _load("sample_report.json", {})

ROWS = {r["task_id"]: r for r in FORECAST.get("rows", [])}
DOSSIERS = {t["task_id"]: t["dossier"] for t in OPEN_TRIALS.get("trials", [])}
KINDS = FORECAST.get("kinds", {})
KIND_LABEL = {"ai": "AI model", "rule": "Rule, no AI", "combined": "Average of the opening-round AI entrants", "team": "Human team"}


def nice_date(s, year=True):
    """'2026-12-15' -> 'Dec 15, 2026'; '2027-05' -> 'May 2027'."""
    parts = (s or "").split("-")
    try:
        y, m = int(parts[0]), int(parts[1])
    except (ValueError, IndexError):
        return s or "—"
    if len(parts) > 2:
        return f"{MONTHS[m - 1]} {int(parts[2])}" + (f", {y}" if year else "")
    return f"{MONTHS[m - 1]} {y}"


def month_label(s):
    y, m = s.split("-")
    return f"{MONTHS[int(m) - 1]} {y[2:]}"


def leaderboard():
    """Past trials: models first (best accuracy on top), then baselines."""
    rows = [r for r in RESULTS.get("rows", []) if r.get("all")]
    models = sorted((r for r in rows if r["kind"] == "model"), key=lambda r: -r["all"]["accuracy"])
    baselines = [r for r in rows if r["kind"] == "baseline"]
    return models, baselines


def standings():
    """Live board: graded entrants first by Brier score, then the rest in the order they entered."""
    s = FORECAST.get("scores", [])
    graded = sorted((e for e in s if e.get("graded")), key=lambda e: e["graded"]["brier"])
    return graded + [e for e in s if not e.get("graded")]


def set_aside():
    """Trials shown but not scored, newest flag first."""
    rows = [r for r in FORECAST.get("rows", []) if r.get("known")]
    return sorted(rows, key=lambda r: (r.get("known_on", ""), r["task_id"]), reverse=True)


def pick(ids):
    return [ROWS[i] for i in ids if i in ROWS]


def live_facts():
    """Small numbers the homepage states, worked out from the published record."""
    rows = [r for r in FORECAST.get("rows", []) if not r["outcome"] and not r["known"]]
    ai = [n for n, k in KINDS.items() if k == "ai"]
    split = 0
    for r in rows:
        sides = {r["predictions"][n]["p_fail"] > 0.5 for n in ai if n in r["predictions"]}
        split += len(sides) > 1
    nxt = min((r["expected"] for r in rows if len(r["expected"]) > 7), default="")
    days = None
    if nxt:
        days = (dt.date.fromisoformat(nxt) - dt.date.today()).days
    models, baselines = leaderboard()
    top = models[0] if models else None
    return {"live": len(rows), "ai_entrants": len(ai), "split": split, "next_date": nxt, "next_days": days,
            "top_past": top, "entrants": sum(1 for e in FORECAST.get("scores", []) if e["kind"] != "combined")}
