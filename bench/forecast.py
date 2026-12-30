"""
The forecast record: predictions about trials that have not read out yet.

A model cannot have memorized a result that does not exist. Each prediction is
written once, with the time it was made, and is never changed. When a trial
ends, the prediction is graded against what happened.

    python3 bench/forecast.py fetch              pull trials due to finish soon (no keys needed)
    python3 bench/forecast.py predict --limit 5  trial run: ask each model about 5 trials, save nothing
    python3 bench/forecast.py predict            ask every model about every open trial it hasn't answered
    python3 bench/forecast.py resolve            re-check the registry and grade what has ended
    python3 bench/forecast.py rule               log the no-AI phase rule's forecast for every open trial (free)
    python3 bench/forecast.py add-entry FILE.csv --id team-x --name "Team X"   log an outside entrant's forecasts
    python3 bench/forecast.py publish            rebuild the files the site shows

Files (all in bench/forecast/ unless noted):
  tasks.jsonl        the open trials and their design-only dossiers
  predictions.jsonl  append-only log of every prediction; never edit by hand
  outcomes.jsonl     how each trial ended, from the registry or outcomes_manual.csv
  outcomes_manual.csv  outcomes you enter yourself from a press release, with the link
  registry_dates.json  each trial's status and finish date as the registry shows them now (refreshed by resolve)
  known_results.csv  trials left out of the score: an entrant's reason pointed to the outcome, or our own
                     check found the result was public before the forecast (entrant_quoted left empty)
  locks.jsonl        every fingerprint of the log, oldest first; each must still match the start of the log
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
KNOWN = os.path.join(DIR, "known_results.csv")
DATES = os.path.join(DIR, "registry_dates.json")
LOCKS = os.path.join(DIR, "locks.jsonl")
SITE = os.path.join(ROOT, "data", "bench", "forecast.json")
OPEN_SITE = os.path.join(ROOT, "data", "bench", "open_trials.json")
RULE_ID, RULE_NAME = "phase-rule", "Phase rule (no AI)"
COMBINED = "Combined AI forecast"
# The combined forecast averages only the AI entrants that forecast in the opening round. An entrant
# that joins later gets its own row, and never changes a combined forecast that was already public.
COMBINED_UNTIL = "2026-12-10"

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
                    print(f"\n    skipped {t['task_id']} for now ({run.why(e)}); run the command again later to retry it")
                    break
                p = run.parse_p(text)
                if p is not None:
                    break
            print(f"  {m['name']}: {i}/{len(todo)}", end="\r")
            if p is None:
                unreadable += 1
                continue
            rec = {"task_id": t["task_id"], "model": m["model"], "model_name": m["name"],
                   "kind": "ai", "training_cutoff": m.get("training_cutoff", ""), "p_fail": p,
                   "answer_text": text[:600],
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


# ── entrants that are not models we call ─────────────────────────────────────
def append_predictions(records):
    with open(PREDICTIONS, "a", encoding="utf-8") as f:  # append-only
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def open_tasks(today=None):
    """Trials a forecast still counts for: no outcome yet and the end date still ahead."""
    today = today or dt.date.today().isoformat()
    ended = {o["task_id"] for o in read_jsonl(OUTCOMES)}
    return [t for t in read_jsonl(TASKS) if t["task_id"] not in ended and t["expected_primary_completion"] > today]


def cmd_rule(args):
    """
    The bar every entrant has to clear: give each open trial the failure rate of past
    trials in the same phase. The rates come only from the past-trials set, whose
    outcomes were all public before today, so the rule knows nothing about the future.
    """
    past = run.load_tasks()
    overall = sum(t["answer"] == "failed" for t in past) / len(past)
    by_phase = {}
    for t in past:
        a = by_phase.setdefault(t["phase"], [0, 0])
        a[0] += t["answer"] == "failed"
        a[1] += 1
    done = {p["task_id"] for p in read_jsonl(PREDICTIONS) if p["model"] == RULE_ID}
    recs = []
    for t in open_tasks():
        if t["task_id"] in done:
            continue
        f, n = by_phase.get(t["phase"], [0, 0])
        p = (f + 5 * overall) / (n + 5)  # 5 pretend trials at the overall rate steady the small groups
        recs.append({"task_id": t["task_id"], "model": RULE_ID, "model_name": RULE_NAME, "kind": "rule",
                     "training_cutoff": "", "p_fail": round(p, 4),
                     "answer_text": f"{f} of the {n} past {t['phase']} trials in the Terracotta set failed.",
                     "asked_at": now(), "expected_primary_completion": t["expected_primary_completion"],
                     "prompt_version": "rule1"})
    append_predictions(recs)
    print(f"{RULE_NAME}: {len(recs)} forecasts logged")
    cmd_publish(args)


def cmd_add_entry(args):
    """
    Log an outside entrant's forecasts. The file is a CSV with the columns
    task_id and p_fail (0 to 1), and optionally reason. Nothing is logged
    unless every row is valid, and a forecast is accepted only while its
    trial is still open and only once per entrant and trial.
    """
    if not args.id.replace("-", "").isalnum() or args.id in (RULE_ID,):
        raise SystemExit("--id must be letters, digits and dashes, and not a reserved name")
    is_open = {t["task_id"]: t for t in open_tasks()}
    preds = read_jsonl(PREDICTIONS)
    taken = {p["model_name"]: p["model"] for p in preds}
    if taken.get(args.name, args.id) != args.id:
        raise SystemExit(f"the name {args.name!r} is already used by another entrant")
    done = {p["task_id"] for p in preds if p["model"] == args.id}
    recs, problems, stamp = [], [], now()
    for i, r in enumerate(csv.DictReader(open(args.file, newline="", encoding="utf-8-sig")), 2):
        tid = (r.get("task_id") or "").strip()
        try:
            p = float(r.get("p_fail", ""))
        except ValueError:
            p = -1
        if tid not in is_open:
            problems.append(f"line {i}: {tid or '(blank)'} is not an open trial")
        elif tid in done or any(x["task_id"] == tid for x in recs):
            problems.append(f"line {i}: {tid} already has a forecast from this entrant")
        elif not 0 <= p <= 1:
            problems.append(f"line {i}: p_fail must be a number from 0 to 1")
        else:
            recs.append({"task_id": tid, "model": args.id, "model_name": args.name, "kind": args.kind,
                         "training_cutoff": "", "p_fail": p, "answer_text": (r.get("reason") or "")[:600],
                         "method": args.method[:300], "asked_at": stamp,
                         "expected_primary_completion": is_open[tid]["expected_primary_completion"],
                         "prompt_version": "entry1"})
    if problems:
        raise SystemExit("nothing was logged:\n  " + "\n  ".join(problems[:20]))
    if not recs:
        raise SystemExit("nothing was logged: the file has no forecasts")
    append_predictions(recs)
    print(f"{args.name}: {len(recs)} forecasts logged at {stamp}")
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
    dates = json.load(open(DATES)) if os.path.exists(DATES) else {}
    for i, t in enumerate(tasks, 1):
        study = get_json(f"{API}/{t['nct_id']}?fields={urllib.parse.quote(FIELDS)}&format=json")
        res = outcome_from_registry(study)
        sm = study["protocolSection"]["statusModule"]
        dates[t["task_id"]] = {"status": sm.get("overallStatus", ""),
                               "primary_completion": parse.g(sm, "primaryCompletionDateStruct", "date", default=""),
                               "date_type": parse.g(sm, "primaryCompletionDateStruct", "type", default=""),
                               "registry_updated": parse.g(sm, "lastUpdatePostDateStruct", "date", default=""),
                               "checked": dt.date.today().isoformat()}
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
    json.dump(dates, open(DATES, "w"), indent=0, sort_keys=True)
    moved = sum(1 for t in tasks if dates[t["task_id"]]["primary_completion"]
                and dates[t["task_id"]]["primary_completion"] != t["expected_primary_completion"])
    print(f"\n{moved} trials now show a different finish date in the registry than when they were forecast")
    print(f"{len(new)} trials resolved this run")
    cmd_publish(args)


# ── publish ──────────────────────────────────────────────────────────────────
def reason_of(text):
    """The one-sentence reason out of a saved answer, whatever shape the answer came in."""
    import re
    m = re.search(r'"reason"\s*:\s*"(.*)', text or "", re.S)
    r = m.group(1) if m else (text or "")
    r = re.split(r'"\s*\}', r)[0]
    return r.replace('\\"', '"').replace("\\n", " ").strip()[:420]


def check_locks():
    """
    Every fingerprint ever published must still match the start of the log, which
    proves no earlier line was changed or removed. A new fingerprint is added
    whenever the log has grown. Returns the list, oldest first.
    """
    if not os.path.exists(PREDICTIONS):
        return []
    lines = open(PREDICTIONS, "rb").read().splitlines(keepends=True)
    locks = read_jsonl(LOCKS)
    for k in locks:
        got = hashlib.sha256(b"".join(lines[: k["lines"]])).hexdigest()
        if got != k["sha256"]:
            raise SystemExit(f"STOP: predictions.jsonl no longer matches the fingerprint published on {k['date']} "
                             f"(first {k['lines']} lines). An earlier prediction was changed. Restore the file from git.")
    if lines and (not locks or locks[-1]["lines"] < len(lines)):
        k = {"date": dt.date.today().isoformat(), "lines": len(lines),
             "sha256": hashlib.sha256(b"".join(lines)).hexdigest()}
        with open(LOCKS, "a", encoding="utf-8") as f:
            f.write(json.dumps(k) + "\n")
        locks.append(k)
    return locks


def known_results():
    if not os.path.exists(KNOWN):
        return {}
    return {r["task_id"]: r for r in csv.DictReader(open(KNOWN, newline="", encoding="utf-8"))}


def cmd_publish(args):
    tasks = {t["task_id"]: t for t in read_jsonl(TASKS)}
    preds = read_jsonl(PREDICTIONS)
    outcomes = {o["task_id"]: o for o in read_jsonl(OUTCOMES)}
    known = known_results()
    locks = check_locks()
    dates = json.load(open(DATES)) if os.path.exists(DATES) else {}
    today = dt.date.today().isoformat()

    kinds, order = {}, []
    by_task = {}
    for p in preds:
        name = p["model_name"]
        if name not in kinds:
            kinds[name] = p.get("kind", "ai")
            order.append(name)
        # A prediction only counts if it was made before the trial's outcome was known.
        o = outcomes.get(p["task_id"])
        if o and o.get("outcome_date") and p["asked_at"][:10] >= o["outcome_date"]:
            continue
        by_task.setdefault(p["task_id"], {})[name] = {
            "p_fail": p["p_fail"], "asked_at": p["asked_at"], "reason": reason_of(p.get("answer_text", ""))}

    # The combined forecast is the plain average of the opening-round AI entrants on a trial. It is
    # worked out from locked predictions, so it is fixed the moment they are.
    ai = [n for n in order if kinds[n] == "ai"]
    first = {}
    for p in preds:
        first[p["model_name"]] = min(first.get(p["model_name"], p["asked_at"]), p["asked_at"])
    founders = [n for n in ai if first[n][:10] <= COMBINED_UNTIL]
    if len(founders) >= 2:
        for tid, ps in by_task.items():
            got = [ps[n] for n in founders if n in ps]
            if len(got) >= 2:
                ps[COMBINED] = {"p_fail": round(sum(g["p_fail"] for g in got) / len(got), 4),
                                "asked_at": max(g["asked_at"] for g in got),
                                "reason": f"Average of the {len(got)} AI entrants from the opening round."}
        kinds[COMBINED] = "combined"
        order.append(COMBINED)

    scored = lambda tid: tid not in known  # noqa: E731
    entrants = []
    for name in order:
        mine = {tid: ps[name] for tid, ps in by_task.items() if name in ps and scored(tid)}
        pairs = [(mine[tid]["p_fail"], 1 if o["outcome"] == "failed" else 0)
                 for tid, o in outcomes.items() if o["outcome"] in ("failed", "succeeded") and tid in mine]
        still = [v["p_fail"] for tid, v in mine.items() if tid not in outcomes]
        entrants.append({"name": name, "kind": kinds[name], "open": len(still), "graded": run.score(pairs),
                         "says_fail": sum(1 for v in still if v > 0.5),
                         "mean_p_fail": round(sum(still) / len(still), 4) if still else None,
                         "first_prediction": min((v["asked_at"] for ps in by_task.values()
                                                  for n, v in ps.items() if n == name), default="")[:10]})

    rows = []
    for tid, t in tasks.items():
        if tid not in by_task and tid not in outcomes:
            continue
        o = outcomes.get(tid)
        ps = by_task.get(tid, {})
        vals = [ps[n]["p_fail"] for n in ai if n in ps]
        rows.append({"task_id": tid, "nct_id": t["nct_id"], "drug": t["drug"], "sponsor": t["sponsor"],
                     "indication": t["indication"], "phase": t["phase"],
                     # "expected" is the registry's finish date today; "expected_at_forecast" is what it
                     # said when the trial was chosen, which is the date every entrant was shown.
                     "expected": dates.get(tid, {}).get("primary_completion") or t["expected_primary_completion"],
                     "expected_at_forecast": t["expected_primary_completion"],
                     "registry_status": dates.get(tid, {}).get("status", ""),
                     "source_url": t["source_url"], "predictions": ps,
                     "spread": round(max(vals) - min(vals), 4) if len(vals) >= 2 else None,
                     "known": bool(tid in known),
                     # A trial is set aside either because an entrant's own reason pointed to its
                     # outcome ("entrant"), or because our own check found the result was already
                     # public when the forecasts were made ("check").
                     "known_kind": ("" if tid not in known else
                                    "entrant" if known[tid].get("entrant_quoted") else "check"),
                     "known_note": ("" if tid not in known else
                                    f"{known[tid]['entrant_quoted']} said: {known[tid]['entrant_reason']}"
                                    if known[tid].get("entrant_quoted") else known[tid]["entrant_reason"]),
                     "known_url": known[tid].get("source_url", "") if tid in known else "",
                     "known_on": known[tid].get("flagged_on", "") if tid in known else "",
                     "outcome": o["outcome"] if o else "", "outcome_detail": o["detail"] if o else "",
                     "outcome_url": o.get("source_url", "") if o else ""})
    rows.sort(key=lambda r: (bool(r["outcome"]), r["expected"]))
    live = [r for r in rows if not r["outcome"] and not r["known"]]
    by_month = {}
    for r in live:
        by_month[r["expected"][:7]] = by_month.get(r["expected"][:7], 0) + 1

    out = {"generated": today,
           "open_tasks": len(live),
           "known_results": sum(1 for r in rows if r["known"]),
           "known_by_entrant": sum(1 for r in rows if r["known_kind"] == "entrant"),
           "known_by_check": sum(1 for r in rows if r["known_kind"] == "check"),
           "predictions": len(preds),
           "resolved": sum(1 for tid, o in outcomes.items() if o["outcome"] in ("failed", "succeeded") and scored(tid)),
           "sha256": locks[-1]["sha256"] if locks else "", "locks": locks,
           "models": order, "kinds": kinds, "scores": entrants,
           "next_up": [r["task_id"] for r in live if r["expected"] >= today][:8],
           "disagree": [r["task_id"] for r in sorted((r for r in live if r["spread"] is not None),
                                                    key=lambda r: -r["spread"])[:8]],
           "by_month": sorted(by_month.items()),
           "rows": rows}
    os.makedirs(os.path.dirname(SITE), exist_ok=True)
    json.dump(out, open(SITE, "w"), indent=1, ensure_ascii=False)

    # What an outside entrant needs to forecast the same trials: the design-only dossiers.
    pack = [{k: t[k] for k in ("task_id", "nct_id", "drug", "sponsor", "indication", "phase",
                               "expected_primary_completion", "source_url", "dossier")}
            for t in open_tasks(today) if t["task_id"] not in known]
    json.dump({"generated": today, "question": "Probability from 0 to 1 that the trial FAILS: its primary endpoint "
               "is not met, or it is stopped early for futility, safety or benefit-risk.", "trials": pack},
              open(OPEN_SITE, "w"), ensure_ascii=False, separators=(",", ":"))

    print(f"site files written: {len(preds)} predictions from {len(order)} entrants on {len(rows)} trials; "
          f"{out['known_results']} left out as already known; {out['resolved']} graded")
    if locks:
        print(f"fingerprint of predictions.jsonl ({locks[-1]['lines']} lines; post this somewhere public and dated):",
              locks[-1]["sha256"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--days", type=int, default=200, help="how far ahead to look for primary completion dates")
    p = sub.add_parser("predict")
    p.add_argument("--limit", type=int, default=0, help="trial run on N trials per model; saves nothing")
    p.add_argument("--phase3", action="store_true", help="only Phase 3 and Phase 2/3 trials")
    sub.add_parser("resolve")
    sub.add_parser("rule")
    e = sub.add_parser("add-entry")
    e.add_argument("file", help="CSV with the columns task_id and p_fail, and optionally reason")
    e.add_argument("--id", required=True, help="short permanent id, for example team-x")
    e.add_argument("--name", required=True, help="the name shown on the board")
    e.add_argument("--kind", choices=["ai", "team", "rule"], default="team",
                   help="ai: a model or AI system; team: human forecasters; rule: a fixed formula")
    e.add_argument("--method", default="", help="one line on how the forecasts were made")
    sub.add_parser("publish")
    args = ap.parse_args()
    {"fetch": cmd_fetch, "predict": cmd_predict, "resolve": cmd_resolve, "publish": cmd_publish,
     "rule": cmd_rule, "add-entry": cmd_add_entry}[args.cmd](args)


if __name__ == "__main__":
    main()
