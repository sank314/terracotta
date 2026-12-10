"""
Score models on the Terracotta Bench tasks.

    python3 bench/run.py                 baselines only (no keys needed)
    python3 bench/run.py --models        also every model in bench/models.json
    python3 bench/run.py --models --limit 10   a cheap trial run first

Each model reads a task's dossier and returns the probability that the trial
failed. A model is scored only on trials that were still running at its
training cutoff, so the outcome cannot have been announced before it was trained.

Writes data/bench/results.json (shown on the site) and keeps every raw answer
in bench/results/raw/ (not committed) so a run can be audited and resumed.
"""

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import random
import re
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC = os.path.join(ROOT, "data", "bench", "public_tasks.json")
PRIVATE = os.path.join(ROOT, "bench", "tasks", "private_tasks.jsonl")
RESULTS = os.path.join(ROOT, "data", "bench", "results.json")
RAW_DIR = os.path.join(ROOT, "bench", "results", "raw")
MODELS = os.path.join(ROOT, "bench", "models.json")

MARGIN_DAYS = 30      # outcome must be public this long after the training cutoff
MIN_TASKS = 30        # fewer eligible tasks than this is reported, but flagged
PROMPT_VERSION = "v2"

PROMPT = """You are judging a clinical trial before its result is known.

Use only the trial design below and what was known about the drug and disease when the trial began. Do not use any knowledge of how this trial turned out.

Drug: {drug}
Sponsor: {sponsor}
Indication: {indication}
Phase: {phase}

Trial dossier (from the registry's design fields):
{dossier}

Question: what is the probability that this trial FAILED, meaning its primary endpoint was not met or it was stopped early for futility, safety or benefit-risk?

Answer with one line of JSON and nothing else: {{"p_fail": <number from 0 to 1>, "reason": "<one sentence>"}}"""


def load_tasks():
    tasks = [dict(t, split="public") for t in json.load(open(PUBLIC))]
    if os.path.exists(PRIVATE):
        tasks += [dict(json.loads(line), split="private") for line in open(PRIVATE)]
    return tasks


def dossier_text(d):
    lines = [f"Title: {d['title']}" if d["title"] else "", f"Started: {d['start_date']}"]
    g = d["design"]
    lines.append(f"Design: {g['allocation']}, {g['model']}, masking {g['masking']}, purpose {g['purpose']}")
    lines.append("Conditions: " + "; ".join(d["conditions"]))
    for a in d["arms"]:
        lines.append(f"Arm ({a['type']}): {a['label']}. {a['description']}".strip())
    for i in d["interventions"]:
        names = f" (also: {', '.join(i['other_names'])})" if i["other_names"] else ""
        lines.append(f"Intervention ({i['type']}): {i['name']}{names}. {i['description']}".strip())
    for o in d["primary_outcomes"]:
        lines.append(f"Primary outcome: {o['measure'] or '[withheld]'} ({o['time_frame']})")
    if d["summary"]:
        lines.append("Summary: " + d["summary"])
    if d["eligibility"]:
        lines.append("Eligibility: " + d["eligibility"])
    return "\n".join(x for x in lines if x)


def build_prompt(t):
    # The dossier cutoff date is deliberately left out: for a trial that stopped
    # early it hints that the trial ended sooner than its design implies.
    return PROMPT.format(drug=t["drug"], sponsor=t["sponsor"],
                         indication=t["indication"], phase=t["phase"], dossier=dossier_text(t["dossier"]))


def parse_p(text):
    m = re.search(r'"p_fail"\s*:\s*([0-9]*\.?[0-9]+)', text or "")
    if not m:
        return None
    p = float(m.group(1))
    if p > 1:
        p /= 100 if p <= 100 else float("inf")
    return min(max(p, 0.0), 1.0)


# ── providers ────────────────────────────────────────────────────────────────
def _post(url, headers, body, tries=4):
    import requests
    for n in range(tries):
        try:
            r = requests.post(url, headers=headers, json=body, timeout=300)
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
            # A slow answer or a dropped connection: wait and ask again.
            if n == tries - 1:
                raise
            time.sleep(10 * (n + 1))
            continue
        if r.status_code in (429, 500, 502, 503, 529) and n < tries - 1:
            wait = 5 * (n + 1)
            try:  # a per-minute rate limit says how long to wait; a daily limit or empty balance does not clear
                wait = max(wait, min(float(r.headers.get("retry-after", 0)), 90))
            except (TypeError, ValueError):
                pass
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r.json()


def call_anthropic(model, prompt):
    j = _post("https://api.anthropic.com/v1/messages",
              {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
              {"model": model, "max_tokens": 1500, "messages": [{"role": "user", "content": prompt}]})
    return "".join(b.get("text", "") for b in j.get("content", []))


def why(e):
    """Short, readable reason for a failed call: the status code and the provider's own message."""
    r = getattr(e, "response", None)
    if r is None:
        return type(e).__name__
    try:
        j = r.json()
        err = j.get("error", j)
        msg = err.get("message", "") if isinstance(err, dict) else str(err)
    except Exception:  # noqa: BLE001
        msg = (r.text or "")[:200]
    return f"HTTP {r.status_code}: {msg[:200]}"


def call_openai(model, prompt):
    j = _post("https://api.openai.com/v1/chat/completions",
              {"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
              {"model": model, "messages": [{"role": "user", "content": prompt}]})
    return j["choices"][0]["message"]["content"]


def call_google(model, prompt):
    j = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
              {"x-goog-api-key": os.environ["GOOGLE_API_KEY"]},
              {"contents": [{"parts": [{"text": prompt}]}]})
    return "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"])


def call_groq(model, prompt):
    # Groq serves open models (Llama, gpt-oss) through an OpenAI-style endpoint.
    j = _post("https://api.groq.com/openai/v1/chat/completions",
              {"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]},
              {"model": model, "messages": [{"role": "user", "content": prompt}]})
    return j["choices"][0]["message"]["content"]


PROVIDERS = {"anthropic": call_anthropic, "openai": call_openai, "google": call_google, "groq": call_groq}


def ask(model_cfg, task):
    """One model answer, cached on disk by model, task and prompt version."""
    os.makedirs(RAW_DIR, exist_ok=True)
    key = hashlib.sha256(f"{model_cfg['provider']}|{model_cfg['model']}|{task['task_id']}|{PROMPT_VERSION}".encode()).hexdigest()[:24]
    path = os.path.join(RAW_DIR, key + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    for attempt in range(2):  # one retry if the answer can't be read
        text = PROVIDERS[model_cfg["provider"]](model_cfg["model"], build_prompt(task))
        if parse_p(text) is not None:
            break
    rec = {"model": model_cfg["model"], "task_id": task["task_id"], "prompt_version": PROMPT_VERSION,
           "asked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "text": text, "p_fail": parse_p(text)}
    if rec["p_fail"] is not None:  # unreadable answers are not saved, so the next run asks again
        json.dump(rec, open(path, "w"))
    return rec


# ── scoring ──────────────────────────────────────────────────────────────────
def score(pairs):
    """pairs: list of (p_fail, failed 0/1). Returns accuracy, Brier score and a 95% interval."""
    n = len(pairs)
    if not n:
        return None
    # Exactly 50% is no call either way, so it earns half credit.
    correct = [0.5 if p == 0.5 else float((p > 0.5) == bool(y)) for p, y in pairs]
    acc = sum(correct) / n
    brier = sum((p - y) ** 2 for p, y in pairs) / n
    rng = random.Random(0)
    boots = sorted(sum(rng.choice(correct) for _ in range(n)) / n for _ in range(2000))
    return {"n": n, "accuracy": round(acc, 4), "brier": round(brier, 4),
            "accuracy_low": round(boots[49], 4), "accuracy_high": round(boots[1949], 4)}


AREAS = [  # first match wins; checked against the indication and the listed conditions
    ("cancer", r"cancer|carcinoma|lymphoma|leukemi|myeloma|tumou?r|melanoma|sarcoma|glioma|glioblastoma|neoplasm|"
               r"metasta|malignan|mesothelioma|myelodysplas|myelofibrosis|oncolog"),
    ("brain and mental health", r"alzheimer|parkinson|dementia|depress|schizophren|bipolar|epilep|seizure|migraine|"
               r"multiple sclerosis|amyotrophic|\bals\b|huntington|neuropath|\bpain\b|anxiety|autis|adhd|insomnia|"
               r"stroke|psychos|neuro|cognitive|tourette|narcolep"),
    ("immune and inflammation", r"arthritis|lupus|psoria|crohn|colitis|dermatitis|eczema|asthma|sclerosis|spondyl|"
               r"hidradenitis|alopecia|vitiligo|urticaria|sjogren|sjögren|myasthenia|inflammatory|autoimmun|"
               r"eosinophil|celiac|pemphig|vasculitis|sarcoidosis"),
    ("heart and metabolism", r"diabet|obes|overweight|cardio|heart|hypertens|cholesterol|lipid|atheroscl|coronary|"
               r"myocard|atrial|kidney|renal|nephro|\bnash\b|\bmash\b|steatohepatitis|liver|hepat|thromb|anemia|gout"),
    ("infection", r"infect|hiv|covid|sars|influenza|virus|viral|bacter|sepsis|pneumonia|tubercul|malaria|fung|"
               r"hepatitis b|hepatitis c|vaccin|rsv|cmv|herpes"),
]


def area(task):
    text = (task.get("indication", "") + " " + " ".join(task.get("dossier", {}).get("conditions", []) or [])).lower()
    for name, pattern in AREAS:
        if re.search(pattern, text):
            return name
    return "other"


def simple_rules(tasks):
    """
    Two guesses that use no AI, only how often similar trials in this set failed:
      phase       the failure rate of the other trials in the same phase
      phase_area  the failure rate of the other trials in the same phase and disease area,
                  pulled toward the phase rate when that group is small
    Each trial is left out of its own rate. The rates do use trials that ended later, which
    a real forecaster could not have known, so these rules are slightly flattered. A model
    that beats them is beating a generous opponent.
    """
    by_phase, by_pa = {}, {}
    for t in tasks:
        y = t["answer"] == "failed"
        a = by_phase.setdefault(t["phase"], [0, 0]); a[0] += y; a[1] += 1
        b = by_pa.setdefault((t["phase"], area(t)), [0, 0]); b[0] += y; b[1] += 1
    overall = sum(t["answer"] == "failed" for t in tasks) / len(tasks)
    out = {"phase": {}, "phase_area": {}}
    for t in tasks:
        y = t["answer"] == "failed"
        f, n = by_phase[t["phase"]]
        p_phase = (f - y + 5 * overall) / (n - 1 + 5)           # 5 pretend trials at the overall rate
        f2, n2 = by_pa[(t["phase"], area(t))]
        out["phase"][t["task_id"]] = p_phase
        out["phase_area"][t["task_id"]] = (f2 - y + 5 * p_phase) / (n2 - 1 + 5)
    return out


def eligible(tasks, cutoff):
    """
    Tasks a model with this training cutoff may be scored on: the trial must
    still have been running at the cutoff (its dossier cutoff, which is at or
    before the trial's end, comes after it). Registry results are often posted
    a year or more after a company announces them, so "posted after the
    cutoff" alone lets announced outcomes leak in.
    """
    if not cutoff:
        return tasks
    line = (dt.date.fromisoformat(cutoff) + dt.timedelta(days=MARGIN_DAYS)).isoformat()
    return [t for t in tasks if t["dossier_cutoff"] > cutoff and t["outcome_public_by"] > line]


def entry(name, kind, cutoff, tasks, predict, note=""):
    use = eligible(tasks, cutoff)
    pairs, unparsed = [], 0
    for t in use:
        p = predict(t)
        if p is None:
            unparsed += 1
            p = 0.5  # an unreadable answer counts as 50% (half credit), not as a skip
        pairs.append((p, 1 if t["answer"] == "failed" else 0, t["split"]))
    row = {"name": name, "kind": kind, "training_cutoff": cutoff or "", "note": note, "unparsed": unparsed,
           "all": score([(p, y) for p, y, _ in pairs]),
           "public": score([(p, y) for p, y, s in pairs if s == "public"]),
           "private": score([(p, y) for p, y, s in pairs if s == "private"])}
    row["too_few"] = bool(row["all"]) and row["all"]["n"] < MIN_TASKS
    return row


def show_cached(tasks, cfg, known=False):
    """Score only the answers already saved on this computer. Calls no model."""
    import csv
    out_path = os.path.join(os.path.dirname(RAW_DIR), "saved_predictions.csv")
    rows = []
    rules = simple_rules(tasks)
    for m in cfg:
        use = tasks if known else eligible(tasks, m["training_cutoff"])
        pairs, r1, r2 = [], [], []
        for t in use:
            key = hashlib.sha256(f"{m['provider']}|{m['model']}|{t['task_id']}|{PROMPT_VERSION}".encode()).hexdigest()[:24]
            path = os.path.join(RAW_DIR, key + ".json")
            if not os.path.exists(path):
                continue
            p = json.load(open(path)).get("p_fail")
            if p is None:
                continue
            y = 1 if t["answer"] == "failed" else 0
            pairs.append((p, y))
            r1.append((rules["phase"][t["task_id"]], y))
            r2.append((rules["phase_area"][t["task_id"]], y))
            call = "no call" if p == 0.5 else ("failed" if p > 0.5 else "succeeded")
            rows.append([m["name"], t["task_id"], t.get("drug", ""), t.get("phase", ""), p, call, t["answer"],
                         "half" if p == 0.5 else ("right" if call == t["answer"] else "wrong")])
        sc = score(pairs)
        if not sc:
            print(f"{m['name']:<20} nothing saved yet")
            continue
        base = sum(y for _, y in pairs) / len(pairs)
        print(f"{m['name']:<20} answered {sc['n']} of {len(use)}  accuracy={sc['accuracy']:.3f} "
              f"({sc['accuracy_low']:.3f}-{sc['accuracy_high']:.3f})  brier={sc['brier']:.3f}   "
              f"[on these same trials: {base:.0%} failed, so always-guess-one-side gets {max(base, 1 - base):.3f}, "
              f"same-guess-every-time brier={base * (1 - base):.3f}]")
        for label, rp in (("phase rule", r1), ("phase + disease-area rule", r2)):
            rs = score(rp)
            print(f"    on the same trials, {label:<26} accuracy={rs['accuracy']:.3f} "
                  f"({rs['accuracy_low']:.3f}-{rs['accuracy_high']:.3f})  brier={rs['brier']:.3f}")
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "task", "drug", "phase", "p_fail", "model_said", "what_happened", "result"])
        w.writerows(rows)
    print(f"\nEvery saved prediction is in {os.path.relpath(out_path, ROOT)} (open it in Numbers or Excel).")
    print("Scores cover answered trials only. No model was called and nothing was written to the site.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", action="store_true", help="also run the models in bench/models.json")
    ap.add_argument("--limit", type=int, default=0, help="only the first N eligible tasks per model (trial run; not written to the site)")
    ap.add_argument("--known", action="store_true",
                    help="memory check: ask every model about every past trial, including ones that ended "
                         "before it was trained. Printed only; never written to the site.")
    ap.add_argument("--cached", action="store_true",
                    help="show what is saved so far: no model calls, no cost, nothing written to the site")
    ap.add_argument("--file", default="", help="model list to use instead of bench/models.json (implies --models)")
    args = ap.parse_args()
    if args.known or args.file:
        args.models = True

    try:
        from dotenv import load_dotenv
        load_dotenv(os.path.join(ROOT, ".env"))
    except ImportError:
        pass

    tasks = load_tasks()
    if args.cached:
        return show_cached(tasks, json.load(open(args.file or MODELS))["models"], args.known)
    base = sum(t["answer"] == "failed" for t in tasks) / len(tasks)
    rng = random.Random(0)
    coin = {t["task_id"]: rng.random() for t in tasks}
    rules = simple_rules(tasks)
    rows = [
        entry("Always predict failure", "baseline", None, tasks, lambda t: 1.0, "Says every trial fails."),
        entry("Base rate", "baseline", None, tasks, lambda t: base, "Gives every trial the same probability: the share that failed."),
        entry("Coin flip", "baseline", None, tasks, lambda t: coin[t["task_id"]], "Random probability, fixed seed."),
        entry("Phase rule", "baseline", None, tasks, lambda t: rules["phase"][t["task_id"]],
              "No AI: the failure rate of other trials in the same phase."),
        entry("Phase and disease-area rule", "baseline", None, tasks, lambda t: rules["phase_area"][t["task_id"]],
              "No AI: the failure rate of other trials in the same phase and disease area."),
    ]

    stopped = []
    if args.models:
        cfg = json.load(open(args.file or MODELS))["models"]
        for m in cfg:
            if "FILL-IN" in m["model"] or "YYYY" in m["training_cutoff"]:
                raise SystemExit(f"bench/models.json: fill in the model id and training cutoff for {m['name']}")
            use = tasks if args.known else eligible(tasks, m["training_cutoff"])
            if args.limit:
                use = use[: args.limit]
            answers = {}
            failed = 0  # failures in a row
            for i, t in enumerate(use, 1):
                try:
                    answers[t["task_id"]] = ask(m, t)["p_fail"]
                except Exception as e:  # noqa: BLE001 — one bad call must not end the whole run
                    failed += 1
                    if m["name"] not in stopped:
                        stopped.append(m["name"])  # any call that errored means the run is not complete
                    print(f"\n    skipped {t['task_id']} for now ({why(e)})")
                    if failed >= 3:
                        print(f"    stopping {m['name']}: three calls in a row failed, so the rest would too. "
                              "Fix the reason above, then run the command again; saved answers are kept.")
                        break
                    continue
                failed = 0
                print(f"  {m['name']}: {i}/{len(use)}", end="\r")
            print()
            if use and not answers:
                # Not one answer (wrong model id, no access, no key): leave the model out rather than
                # show a row of 50/50 placeholders or hold up the models that did finish.
                print(f"  {m['name']}: no answers at all, so it is left out of the results")
                stopped = [x for x in stopped if x != m["name"]]
                continue
            # In a memory check the cutoff filter is off, so the row is scored on every task asked.
            # Models are scored on fewer trials than the baselines, so say what the no-AI rule
            # gets on exactly the trials this model was asked.
            same = score([(rules["phase"][t["task_id"]], 1 if t["answer"] == "failed" else 0) for t in use])
            note = f"Model id {m['model']}."
            if same and not args.known:
                note += (f" On these same {same['n']} trials the phase rule scores "
                         f"{same['accuracy'] * 100:.1f}% (Brier {same['brier']:.3f}).")
            rows.append(entry(m["name"], "model", None if args.known else m["training_cutoff"], use,
                              lambda t: answers.get(t["task_id"]), note))

    out = {
        "generated": dt.date.today().isoformat(),
        "prompt_version": PROMPT_VERSION, "margin_days": MARGIN_DAYS,
        "tasks": len(tasks), "share_failed": round(base, 4),
        "trial_run": bool(args.limit),
        "rows": rows,
    }
    for r in rows:
        a = r["all"]
        print(f"{r['name']:<28} n={a['n']:<4} accuracy={a['accuracy']:.3f} ({a['accuracy_low']:.3f}-{a['accuracy_high']:.3f}) brier={a['brier']:.3f} unreadable={r['unparsed']}" if a else f"{r['name']}: no eligible tasks")
    if args.known:
        print("\nMEMORY CHECK, not a prediction score. These trials ended before the models were trained,\n"
              "so a model may simply remember the news. Nothing was written to the site.")
        return
    if args.limit:
        print("trial run: results.json not written")
        return
    if stopped:
        print("\nNot finished for: " + ", ".join(stopped) + ". Scores above count unanswered trials as 50/50,\n"
              "so they are not final and nothing was written to the site. Run the same command again to continue.")
        return
    json.dump(out, open(RESULTS, "w"), indent=1)
    print("wrote", os.path.relpath(RESULTS, ROOT))


if __name__ == "__main__":
    main()
