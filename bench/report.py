"""
Terracotta audit report: what a model's builder gets back after a run on the past-trial set.

    python3 bench/report.py --model gpt-oss-120b --cutoff 2024-06-30

Reads the predictions saved by `bench/run.py --cached` (bench/results/saved_predictions.csv,
or --csv for an outside entrant's file with columns task,p_fail) and writes
data/bench/sample_report.json, which the site shows at /report/sample.

No model is called. Trials in the private set are counted but never named.
"""

import argparse
import csv
import datetime as dt
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run  # noqa: E402  (same scoring code as the scoreboard)

ROOT = run.ROOT
SAVED = os.path.join(ROOT, "bench", "results", "saved_predictions.csv")
OUT = os.path.join(ROOT, "data", "bench", "sample_report.json")
STATUS_WORDS = r"terminated|withdrawn|was stopped|halted|discontinued|did not meet|met its primary|futility"
MIN_GROUP = 15  # a group smaller than this is shown but marked too small to read


def sign_test(a, b):
    """Two-sided exact test that two entrants are equally good, from the trials only one got right."""
    n, k = a + b, min(a, b)
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return round(min(1.0, 2 * tail), 3)


def pct(x):
    return round(100 * x, 1)


def group(rows, key, rule):
    out = []
    for name in sorted({key(t) for t, _ in rows}):
        mine = [(t, p) for t, p in rows if key(t) == name]
        m = run.score([(p, t["answer"] == "failed") for t, p in mine])
        r = run.score([(rule[t["task_id"]], t["answer"] == "failed") for t, _ in mine])
        out.append({"name": name, "n": m["n"], "model": pct(m["accuracy"]), "rule": pct(r["accuracy"]),
                    "too_few": m["n"] < MIN_GROUP})
    return sorted(out, key=lambda g: -g["n"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="entrant name as it appears in the CSV")
    ap.add_argument("--cutoff", required=True, help="the model's published training cutoff, YYYY-MM-DD")
    ap.add_argument("--csv", default=SAVED)
    args = ap.parse_args()

    tasks = run.load_tasks()
    by_id = {t["task_id"]: t for t in tasks}
    ok = {t["task_id"] for t in run.eligible(tasks, args.cutoff)}
    rules = run.simple_rules(tasks)

    preds = {}
    for r in csv.DictReader(open(args.csv, newline="", encoding="utf-8")):
        if r.get("model", args.model) == args.model and r["task"] in ok:
            preds[r["task"]] = float(r["p_fail"])
    rows = [(by_id[tid], p) for tid, p in preds.items()]
    if not rows:
        raise SystemExit(f"No predictions for {args.model} on trials it may be scored on.")

    y = lambda t: t["answer"] == "failed"  # noqa: E731
    model = run.score([(p, y(t)) for t, p in rows])
    phase = run.score([(rules["phase"][t["task_id"]], y(t)) for t, _ in rows])
    both = run.score([(rules["phase_area"][t["task_id"]], y(t)) for t, _ in rows])
    share = sum(y(t) for t, _ in rows) / len(rows)

    # Head to head with the phase rule, trial by trial.
    h = {"both_right": 0, "model_only": 0, "rule_only": 0, "both_wrong": 0}
    for t, p in rows:
        m_ok = (p > 0.5) == y(t) if p != 0.5 else None
        r_ok = (rules["phase"][t["task_id"]] > 0.5) == y(t)
        if m_ok is None:
            continue
        h["both_right" if m_ok and r_ok else "model_only" if m_ok else "rule_only" if r_ok else "both_wrong"] += 1
    h["p_value"] = sign_test(h["model_only"], h["rule_only"])

    # Calibration: when the model says X%, how often did the trial fail?
    bins = []
    for lo, hi, label in [(0, .3, "under 30%"), (.3, .5, "30 to 50%"), (.5, .7, "50 to 70%"), (.7, 1.01, "70% and up")]:
        mine = [(t, p) for t, p in rows if lo <= p < hi]
        if mine:
            bins.append({"label": label, "n": len(mine), "said": pct(sum(p for _, p in mine) / len(mine)),
                         "happened": pct(sum(y(t) for t, _ in mine) / len(mine)), "too_few": len(mine) < MIN_GROUP})

    sure = [(p, y(t)) for t, p in rows if p <= .25 or p >= .75]
    unsure = [(p, y(t)) for t, p in rows if .25 < p < .75]

    # The most confident wrong calls among the public tasks. Private trials are never named.
    wrong = sorted(((abs(p - .5), t, p) for t, p in rows
                    if p != .5 and (p > .5) != y(t) and t.get("split") == "public"), key=lambda x: -x[0])[:4]
    misses = [{"drug": t["drug"], "indication": t["indication"], "phase": t["phase"], "p_fail": pct(p),
               "answer": t["answer"], "what_happened": t["what_happened"], "source_url": t["source_url"]}
              for _, t, p in wrong]
    public_n = sum(t.get("split") == "public" for t, _ in rows)

    # Memory: what was kept out, and what the dossiers were checked for.
    texts = {t["task_id"]: json.dumps(t["dossier"]).lower() for t in tasks}
    memory = {"all_tasks": len(tasks), "scored": len(rows), "eligible": len(ok),
              "left_out": len(tasks) - len(ok), "margin_days": run.MARGIN_DAYS,
              "status_words": sum(bool(re.search(STATUS_WORDS, s)) for s in texts.values()),
              "has_enrollment_field": any("enrollment" in t["dossier"] for t in tasks),
              "mention_enroll": sum("enroll" in s for s in texts.values()),
              "mention_enroll_failed": pct(sum(y(by_id[i]) for i, s in texts.items() if "enroll" in s)
                                           / max(1, sum("enroll" in s for s in texts.values()))),
              "all_failed": pct(sum(y(t) for t in tasks) / len(tasks)),
              "redacted": sum(bool(t.get("redacted_fields")) for t in tasks)}

    out = {"generated": dt.date.today().isoformat(), "cutoff": args.cutoff,
           "n": model["n"], "share_failed": pct(share),
           "model": {"name": args.model, "accuracy": pct(model["accuracy"]), "low": pct(model["accuracy_low"]),
                     "high": pct(model["accuracy_high"]), "brier": round(model["brier"], 3)},
           "baselines": [
               {"name": "Always guess the more common outcome", "accuracy": pct(max(share, 1 - share)),
                "brier": round(share * (1 - share), 3)},
               {"name": "Phase rule (no AI)", "accuracy": pct(phase["accuracy"]), "brier": round(phase["brier"], 3)},
               {"name": "Phase and disease-area rule (no AI)", "accuracy": pct(both["accuracy"]),
                "brier": round(both["brier"], 3)}],
           "head_to_head": h, "calibration": bins,
           "confidence": {"sure": {"n": len(sure), "accuracy": pct(run.score(sure)["accuracy"]) if sure else None},
                          "unsure": {"n": len(unsure),
                                     "accuracy": pct(run.score(unsure)["accuracy"]) if unsure else None}},
           "by_phase": group(rows, lambda t: t["phase"], rules["phase"]),
           "by_area": group(rows, run.area, rules["phase"]),
           "misses": misses, "public_n": public_n, "memory": memory, "min_group": MIN_GROUP}
    json.dump(out, open(OUT, "w"), indent=1, ensure_ascii=False)
    print(f"{args.model}: {model['n']} trials, accuracy {out['model']['accuracy']}% "
          f"(phase rule {out['baselines'][1]['accuracy']}%), Brier {out['model']['brier']}")
    print(f"head to head with the phase rule: model only right {h['model_only']}, rule only right {h['rule_only']}, "
          f"p = {h['p_value']}")
    print("written:", os.path.relpath(OUT, ROOT))


if __name__ == "__main__":
    main()
