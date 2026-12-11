"""
Experiment: does Terracotta's data make a model better at calling trials?

Each clean past trial is asked twice of the same model:
  baseline   the normal prompt (already saved by bench/run.py)
  with data  the same prompt plus up to five similar earlier trials from our data:
             failures from the Failure Atlas and successes from the past-trials set

A reference case is used only if (1) it is a different drug and a different trial,
and (2) its outcome was public before the date the test trial's dossier was frozen.
So the model is shown nothing a person could not have looked up at that time.

    python3 bench/experiments/reference_cases.py            ask what is missing (stops by itself on a rate limit)
    python3 bench/experiments/reference_cases.py --show     scores so far, no model calls
    python3 bench/experiments/reference_cases.py --seconds 150   stop after about 150 seconds
    python3 bench/experiments/reference_cases.py --deep     the second version: deep cases, matched failures and successes

Answers are cached in bench/results/raw under their own prompt version, so a rerun continues.
"""

import argparse
import csv
import hashlib
import json
import os
import random
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import run  # noqa: E402

VERSION = "v2+refs1"
MODEL = {"name": "gpt-oss-120b", "provider": "groq", "model": "openai/gpt-oss-120b", "training_cutoff": "2024-06-30"}
ATLAS = os.path.join(run.ROOT, "data", "failures.csv")
STOP = set("a an and the of in with for to or on by at from as is disease disorder syndrome patients participants "
           "subjects adult adults study trial chronic acute type stage advanced moderate severe mild "
           "treatment therapy primary secondary due associated related".split())


def words(s):
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if len(w) > 2 and w not in STOP}


def reference_pool(tasks):
    """Every past case we could show: Atlas failures and past-trial successes, each with the date it became public."""
    pool = []
    for r in csv.DictReader(open(ATLAS, encoding="utf-8")):
        public = r["outcome_public_by"] or (r["year"] + "-12-31" if r["year"] else "")
        if not public:
            continue
        pool.append({"nct": r["nct_id"], "drug": r["drug"], "indication": r["indication"], "phase": r["phase"],
                     "public": public, "outcome": "FAILED", "detail": (r["failure_type"] or "").split(":")[0],
                     "target": r["target"]})
    for t in tasks:
        if t["answer"] == "succeeded":
            pool.append({"nct": t["task_id"].split("-", 1)[1], "drug": t["drug"], "indication": t["indication"],
                         "phase": t["phase"], "public": t["outcome_public_by"], "outcome": "SUCCEEDED",
                         "detail": "Primary endpoint met", "target": ""})
    for c in pool:
        c["iw"], c["dw"] = words(c["indication"]), words(c["drug"])
    return pool


def references(t, pool, k=5):
    nct = t["task_id"].split("-", 1)[1]
    iw, dw = words(t["indication"]), words(t["drug"])
    scored = []
    for c in pool:
        if c["nct"] == nct or (c["dw"] & dw) or not c["public"] < t["dossier_cutoff"]:
            continue  # same trial, same drug, or not yet public at the time
        both = len(iw & c["iw"])
        if not both:
            continue
        sim = both / len(iw | c["iw"]) + (0.15 if c["phase"] == t["phase"] else 0)
        scored.append((sim, c["public"], c))
    scored.sort(key=lambda x: (-x[0], x[1]), reverse=False)
    return [c for _, _, c in scored[:k]]


def prompt(t, refs):
    base = run.build_prompt(t)
    if not refs:
        return base
    lines = ["Reference cases: earlier trials in related conditions whose outcomes were already public. They are other "
             "drugs, not this one. The reference set holds many more failures than successes, so do not treat the mix "
             "below as a base rate; use the cases only for what they say about this disease and this kind of drug."]
    for c in refs:
        tgt = f", target {c['target']}" if c["target"] else ""
        lines.append(f"- {c['drug']} in {c['indication']} ({c['phase'] or 'phase not recorded'}{tgt}): "
                     f"{c['outcome']}. {c['detail']}. Public by {c['public'][:7]}.")
    marker = "Question: what is the probability"
    return base.replace(marker, "\n".join(lines) + "\n\n" + marker, 1)


# ── deep cases (data/atlas_deep.jsonl) ───────────────────────────────────────
DEEP = os.path.join(run.ROOT, "data", "atlas_deep.jsonl")
DEEP_VERSION = "v2+deep1"
ORGANS = set("prostate breast lung colorectal colon rectal gastric stomach pancreatic pancreas liver hepatocellular "
             "kidney renal bladder urothelial ovarian cervical endometrial uterine melanoma skin glioblastoma glioma brain "
             "head neck esophageal thyroid myeloma lymphoma leukemia sarcoma mesothelioma biliary".split())


def related(a, b):
    both = a & b
    if not both:
        return 0.0
    oa, ob = a & ORGANS, b & ORGANS
    if oa and ob and not (oa & ob):
        return 0.0
    if (oa or ob) and not (oa & ob) and both <= {"cancer", "carcinoma", "metastatic", "tumor", "tumors", "neoplasms", "cell"}:
        return 0.0
    return len(both) / len(a | b)


def deep_pool():
    path = DEEP if os.path.exists(DEEP) else os.path.join(run.RAW_DIR, "_atlas_deep.jsonl")  # a copy placed beside the cache
    pool = [json.loads(line) for line in open(path, encoding="utf-8")]
    for c in pool:
        c["iw"], c["dw"] = words(c["indication"]), words(c["drug"])
    return pool


def deep_references(t, pool, per_side=3):
    """The most similar earlier failures and the most similar earlier successes, the same number of each where we have them."""
    nct = t["task_id"].split("-", 1)[1]
    iw, dw = words(t["indication"]), words(t["drug"])
    sides = {"failed": [], "succeeded": []}
    for c in pool:
        if c["nct_id"] == nct or (c["dw"] & dw) or not c["public_by"] or not c["public_by"] < t["dossier_cutoff"]:
            continue
        sim = related(iw, c["iw"])
        if sim < 0.3:
            continue
        sides[c["outcome"]].append((sim + (0.15 if c["phase"] == t["phase"] else 0), c["public_by"], c["case_id"], c))
    out = []
    for side in sides.values():
        side.sort(key=lambda x: (-x[0], x[1], x[2]))
        out += [c for *_, c in side[:per_side]]
    return out


def deep_line(c):
    d = c.get("design") or {}
    bits = [c["phase"] or "phase not recorded"]
    if c.get("target"):
        bits.append("target " + c["target"])
    if d.get("comparator"):
        bits.append("versus " + d["comparator"])
    if d.get("enrollment"):
        bits.append(f"{d['enrollment']} participants")
    if d.get("endpoint_kind") and d["endpoint_kind"] != "other":
        bits.append("endpoint: " + d["endpoint_kind"])
    if c["outcome"] == "failed":
        k = c.get("kind_of_failure") or {"label": c.get("failure_type", ""), "basis": c.get("stated_reason", "")}
        result = f"FAILED. {k['label']}. {k['basis'][:230]}"
    else:
        result = f"SUCCEEDED. {c.get('primary_result', '')[:230]}"
    return f"- {c['drug']} in {c['indication']} ({'; '.join(bits)}): {result} Public by {c['public_by'][:7]}."


def deep_prompt(t, refs):
    base = run.build_prompt(t)
    if not refs:
        return base
    lines = ["Reference cases: earlier trials of OTHER drugs in related conditions, with outcomes that were already public. "
             "They were picked as the most similar failures and the most similar successes, so the mix below is not a base "
             "rate. Use them for what they show about this disease, this kind of drug and this kind of endpoint."]
    lines += [deep_line(c) for c in refs]
    marker = "Question: what is the probability"
    return base.replace(marker, "\n".join(lines) + "\n\n" + marker, 1)


def path_for(version, t):
    key = hashlib.sha256(f"{MODEL['provider']}|{MODEL['model']}|{t['task_id']}|{version}".encode()).hexdigest()[:24]
    return os.path.join(run.RAW_DIR, key + ".json")


def saved(version, t):
    p = path_for(version, t)
    return json.load(open(p)).get("p_fail") if os.path.exists(p) else None


def paired_report(use, version, refs_for):
    rows = []
    for t in use:
        a, b = saved(run.PROMPT_VERSION, t), saved(version, t)
        if a is not None and b is not None:
            rows.append((t, a, b, 1 if t["answer"] == "failed" else 0))
    if not rows:
        print("no trial has both answers yet")
        return
    A, B = run.score([(a, y) for _, a, _, y in rows]), run.score([(b, y) for _, _, b, y in rows])
    rules = run.simple_rules(run.load_tasks())
    R = run.score([(rules["phase"][t["task_id"]], y) for t, _, _, y in rows])
    credit = lambda p, y: 0.5 if p == 0.5 else float((p > 0.5) == bool(y))  # noqa: E731
    better = sum(credit(b, y) > credit(a, y) for _, a, b, y in rows)
    worse = sum(credit(b, y) < credit(a, y) for _, a, b, y in rows)
    # How often would a gap this size in Brier score appear by chance? Resample the trials.
    rng = random.Random(7)
    d = [(a - y) ** 2 - (b - y) ** 2 for _, a, b, y in rows]  # positive = the data helped on that trial
    boots = sorted(sum(rng.choice(d) for _ in d) / len(d) for _ in range(4000))
    lo, hi = boots[100], boots[3899]
    print(f"trials with both answers: {len(rows)} of {len(use)}"
          f"   (with a reference case shown: {sum(1 for t, *_ in rows if refs_for(t))})")
    print(f"  baseline            accuracy={A['accuracy']:.3f} ({A['accuracy_low']:.3f}-{A['accuracy_high']:.3f})  brier={A['brier']:.3f}")
    print(f"  with Terracotta data accuracy={B['accuracy']:.3f} ({B['accuracy_low']:.3f}-{B['accuracy_high']:.3f})  brier={B['brier']:.3f}")
    print(f"  phase rule, no AI   accuracy={R['accuracy']:.3f}  brier={R['brier']:.3f}")
    print(f"  calls that flipped: {better} from wrong to right, {worse} from right to wrong")
    print(f"  Brier improvement: {sum(d) / len(d):+.4f}  (95% range {lo:+.4f} to {hi:+.4f}; "
          f"{'does not include zero' if lo > 0 or hi < 0 else 'includes zero, so not yet a clear effect'})")
    print(f"  average p_fail: baseline {sum(a for _, a, _, _ in rows) / len(rows):.3f}, "
          f"with data {sum(b for _, _, b, _ in rows) / len(rows):.3f}; share that failed {sum(y for *_, y in rows) / len(rows):.3f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--deep", action="store_true", help="use the deep cases (data/atlas_deep.jsonl) instead of the plain ones")
    ap.add_argument("--seconds", type=int, default=0, help="stop asking after about this many seconds")
    args = ap.parse_args()
    try:
        from dotenv import load_dotenv
        load_dotenv(os.path.join(run.ROOT, ".env"))
    except ImportError:
        pass
    tasks = run.load_tasks()
    use = run.eligible(tasks, MODEL["training_cutoff"])
    if args.deep:
        pool, version = deep_pool(), DEEP_VERSION
        refs_for = lambda t: deep_references(t, pool)  # noqa: E731
        make = lambda t: deep_prompt(t, refs_for(t))  # noqa: E731
    else:
        pool, version = reference_pool(tasks), VERSION
        refs_for = lambda t: references(t, pool)  # noqa: E731
        make = lambda t: prompt(t, refs_for(t))  # noqa: E731
    todo = [t for t in use if saved(version, t) is None]
    print(f"[{'deep cases' if args.deep else 'plain cases'}] {len(use)} clean trials; "
          f"{len(use) - len(todo)} already answered with data, {len(todo)} to go")
    if not args.show and todo:
        os.makedirs(run.RAW_DIR, exist_ok=True)
        start, failed, done = time.time(), 0, 0
        for t in todo:
            if args.seconds and time.time() - start > args.seconds:
                print(f"time budget reached after {done} new answers")
                break
            try:
                text = run.PROVIDERS[MODEL["provider"]](MODEL["model"], make(t))
            except Exception as e:  # noqa: BLE001
                failed += 1
                print(f"skipped {t['task_id']} ({run.why(e)[:150]})")
                if failed >= 3:
                    print("three calls in a row failed; stopping. Run again later to continue.")
                    break
                continue
            failed = 0
            p = run.parse_p(text)
            if p is None:
                continue
            json.dump({"model": MODEL["model"], "task_id": t["task_id"], "prompt_version": version,
                       "asked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "text": text, "p_fail": p},
                      open(path_for(version, t), "w"))
            done += 1
        print(f"{done} new answers saved")
    paired_report(use, version, refs_for)


if __name__ == "__main__":
    main()
