"""
Build the time-locked benchmark tasks.

Each task asks one question about one Phase 2 or 3 trial: did it fail or
succeed on its primary endpoint? The dossier holds only what the registry
record said about the trial's design. Nothing about its status, enrollment
reached, stop reason, completion dates or results is included.

usage: python3 bench/build_tasks.py RAW_DIR[,RAW_DIR...]

RAW_DIR holds one <NCT id>.json per trial as saved by pipeline/atlas/refetch.py
(the raw downloads are not committed). Outputs:

  data/bench/public_tasks.json    30 public tasks, answers included
  bench/tasks/private_tasks.jsonl the rest, answers included; never publish
  data/bench/summary.json         counts shown on the site
"""

import csv
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CANDIDATES = os.path.join(ROOT, "data", "benchmark_candidates.csv")
PUBLIC_OUT = os.path.join(ROOT, "data", "bench", "public_tasks.json")
SUMMARY_OUT = os.path.join(ROOT, "data", "bench", "summary.json")
PRIVATE_OUT = os.path.join(ROOT, "bench", "tasks", "private_tasks.jsonl")

PUBLIC_N = 30
# Public tasks come from outcomes that were public by this date; the newest
# outcomes stay private because they are the ones models cannot have seen.
PUBLIC_BEFORE = "2026-06-30"

# Registry text is sometimes edited after a trial ends. Any field that mentions
# how the trial went is dropped from the dossier and the task is flagged.
LEAK = re.compile(
    r"terminat|discontinu|futil|halted|stopped early|early stop|did not meet|failed to meet|"
    r"not met|was met|met (its|the) primary|withdrawn|lack of efficacy|interim analysis showed|"
    r"results (showed|demonstrated|indicate)|no longer (enrolling|recruiting)|study was closed",
    re.I,
)


def clean(text, limit):
    text = re.sub(r"\\([\[\]<>*_])", r"\1", text or "")
    text = re.sub(r"[ \t]+", " ", text).strip()
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " …"


def dossier(study):
    ps = study["protocolSection"]
    ident = ps.get("identificationModule", {})
    design = ps.get("designModule", {})
    info = design.get("designInfo", {}) or {}
    arms = ps.get("armsInterventionsModule", {}) or {}
    flags = []

    def safe(name, text, limit):
        text = clean(text, limit)
        if text and LEAK.search(text):
            flags.append(name)
            return ""
        return text

    return {
        "title": safe("title", ident.get("officialTitle") or ident.get("briefTitle", ""), 400),
        "acronym": ident.get("acronym", ""),
        "start_date": (ps.get("statusModule", {}).get("startDateStruct") or {}).get("date", ""),
        "design": {
            "allocation": info.get("allocation", ""),
            "model": info.get("interventionModel", ""),
            "masking": (info.get("maskingInfo") or {}).get("masking", ""),
            "purpose": info.get("primaryPurpose", ""),
        },
        "conditions": (ps.get("conditionsModule", {}) or {}).get("conditions", [])[:6],
        "arms": [
            {"label": safe("arm label", a.get("label", ""), 120), "type": a.get("type", ""),
             "description": safe("arm description", a.get("description", ""), 400)}
            for a in (arms.get("armGroups") or [])[:8]
        ],
        "interventions": [
            {"type": i.get("type", ""), "name": clean(i.get("name", ""), 120),
             "other_names": (i.get("otherNames") or [])[:4],
             "description": safe("intervention description", i.get("description", ""), 300)}
            for i in (arms.get("interventions") or [])[:8]
        ],
        "primary_outcomes": [
            {"measure": safe("primary outcome", o.get("measure", ""), 300),
             "time_frame": safe("time frame", o.get("timeFrame", ""), 120)}
            for o in ((ps.get("outcomesModule", {}) or {}).get("primaryOutcomes") or [])[:4]
        ],
        "summary": safe("summary", (ps.get("descriptionModule", {}) or {}).get("briefSummary", ""), 1200),
        "eligibility": safe("eligibility", (ps.get("eligibilityModule", {}) or {}).get("eligibilityCriteria", ""), 1500),
    }, flags


def main():
    raw_dirs = sys.argv[1].split(",")
    tasks, skipped = [], 0
    for row in csv.DictReader(open(CANDIDATES, newline="", encoding="utf-8")):
        if not row["case_id"].startswith(("TC-R-", "TC-C-")):
            skipped += 1  # FDA letters: every one is a rejection, so there is nothing to predict against
            continue
        nct = row["case_id"].split("-")[-1]
        path = next((os.path.join(d, nct + ".json") for d in raw_dirs if os.path.exists(os.path.join(d, nct + ".json"))), None)
        if not path:
            raise SystemExit(f"no raw record for {nct}")
        doc, flags = dossier(json.load(open(path))["study"])
        tasks.append({
            "task_id": "TB-" + nct,
            "question": "Did this trial fail (primary endpoint not met, or stopped early for futility, "
                        "safety or benefit-risk) or succeed (a primary endpoint met)?",
            "drug": row["drug"], "sponsor": row["sponsor"], "indication": row["indication"], "phase": row["phase"],
            "dossier": doc,
            "dossier_cutoff": row["dossier_cutoff"],
            "outcome_public_by": row["outcome_public_by"],
            "answer": row["outcome"],
            "what_happened": row["what_happened"],
            "source_url": row["source_url"],
            "redacted_fields": flags,
        })

    # Public sample: balanced, and picked by hash so nobody chose the easy ones.
    def order(t):
        return hashlib.sha256(t["task_id"].encode()).hexdigest()

    older = sorted((t for t in tasks if t["outcome_public_by"] <= PUBLIC_BEFORE), key=order)
    public = [t for t in older if t["answer"] == "failed"][: PUBLIC_N // 2] + \
             [t for t in older if t["answer"] == "succeeded"][: PUBLIC_N // 2]
    public_ids = {t["task_id"] for t in public}
    public.sort(key=lambda t: t["outcome_public_by"], reverse=True)
    private = [t for t in tasks if t["task_id"] not in public_ids]

    os.makedirs(os.path.dirname(PUBLIC_OUT), exist_ok=True)
    os.makedirs(os.path.dirname(PRIVATE_OUT), exist_ok=True)
    json.dump(public, open(PUBLIC_OUT, "w"), indent=1, ensure_ascii=False)
    with open(PRIVATE_OUT, "w") as f:
        for t in private:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    summary = {
        "tasks": len(tasks),
        "failed": sum(t["answer"] == "failed" for t in tasks),
        "succeeded": sum(t["answer"] == "succeeded" for t in tasks),
        "public": len(public), "private": len(private),
        "outcome_public_from": min(t["outcome_public_by"] for t in tasks),
        "outcome_public_to": max(t["outcome_public_by"] for t in tasks),
        "after_2026_06_30": sum(t["outcome_public_by"] > "2026-06-30" for t in tasks),
        "with_redactions": sum(bool(t["redacted_fields"]) for t in tasks),
        "fda_letters_left_out": skipped,
    }
    json.dump(summary, open(SUMMARY_OUT, "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
