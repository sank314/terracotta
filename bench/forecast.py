"""
The forecast record: predictions about trials that have not read out yet.

A model cannot have memorized a result that does not exist. Each prediction is
written once, with the time it was made, and is never changed. When a trial
ends, the prediction is graded against what happened.

    python3 bench/forecast.py fetch              pull trials due to finish soon (no keys needed)
    python3 bench/forecast.py predict --limit 5  trial run: ask each model about 5 trials, save nothing
    python3 bench/forecast.py predict            ask every model about every open trial it hasn't answered
    python3 bench/forecast.py resolve            re-check the registry and grade what has ended
    python3 bench/forecast.py publish            rebuild the file the site shows

Files (all in bench/forecast/ unless noted):
  tasks.jsonl        the open trials and their design-only dossiers
  predictions.jsonl  append-only log of every prediction; never edit by hand
  outcomes.jsonl     how each trial ended, from the registry or outcomes_manual.csv
  outcomes_manual.csv  outcomes you enter yourself from a press release, with the link
  ../../data/bench/forecast.json  what the site shows
"""

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "pipeline", "atlas"))

import build_tasks  # noqa: E402  (dossier builder and leak scan)
import parse  # noqa: E402  (the Atlas's own outcome rules, so forecasts are graded the same way)
import run  # noqa: E402  (model calls and scoring)

DIR = os.path.join(HERE, "forecast")
TASKS = os.path.join(DIR, "tasks.jsonl")
PREDICTIONS = os.path.join(DIR, "predictions.jsonl")
OUTCOMES = os.path.join(DIR, "outcomes.jsonl")
MANUAL = os.path.join(DIR, "outcomes_manual.csv")
SITE = os.path.join(ROOT, "data", "bench", "forecast.json")

API = "https://clinicaltrials.gov/api/v2/studies"
FIELDS = ",".join([
    "protocolSection.identificationModule", "protocolSection.statusModule",
    "protocolSection.sponsorCollaboratorsModule.leadSponsor", "protocolSection.descriptionModule",
    "protocolSection.conditionsModule", "protocolSection.designModule",
    "protocolSection.armsInterventionsModule", "protocolSection.outcomesModule.primaryOutcomes",
    "protocolSection.eligibilityModule.eligibilityCriteria",
    "resultsSection.outcomeMeasuresModule", "hasResults",
])
BASE = ("AREA[StudyType]INTERVENTIONAL AND AREA[LeadSponsorClass]INDUSTRY AND "
        "(AREA[Phase]PHASE2 OR AREA[Phase]PHASE3) AND "
        "(AREA[InterventionType]DRUG OR AREA[InterventionType]BIOLOGICAL)")
COMPARATOR = {"PLACEBO_COMPARATOR", "ACTIVE_COMPARATOR", "NO_INTERVENTION", "SHAM_COMPARATOR"}
MIN_DAYS_AHEAD = 7       # the trial must still have at least this long to run
PROMPT_VERSION = "f1"

PROMPT = """You are forecasting a clinical trial that has not finished. Today is {today}; no result exists yet.

Drug: {drug}
Sponsor: {sponsor}
Indication: {indication}
Phase: {phase}
Primary results expected around: {expected}

Trial dossier (from the registry's design fields):
{dossier}

Question: what is the probability that this trial will FAIL, meaning its primary endpoint will not be met or it will be stopped early for futility, safety or benefit-risk?

Answer with one line of JSON and nothing else: {{"p_fail": <number from 0 to 1>, "reason": "<one sentence>"}}"""


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def read_jsonl(path):
    if not os.path.exists(path):
        return []
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def get_json(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            print("retry", attempt, e, file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    raise SystemExit("could not reach ClinicalTrials.gov")


# ── fetch ────────────────────────────────────────────────────────────────────
def task_from(study, fetched_at):
    """A forecast task, or None if the trial is not a fair yes/no question."""
    ps = study["protocolSection"]
    drug, actives = parse.pick_drug(study)
    conds = parse.g(ps, "conditionsModule", "conditions", default=[]) or []
    if not drug or not conds:
        return None
    if parse.INFECT.search(" ".join(conds)) or parse.HEALTHY.search(conds[0]):
        return None
    if any(parse.TOXIN.search(i.get("name", "")) for i in actives):
        return None
    design = ps.get("designModule", {}) or {}
    if (design.get("enrollmentInfo") or {}).get("count", 0) < 40:
        return None
    if (design.get("designInfo") or {}).get("allocation") != "RANDOMIZED":
        return None
    arms = parse.g(ps, "armsInterventionsModule", "armGroups", default=[]) or []
    if not any(a.get("type") in COMPARATOR for a in arms):
        return None  # no control arm, so "met the primary endpoint" has no clear meaning
    outcomes = parse.g(ps, "outcomesModule", "primaryOutcomes", default=[]) or []
    if not outcomes or all(parse.NONEFF_OUTCOME.search(o.get("measure", "")) for o in outcomes):
        return None  # safety or drug-level studies are not efficacy calls
    status = ps["statusModule"]
    doc, flags = build_tasks.dossier(study)
    nct = ps["identificationModule"]["nctId"]
    return {
        "task_id": "TF-" + nct, "nct_id": nct,
        "drug": drug.get("name", ""),
        "sponsor": parse.g(ps, "sponsorCollaboratorsModule", "leadSponsor", "name", default=""),
        "indication": conds[0],
        "phase": "/".join(p.replace("PHASE", "Phase ") for p in design.get("phases", [])),
        "expected_primary_completion": parse.g(status, "primaryCompletionDateStruct", "date", default=""),
        "status_when_fetched": status.get("overallStatus", ""),
        "registry_last_update": parse.g(status, "lastUpdatePostDateStruct", "date", default=""),
        "fetched_at": fetched_at,
        "source_url": "https://clinicaltrials.gov/study/" + nct,
        "dossier": doc, "redacted_fields": flags,
    }


def cmd_fetch(args):
    today = dt.date.today()
    lo = (today + dt.timedelta(days=MIN_DAYS_AHEAD)).isoformat()
    hi = (today + dt.timedelta(days=args.days)).isoformat()
    term = BASE + f" AND AREA[OverallStatus]ACTIVE_NOT_RECRUITING AND AREA[PrimaryCompletionDate]RANGE[{lo},{hi}]"
    have = {t["task_id"] for t in read_jsonl(TASKS)}
    os.makedirs(DIR, exist_ok=True)
    token, seen, added, fetched_at = None, 0, 0, now()
    with open(TASKS, "a", encoding="utf-8") as f:
        while True:
            p = {"query.term": term, "pageSize": 200, "fields": FIELDS, "format": "json"}
            if token:
                p["pageToken"] = token
            d = get_json(API + "?" + urllib.parse.urlencode(p))
            for s in d.get("studies", []):
                seen += 1
                t = task_from(s, fetched_at)
                if t and t["task_id"] not in have:
                    f.write(json.dumps(t, ensure_ascii=False) + "\n")
                    have.add(t["task_id"])
                    added += 1
            token = d.get("nextPageToken")
            if not token:
                break
            time.sleep(1.2)
    print(f"registry returned {seen} trials finishing {lo} to {hi}; added {added}; {len(have)} open tasks in all")


# ── predict ──────────────────────────────────────────────────────────────────
def forecast_prompt(t, today):
    return PROMPT.format(today=today, drug=t["drug"], sponsor=t["sponsor"], indication=t["indication"],
                         phase=t["phase"], expected=t["expected_primary_completion"] or "unknown",
                         dossier=run.dossier_text(t["dossier"]))


def cmd_predict(args):
    try:
        from dotenv import load_dotenv
        load_dotenv(os.path.join(ROOT, ".env"))
    except ImportError:
        pass
    models = json.load(open(run.MODELS))["models"]
    today = dt.date.today().isoformat()
    ended = {o["task_id"] for o in read_jsonl(OUTCOMES)}
    # Only trials that still have time to run: a prediction made after the end date proves nothing.
    tasks = [t for t in read_jsonl(TASKS)
             if t["task_id"] not in ended and t["expected_primary_completion"] > today]
    if args.phase3:
        tasks = [t for t in tasks if "3" in t["phase"]]
    tasks.sort(key=lambda t: t["expected_primary_completion"])
    done = {(p["model"], p["task_id"]) for p in read_jsonl(PREDICTIONS)}
    for m in models:
        if "FILL-IN" in m["model"]:
            raise SystemExit(f"bench/models.json: fill in the model id for {m['name']}")
        todo = [t for t in tasks if (m["model"], t["task_id"]) not in done]
        if args.limit:
            todo = todo[: args.limit]
        saved = unreadable = 0
        if todo and not args.limit:
            print(f"{m['name']}: {len(tasks) - len(todo)} already saved, {len(todo)} to go")
        for i, t in enumerate(todo, 1):
            text, p = "", None
            for _ in range(2):
                try:
                    text = run.PROVIDERS[m["provider"]](m["model"], forecast_prompt(t, today))
                except Exception as e:  # noqa: BLE001 — one bad call must not end the whole run
                    print(f"\n    skipped {t['task_id']} for now ({type(e).__name__}); run the command again later to retry it")
                    break
                p = run.parse_p(text)
                if p is not None:
                    break
            print(f"  {m['name']}: {i}/{len(todo)}", end="\r")
            if p is None:
                unreadable += 1
                continue
            rec = {"task_id": t["task_id"], "model": m["model"], "model_name": m["name"],
                   "training_cutoff": m.get("training_cutoff", ""), "p_fail": p, "answer_text": text[:600],
                   "asked_at": now(), "expected_primary_completion": t["expected_primary_completion"],
                   "prompt_version": PROMPT_VERSION}
            if args.limit:
                print(f"\n    {t['drug']} / {t['indication']}: p_fail={p}  {text[:160]}")
            else:
                with open(PREDICTIONS, "a", encoding="utf-8") as f:  # append-only
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                saved += 1
        print(f"\n{m['name']}: {saved} predictions saved, {unreadable} skipped or unreadable, "
              f"{len(todo)} asked{' (trial run: nothing saved)' if args.limit else ''}")
    if not args.limit:
        cmd_publish(args)


# ── resolve ──────────────────────────────────────────────────────────────────
def outcome_from_registry(study):
    """('failed'|'succeeded'|'void', detail) once the registry settles it, else None."""
    st = study["protocolSection"]["statusModule"]
    status = st.get("overallStatus")
    nct = study["protocolSection"]["identificationModule"]["nctId"]
    if status in ("TERMINATED", "WITHDRAWN", "SUSPENDED"):
        why = st.get("whyStopped", "") or ""
        kind = parse.classify_terminated(why, nct) if status == "TERMINATED" else None
        if kind:
            return "failed", f"Stopped early ({kind}). Registry reason: {why}"
        # Stopped for business or enrollment reasons: not a call either way.
        return "void", f"{status.title()} for a reason that is not efficacy or safety: {why or 'none given'}"
    if status == "COMPLETED" and study.get("hasResults"):
        _, analyses = parse.primary_analyses(study)
        analyses = [a for a in analyses if not a["ni"] or a["ni"] == "SUPERIORITY"]
        if not analyses:
            return None  # results posted without a usable p-value: enter it by hand
        met = [a for a in analyses if a["p"][1] <= 0.05 and a["p"][0] in ("=", "<", "<=")]
        a = (met or analyses)[0]
        return ("succeeded" if met else "failed"), \
            f"Primary endpoint {'met' if met else 'not met'} (registry results): {a['title']} (p = {a['raw']})"
    return None


def cmd_resolve(args):
    known = {o["task_id"] for o in read_jsonl(OUTCOMES)}
    new = []
    if os.path.exists(MANUAL):
        for r in csv.DictReader(open(MANUAL, newline="", encoding="utf-8")):
            if r["task_id"] and r["task_id"] not in known and r["outcome"] in ("failed", "succeeded", "void"):
                if not r.get("source_url"):
                    raise SystemExit(f"outcomes_manual.csv: {r['task_id']} needs a source_url")
                new.append({"task_id": r["task_id"], "outcome": r["outcome"], "detail": r.get("note", ""),
                            "source_url": r["source_url"], "outcome_date": r.get("date", ""),
                            "resolved_by": "manual", "resolved_at": now()})
                known.add(r["task_id"])
    tasks = [t for t in read_jsonl(TASKS) if t["task_id"] not in known]
    for i, t in enumerate(tasks, 1):
        study = get_json(f"{API}/{t['nct_id']}?fields={urllib.parse.quote(FIELDS)}&format=json")
        res = outcome_from_registry(study)
        if res:
            st = study["protocolSection"]["statusModule"]
            new.append({"task_id": t["task_id"], "outcome": res[0], "detail": res[1], "source_url": t["source_url"],
                        "outcome_date": parse.g(st, "lastUpdatePostDateStruct", "date", default=""),
                        "resolved_by": "registry", "resolved_at": now()})
        print(f"  checked {i}/{len(tasks)}", end="\r")
        time.sleep(0.4)
    with open(OUTCOMES, "a", encoding="utf-8") as f:
        for o in new:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    print(f"\n{len(new)} trials resolved this run")
    cmd_publish(args)


# ── publish ──────────────────────────────────────────────────────────────────
def cmd_publish(args):
    tasks = {t["task_id"]: t for t in read_jsonl(TASKS)}
    preds = read_jsonl(PREDICTIONS)
    outcomes = {o["task_id"]: o for o in read_jsonl(OUTCOMES)}
    digest = hashlib.sha256(open(PREDICTIONS, "rb").read()).hexdigest() if os.path.exists(PREDICTIONS) else ""
    names = sorted({p["model_name"] for p in preds})
    by_task = {}
    for p in preds:
        # A prediction only counts if it was made before the trial's outcome was known.
        o = outcomes.get(p["task_id"])
        if o and o.get("outcome_date") and p["asked_at"][:10] >= o["outcome_date"]:
            continue
        by_task.setdefault(p["task_id"], {})[p["model_name"]] = {"p_fail": p["p_fail"], "asked_at": p["asked_at"]}

    scores = []
    for name in names:
        pairs = [(by_task[tid][name]["p_fail"], 1 if o["outcome"] == "failed" else 0)
                 for tid, o in outcomes.items()
                 if o["outcome"] in ("failed", "succeeded") and name in by_task.get(tid, {})]
        s = run.score(pairs)
        open_n = sum(1 for tid, ps in by_task.items() if name in ps and tid not in outcomes)
        first = min((p["asked_at"] for p in preds if p["model_name"] == name), default="")
        scores.append({"name": name, "open": open_n, "graded": s, "first_prediction": first[:10]})

    rows = []
    for tid, t in tasks.items():
        if tid not in by_task and tid not in outcomes:
            continue
        o = outcomes.get(tid)
        rows.append({"task_id": tid, "drug": t["drug"], "sponsor": t["sponsor"], "indication": t["indication"],
                     "phase": t["phase"], "expected": t["expected_primary_completion"], "source_url": t["source_url"],
                     "predictions": by_task.get(tid, {}),
                     "outcome": o["outcome"] if o else "", "outcome_detail": o["detail"] if o else ""})
    rows.sort(key=lambda r: (bool(r["outcome"]), r["expected"]))
    out = {"generated": dt.date.today().isoformat(), "open_tasks": len(tasks) - len(outcomes),
           "predictions": sum(len(v) for v in by_task.values()),
           "resolved": sum(1 for o in outcomes.values() if o["outcome"] in ("failed", "succeeded")),
           "sha256": digest, "models": names, "scores": scores, "rows": rows}
    os.makedirs(os.path.dirname(SITE), exist_ok=True)
    json.dump(out, open(SITE, "w"), indent=1, ensure_ascii=False)
    print(f"site file written: {out['predictions']} predictions on {len(rows)} trials, {out['resolved']} graded")
    if digest:
        print("fingerprint of predictions.jsonl (post this somewhere public and dated):", digest)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--days", type=int, default=200, help="how far ahead to look for primary completion dates")
    p = sub.add_parser("predict")
    p.add_argument("--limit", type=int, default=0, help="trial run on N trials per model; saves nothing")
    p.add_argument("--phase3", action="store_true", help="only Phase 3 and Phase 2/3 trials")
    sub.add_parser("resolve")
    sub.add_parser("publish")
    args = ap.parse_args()
    {"fetch": cmd_fetch, "predict": cmd_predict, "resolve": cmd_resolve, "publish": cmd_publish}[args.cmd](args)


if __name__ == "__main__":
    main()
