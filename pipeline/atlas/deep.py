"""
Build the deep case file: every failure in the Atlas and every success control,
each expanded from its public registry record into the facts a forecaster would
want: the bet, the design, what happened in numbers, the kind of failure, the
warning signs that were visible beforehand, and the closest matched case with
the opposite outcome.

    python3 pipeline/atlas/deep.py RAW_DIR [RAW_DIR ...]

RAW_DIR holds one NCT########.json per trial, as saved by refetch.py
({"study": <ClinicalTrials.gov v2 record>, "epmc": [linked papers]}).
Writes data/atlas_deep.jsonl and prints a coverage report.

Everything here is computed from the registry record and from the other cases
in the file. Nothing is written by a person or a model, and nothing is expert
reviewed. Biological mechanism is deliberately left empty: it needs an expert.
"""

import csv
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parse  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FAILS = os.path.join(ROOT, "data", "failures.csv")
CTRLS = os.path.join(ROOT, "data", "controls.csv")
OUT = os.path.join(ROOT, "data", "atlas_deep.jsonl")
g = parse.g

STOP = set("a an and the of in with for to or on by at from as is disease disorder syndrome patients participants "
           "subjects adult adults study trial chronic acute type stage advanced moderate severe mild active "
           "treatment therapy primary secondary due associated related previously untreated".split())
HIGH_PLACEBO = re.compile(r"depress|anxiety|schizophren|bipolar|pain|migraine|fibromyalg|irritable bowel|"
                          r"functional dyspepsia|insomnia|restless legs|menopaus|hot flash|overactive bladder|"
                          r"premature ejaculation|tinnitus|chronic cough|pruritus|\bptsd\b|autis|adhd", re.I)
ENDPOINT_KINDS = [
    ("survival", r"overall survival|progression[- ]free|event[- ]free|disease[- ]free|time to (death|progression|event|first)|"
                 r"mortality|death"),
    ("response rate", r"response rate|objective response|complete response|remission|responder|proportion of (participants|patients|subjects)|"
                      r"percentage of (participants|patients|subjects)|clear(ance)? "),
    ("clinical event", r"hospitali|exacerbation|relapse|recurrence|stroke|infarction|major adverse|fracture|seizure frequency|"
                       r"attack|episodes?\b|bleeding"),
    ("symptom or function scale", r"scale|score|questionnaire|index|inventory|rating|\bvas\b|6[- ]minute|walk|fev1|\bfvc\b|"
                                  r"quality of life|adas|cdr|madrs|hamd|ham-d|panss|easi|pasi|das28|acr ?20|updrs|edss"),
    ("lab or biomarker", r"hba1c|ldl|cholesterol|level|concentration|viral load|\bbmd\b|density|egfr|proteinuria|albumin|"
                         r"blood pressure|weight|\bbmi\b|volume|biomarker|glucose|platelet|hemoglobin|titer"),
]


ORGANS = set("prostate breast lung colorectal colon rectal gastric stomach pancreatic pancreas liver hepatocellular "
             "kidney renal bladder urothelial ovarian cervical endometrial uterine melanoma skin glioblastoma glioma brain "
             "head neck esophageal thyroid myeloma lymphoma leukemia sarcoma mesothelioma biliary".split())


def related(a, b):
    """How alike two conditions are, 0 to 1. Two cancers of different organs are not alike."""
    both = a & b
    if not both:
        return 0.0
    oa, ob = a & ORGANS, b & ORGANS
    if oa and ob and not (oa & ob):
        return 0.0
    if (oa or ob) and not (oa & ob) and both <= {"cancer", "carcinoma", "metastatic", "tumor", "tumors", "neoplasms", "cell"}:
        return 0.0
    return len(both) / len(a | b)


def words(s):
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if len(w) > 2 and w not in STOP}


def months(a, b):
    try:
        y1, m1 = int(a[:4]), int(a[5:7] or 1)
        y2, m2 = int(b[:4]), int(b[5:7] or 1)
        return (y2 - y1) * 12 + (m2 - m1)
    except (ValueError, TypeError):
        return None


def endpoint_kind(text):
    for name, pattern in ENDPOINT_KINDS:
        if re.search(pattern, text or "", re.I):
            return name
    return "other"


def comparator(arms):
    types = {a.get("type", "") for a in arms}
    labels = " ".join((a.get("label", "") + " " + a.get("description", "")) for a in arms)
    if "PLACEBO_COMPARATOR" in types or "SHAM_COMPARATOR" in types or re.search(r"placebo|sham|vehicle", labels, re.I):
        return "placebo"
    if "ACTIVE_COMPARATOR" in types:
        return "active drug"
    if "NO_INTERVENTION" in types:
        return "no treatment"
    return "none (single group)" if len(arms) <= 1 else "other arms of the same drug"


def design_of(s):
    ps = s["protocolSection"]
    d = ps.get("designModule", {})
    info = d.get("designInfo", {})
    arms = g(ps, "armsInterventionsModule", "armGroups", default=[]) or []
    prim = g(ps, "outcomesModule", "primaryOutcomes", default=[]) or []
    st = ps["statusModule"]
    start = g(st, "startDateStruct", "date", default="")
    pc = g(st, "primaryCompletionDateStruct", "date", default="")
    locs = g(ps, "contactsLocationsModule", "locations", default=[]) or []
    el = ps.get("eligibilityModule", {})
    endpoints = [{"measure": o.get("measure", ""), "time_frame": o.get("timeFrame", ""),
                  "kind": endpoint_kind(o.get("measure", ""))} for o in prim[:4]]
    return {
        "allocation": (info.get("allocation") or "").replace("_", " ").lower(),
        "masking": (g(info, "maskingInfo", "masking", default="") or "").replace("_", " ").lower(),
        "model": (info.get("interventionModel") or "").replace("_", " ").lower(),
        "comparator": comparator(arms), "arms": len(arms),
        "enrollment": g(d, "enrollmentInfo", "count", default=None),
        "start": start, "primary_completion": pc, "planned_months": months(start, pc),
        "primary_endpoints": endpoints, "n_primary_endpoints": len(prim),
        "endpoint_kind": endpoints[0]["kind"] if endpoints else "other",
        "sites": len(locs), "countries": len({l.get("country") for l in locs if l.get("country")}),
        "ages": " to ".join(x for x in (el.get("minimumAge", ""), el.get("maximumAge", "")) if x),
    }


def numbers_of(s):
    """What the registry's results section says happened on the primary endpoint."""
    rs = s.get("resultsSection") or {}
    out = {"primary": [], "dropout": None, "serious_adverse_events": []}
    for o in g(rs, "outcomeMeasuresModule", "outcomeMeasures", default=[]) or []:
        if o.get("type") != "PRIMARY":
            continue
        titles = {x["id"]: x.get("title", "") for x in o.get("groups", [])}
        arms = []
        for c in (o.get("classes") or [])[:1]:
            for cat in (c.get("categories") or [])[:1]:
                for m in cat.get("measurements", []):
                    arms.append({"arm": titles.get(m.get("groupId"), ""), "value": m.get("value", ""),
                                 "spread": m.get("spread", ""), "low": m.get("lowerLimit", ""), "high": m.get("upperLimit", "")})
        tests = []
        for a in o.get("analyses") or []:
            tests.append({"p_value": a.get("pValue", ""), "method": a.get("statisticalMethod", ""),
                          "estimate": a.get("paramType", ""), "value": a.get("paramValue", ""),
                          "ci_low": a.get("ciLowerLimit", ""), "ci_high": a.get("ciUpperLimit", ""),
                          "test_type": (a.get("nonInferiorityType") or "").replace("_", " ").lower()})
        out["primary"].append({"measure": o.get("title", ""), "unit": o.get("unitOfMeasure", ""),
                               "statistic": (o.get("paramType") or "").replace("_", " ").lower(),
                               "time_frame": o.get("timeFrame", ""), "arms": arms[:6], "tests": tests[:4]})
        if len(out["primary"]) >= 3:
            break
    started = completed = 0
    for p in (g(rs, "participantFlowModule", "periods", default=[]) or [])[:1]:
        for m in p.get("milestones", []):
            n = sum(int(a["numSubjects"]) for a in m.get("achievements", []) if str(a.get("numSubjects", "")).isdigit())
            if m.get("type") == "STARTED":
                started = n
            elif m.get("type") == "COMPLETED":
                completed = n
    if started and completed:  # a trial stopped early often reports nobody as "completed"; that is not dropout
        out["dropout"] = {"started": started, "completed": completed,
                          "pct_not_completed": round(100 * (started - completed) / started, 1)}
    ae = rs.get("adverseEventsModule") or {}
    for grp in (ae.get("eventGroups") or [])[:6]:
        if grp.get("seriousNumAtRisk"):
            out["serious_adverse_events"].append({"arm": grp.get("title", ""), "affected": grp.get("seriousNumAffected"),
                                                  "at_risk": grp.get("seriousNumAtRisk"),
                                                  "deaths": grp.get("deathsNumAffected")})
    return out


def kind_of_failure(row, s, nums):
    """A plain reading of how it failed, from the stop reason or the primary p-value. Not a mechanism."""
    why = g(s, "protocolSection", "statusModule", "whyStopped", default="") or ""
    ft = row.get("failure_type", "")
    if ft.startswith("Stopped early"):
        label = {"Stopped early: futility or lack of efficacy": "Stopped early because the drug was not working",
                 "Stopped early: safety": "Stopped early for safety",
                 "Stopped early: unfavorable benefit-risk": "Stopped early: harms outweighed benefits",
                 "Stopped early: efficacy and safety": "Stopped early for lack of effect and safety"}.get(ft, ft)
        return {"label": label, "basis": f'Sponsor\'s stated reason: "{why.strip()}"' if why else "Registry status"}
    ps = []
    for o in nums["primary"]:
        for t in o["tests"]:
            pv = parse.pval(t["p_value"])
            if pv:
                ps.append((pv[1], pv[0], o["measure"], t))
    if not ps:
        return {"label": "Primary endpoint not met", "basis": row.get("stated_failure_reason", "")[:300]}
    p, op, measure, t = min(ps, key=lambda x: x[0])
    if p < 0.05:
        label = "A significant result on one analysis, but the primary endpoint as defined was not met"
    elif p < 0.15:
        label = "Narrow miss: a trend toward benefit that did not reach significance"
    elif p < 0.5:
        label = "Weak signal: some separation from control, far from significance"
    else:
        label = "No sign of an effect: the drug and the control looked the same"
    est = f"; {t['estimate']} {t['value']}" + (f" ({t['ci_low']} to {t['ci_high']})" if t["ci_low"] else "") if t["value"] else ""
    return {"label": label, "basis": f"Best primary analysis p{op}{p:g} on \"{measure[:110]}\"{est}"}


def warning_signs(c, earlier_ind, earlier_tgt):
    """Only things that could be seen before the trial read out."""
    d, out = c["design"], []
    f_ind = [e for e in earlier_ind if e["outcome"] == "failed"]
    s_ind = [e for e in earlier_ind if e["outcome"] == "succeeded"]
    if len(f_ind) >= 3 and len(f_ind) >= 2 * max(len(s_ind), 1):
        out.append({"sign": f"{len(f_ind)} earlier trials in this condition in our file had already failed"
                            f"{' and none had succeeded' if not s_ind else f', against {len(s_ind)} that succeeded'}",
                    "basis": "; ".join(f"{e['drug']} ({e['public'][:4]})" for e in f_ind[:4])})
    f_tgt = [e for e in earlier_tgt if e["outcome"] == "failed"]
    if f_tgt:
        out.append({"sign": f"The same drug target had already failed {len(f_tgt)} time{'s' if len(f_tgt) > 1 else ''} in a related condition",
                    "basis": "; ".join(f"{e['drug']} in {e['indication']} ({e['public'][:4]})" for e in f_tgt[:3])})
    n, ph = d["enrollment"] or 0, c["phase"]
    if ("3" in ph and n and n < 200) or (ph == "Phase 2" and n and n < 60):
        out.append({"sign": f"Small for a {ph} trial ({n} participants), so a real but modest effect could be missed",
                    "basis": "Enrollment in the registry record"})
    if d["comparator"].startswith("none"):
        out.append({"sign": "No control arm, so the result has nothing to be compared against", "basis": "Registry arms"})
    if d["masking"] in ("none", "") and d["endpoint_kind"] == "symptom or function scale":
        out.append({"sign": "Open label with a symptom or function score as the endpoint, which is open to bias",
                    "basis": "Registry masking and primary outcome"})
    if HIGH_PLACEBO.search(c["indication"]) and d["comparator"] == "placebo":
        out.append({"sign": "A condition where placebo groups often improve a lot, which makes a drug effect hard to show",
                    "basis": "General knowledge about this kind of condition, not from this record"})
    if d["n_primary_endpoints"] >= 3:
        out.append({"sign": f"{d['n_primary_endpoints']} primary endpoints, which splits the statistical power",
                    "basis": "Registry primary outcomes"})
    if d["comparator"] == "active drug" and "3" in ph:
        out.append({"sign": "Tested against an active drug rather than placebo, a higher bar to clear",
                    "basis": "Registry arms"})
    return out


def differences(a, b):
    """What differs between two cases in plain words (a is this case, b is the matched one)."""
    out = []
    da, db = a["design"], b["design"]
    if a["phase"] != b["phase"]:
        out.append(f"phase: {a['phase'] or 'not recorded'} here, {b['phase'] or 'not recorded'} there")
    if da["comparator"] != db["comparator"]:
        out.append(f"comparator: {da['comparator']} here, {db['comparator']} there")
    if da["endpoint_kind"] != db["endpoint_kind"]:
        out.append(f"endpoint: {da['endpoint_kind']} here, {db['endpoint_kind']} there")
    na, nb = da["enrollment"] or 0, db["enrollment"] or 0
    if na and nb and (na > 1.7 * nb or nb > 1.7 * na):
        out.append(f"size: {na} participants here, {nb} there")
    if da["masking"] != db["masking"]:
        out.append(f"masking: {da['masking'] or 'not recorded'} here, {db['masking'] or 'not recorded'} there")
    if a.get("target") and b.get("target") and a["target"] != b["target"]:
        out.append(f"target: {a['target']} here, {b['target']} there")
    return out


def main():
    raw = {}
    for d in sys.argv[1:]:
        for f in os.listdir(d):
            if f.startswith("NCT") and f.endswith(".json"):
                raw.setdefault(f[:-5], os.path.join(d, f))
    cases = []
    for outcome, path in (("failed", FAILS), ("succeeded", CTRLS)):
        for r in csv.DictReader(open(path, encoding="utf-8")):
            public = r.get("outcome_public_by") or (r["year"] + "-12-31" if r.get("year") else "")
            c = {"case_id": r["case_id"], "outcome": outcome, "nct_id": r.get("nct_id", ""), "drug": r["drug"],
                 "sponsor": r["sponsor"], "indication": r["indication"], "phase": r.get("phase", ""),
                 "target": r.get("target", ""), "public_by": public, "source_url": r["source_url"],
                 "depth": "summary only", "design": None, "numbers": None, "papers": []}
            if outcome == "failed":
                c["stated_reason"] = r["stated_failure_reason"]
                c["failure_type"] = r["failure_type"]
                if r.get("mechanistic_assessment"):
                    c["mechanism_draft"] = {"text": r["mechanistic_assessment"], "status": r["mechanism_status"]}
            else:
                c["primary_result"] = r.get("primary_result", "")
            if c["nct_id"] in raw:
                rec = json.load(open(raw[c["nct_id"]]))
                s = rec["study"]
                c["design"] = design_of(s)
                c["numbers"] = numbers_of(s)
                c["depth"] = "full" if c["numbers"]["primary"] else "design and stop reason"
                c["rationale"] = (g(s, "protocolSection", "descriptionModule", "briefSummary", default="") or "")[:500]
                c["why_stopped"] = g(s, "protocolSection", "statusModule", "whyStopped", default="") or ""
                papers = [p for p in (rec.get("epmc") or []) if "review" not in (p.get("pubType") or "").lower()]
                c["papers"] = [{"pmid": p.get("pmid", ""), "title": p.get("title", ""), "year": p.get("pubYear", ""),
                                "journal": p.get("journalTitle", "")} for p in papers[:5]]
                if outcome == "failed":
                    c["kind_of_failure"] = kind_of_failure(r, s, c["numbers"])
            c["_iw"], c["_tw"], c["_dw"] = words(c["indication"]), words(c["target"]), words(c["drug"])
            cases.append(c)

    # What came before each case, and its closest case with the opposite outcome.
    for c in cases:
        start = (c["design"] or {}).get("start") or c["public_by"]
        earlier_ind, earlier_tgt, opposite = [], [], []
        for o in cases:
            if o is c or (o["_dw"] & c["_dw"]):
                continue
            sim = related(c["_iw"], o["_iw"])
            brief = {"case_id": o["case_id"], "drug": o["drug"], "indication": o["indication"],
                     "outcome": o["outcome"], "public": o["public_by"]}
            if o["public_by"] and start and o["public_by"] < start:
                if sim >= 0.5:
                    earlier_ind.append(brief)
                if c["_tw"] and o["_tw"] == c["_tw"] and sim >= 0.34:
                    earlier_tgt.append(brief)
            if o["outcome"] != c["outcome"] and sim >= 0.34 and o["design"]:
                opposite.append((sim + (0.2 if o["phase"] == c["phase"] else 0), o))
        earlier_ind.sort(key=lambda e: e["public"], reverse=True)
        c["came_before"] = {"same_condition": earlier_ind[:8],
                            "failed": sum(e["outcome"] == "failed" for e in earlier_ind),
                            "succeeded": sum(e["outcome"] == "succeeded" for e in earlier_ind),
                            "same_target": earlier_tgt[:5]}
        c["warning_signs"] = warning_signs(c, earlier_ind, earlier_tgt) if c["design"] else []
        if opposite and c["design"]:
            sim, o = max(opposite, key=lambda x: x[0])
            c["matched_case"] = {"case_id": o["case_id"], "drug": o["drug"], "indication": o["indication"],
                                 "phase": o["phase"], "outcome": o["outcome"], "what_differed": differences(c, o)}
        c["mechanism"] = c.get("mechanism_draft") or {"text": "", "status": "Not written. Needs a named expert."}
        c.pop("mechanism_draft", None)
        c["provenance"] = ("Computed from the public ClinicalTrials.gov record and from the other cases in this file on "
                           f"{dt.date.today().isoformat()}. Not expert reviewed.")

    with open(OUT, "w", encoding="utf-8") as f:
        for c in cases:
            f.write(json.dumps({k: v for k, v in c.items() if not k.startswith("_")}, ensure_ascii=False) + "\n")

    fails = [c for c in cases if c["outcome"] == "failed"]
    n = len(cases)
    print(f"{n} cases written: {len(fails)} failures, {n - len(fails)} successes")
    for label, test in (("full registry numbers", lambda c: c["depth"] == "full"),
                        ("design", lambda c: bool(c["design"])),
                        ("at least one warning sign", lambda c: bool(c["warning_signs"])),
                        ("a matched opposite case", lambda c: "matched_case" in c),
                        ("earlier trials in the same condition", lambda c: bool(c["came_before"]["same_condition"])),
                        ("linked papers", lambda c: bool(c["papers"]))):
        print(f"  {label:<40} failures {sum(map(test, fails)):>4} of {len(fails)}   all {sum(map(test, cases)):>4} of {n}")


if __name__ == "__main__":
    main()
