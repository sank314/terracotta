"""Turn raw ClinicalTrials.gov records into failure candidates and success controls.

usage: python3 -I parse.py RAW1.jsonl [RAW2.jsonl ...] fail_out.json ctrl_out.json
"""
import json, re, sys, collections

PLACEBO = re.compile(r"placebo|vehicle|sham|standard of care|standard-of-care|best supportive|saline|usual care|no intervention|dummy|matching", re.I)
INFECT = re.compile(r"infect|viral|virus|bacteri|\bhiv\b|aids\b|hepatitis b|hepatitis c|\bhbv\b|\bhcv\b|influenza|covid|sars|corona|tubercul|malaria|fung|candid|pneumonia|vaccin|ebola|zika|dengue|\brsv\b|cytomegalo|herpes|clostridi|staphyl|mrsa|onychomycosis|otitis|urinary tract infection|parasit|helminth|chagas|leishman|anthrax|smallpox|monkeypox|mpox|sepsis|septic", re.I)
TOXIN = re.compile(r"toxin|vaccin", re.I)
HEALTHY = re.compile(r"^healthy|healthy volunteer|healthy subject", re.I)

STRONG_EFF = re.compile(
    r"futil|lack of (clinical |sufficient |adequate )?(efficacy|benefit|effect|activity|response|improvement)"
    r"|insufficient (efficacy|benefit|activity|response|clinical)|limited (efficacy|benefit|activity|clinical benefit)"
    r"|(did not|failed to|does not|didn't|not) (meet|achieve|reach|show|demonstrate)\w*\s+(\S+\s+){0,3}(primary|endpoint|efficacy|benefit|superiority|significan)"
    r"|unlikely to (meet|achieve|demonstrate|show|succeed|reach)|low (probability|likelihood) of (success|achieving|meeting|demonstrating)"
    r"|no (clinical |significant |meaningful |clear |additional )?(benefit|efficacy|improvement|treatment effect)"
    r"|negative (efficacy |topline |top-line )?(results|data|outcome|findings)|(inadequate|disappointing|poor) (efficacy|response|results)"
    r"|crossed the futility|stopping boundary|neither (dose|arm|regimen|treatment)\w* (achieved|met|showed)|absence of (significant |meaningful )?(therapeutic |clinical )?benefit"
    r"|did not support (study |the )?(endpoint|efficacy|continuation)|inadequate separation|premature study termination \(efficacy\)", re.I)
STRONG_SAFE = re.compile(
    r"safety (concern|signal|finding|issue|reason|risk|event|observation)s?|due to (safety|toxicit|adverse|tolerab)"
    r"|(unacceptable|excess|increased|imbalance in|unexpected) (toxicit|adverse|safety|mortality|death|risk|bleeding|hepat)"
    r"|hepatotox|liver (toxicit|injur)|deaths?\b|toxicit(y|ies)|(lack of|poor) tolerab|tolerability (issue|concern|profile)"
    r"|urgent safety measure|clinical hold|benefit[- /]risk|risk[- /]benefit|adverse event", re.I)
NEGCL = re.compile(
    r"\bnot (due|based|related|because|a result|as a result|driven|for|associated|stopped|terminated|the result|in response|prompted|triggered|attributable|any)"
    r"|\b(isn't|is not|was not|wasn't|not being|not made|absence of|irrespective of|regardless of)\b|\bno (new |unexpected |specific |significant )?(safety|efficacy)|non-safety|unrelated|without (any )?(safety|efficacy)|not (a |any )?(safety|efficacy)|neither", re.I)
POS = re.compile(r"overwhelming|positive (efficacy|result|outcome)|efficacy proof-of-concept|early success|met (its|the) primary endpoint early", re.I)
NONEFF_OUTCOME = re.compile(r"adverse|safety|tolerab|pharmacokinetic|\bcmax\b|\bauc\b|concentration|serious|treatment-emergent|\bteae", re.I)


def g(d, *ks, default=None):
    for k in ks:
        if not isinstance(d, dict):
            return default
        d = d.get(k)
        if d is None:
            return default
    return d


def pval(s):
    if s is None:
        return None
    t = str(s).strip().replace(" ", "")
    m = re.match(r"^([<>]=?|=)?(\d*\.?\d+(?:[eE]-?\d+)?)$", t)
    if not m:
        return None
    return (m.group(1) or "=", float(m.group(2)))


NEG_ANY = re.compile(r"\bno\b|\bnot\b|n't\b|\bwithout\b|\babsence\b|unchanged|non-safety|unrelated|\bneither\b|\bnor\b|consistent with", re.I)
NEG_OK = re.compile(r"no longer support|(does|did|do) not support|not (been )?met|(did|does|do|could|would|will) not (meet|achieve|show|demonstrate|reach)|not (meet|achieve|reach)|no (evidence of )?(potential )?(efficacy|benefit|clinical benefit)|no (clinical |significant |meaningful |clear )?(improvement|treatment effect)|lack of|neither (dose|arm|regimen|treatment)|absence of (significant |meaningful )?(therapeutic |clinical )?benefit|did not support", re.I)
BENRISK = re.compile(r"benefit[- /:]*risk|risk[- /]*benefit", re.I)
MANUAL_EXCLUDE = {"NCT01342016", "NCT03026166"}  # comparator-drug safety; DLT phase end without stated cause


def classify_terminated(why, nct=""):
    if not why or POS.search(why) or nct in MANUAL_EXCLUDE:
        return None
    clauses = [c for c in re.split(r"[.;:()\n]|, (?:and|but|as|since|which|despite)\b|\b(?:despite|but)\b", why) if c and c.strip()]
    keep = " . ".join(c for c in clauses if not NEGCL.search(c) and (not NEG_ANY.search(c) or NEG_OK.search(c)))
    eff = bool(STRONG_EFF.search(keep))
    saf = bool(STRONG_SAFE.search(re.sub(BENRISK, " ", keep)))
    br = bool(BENRISK.search(keep))
    if eff and saf:
        return "efficacy and safety"
    if eff:
        return "futility/efficacy"
    if saf:
        return "safety"
    if br:
        return "benefit-risk"
    return None


def primary_analyses(s):
    oms = g(s, "resultsSection", "outcomeMeasuresModule", "outcomeMeasures", default=[]) or []
    prim = [o for o in oms if o.get("type") == "PRIMARY"]
    res = []
    for o in prim:
        if NONEFF_OUTCOME.search(o.get("title", "")):
            continue
        for a in o.get("analyses", []) or []:
            pv = pval(a.get("pValue"))
            if pv:
                res.append({"title": o.get("title", ""), "p": pv, "raw": a.get("pValue"),
                            "ni": a.get("nonInferiorityType", "") or "", "method": a.get("statisticalMethod", "") or "",
                            "groups": a.get("groupIds", [])})
    return prim, res


def pick_drug(s):
    ivs = [i for i in (g(s, "protocolSection", "armsInterventionsModule", "interventions", default=[]) or [])
           if i.get("type") in ("DRUG", "BIOLOGICAL")]
    act = [i for i in ivs if not PLACEBO.search(i.get("name", ""))]
    if not act:
        return None, []
    title = (g(s, "protocolSection", "identificationModule", "briefTitle", default="") + " " +
             g(s, "protocolSection", "identificationModule", "officialTitle", default="")).lower()

    def score(i):
        names = [i.get("name", "")] + (i.get("otherNames") or [])
        return max((1 if n and n.lower().split(" (")[0].split(",")[0][:25] in title else 0) for n in names)

    act.sort(key=score, reverse=True)
    return act[0], act


def row(s, kind, detail):
    ps = s["protocolSection"]
    st = ps["statusModule"]
    idm = ps["identificationModule"]
    drug, act = pick_drug(s)
    if not drug:
        return None
    conds = g(ps, "conditionsModule", "conditions", default=[]) or []
    if not conds:
        return None
    if INFECT.search(" ".join(conds)) or HEALTHY.search(conds[0]):
        return None
    if any(TOXIN.search(i.get("name", "")) for i in act):
        return None
    enr = g(ps, "designModule", "enrollmentInfo", "count", default=0) or 0
    if enr < 40:
        return None
    phases = g(ps, "designModule", "phases", default=[]) or []
    return {
        "nct": idm["nctId"], "title": idm.get("briefTitle", ""), "official": idm.get("officialTitle", ""),
        "sponsor": g(ps, "sponsorCollaboratorsModule", "leadSponsor", "name", default=""),
        "drug": drug.get("name", ""), "drug_other": drug.get("otherNames") or [],
        "other_actives": [i.get("name") for i in act[1:]],
        "conditions": conds, "phase": "/".join(p.replace("PHASE", "Phase ") for p in phases), "enrollment": enr,
        "allocation": g(ps, "designModule", "designInfo", "allocation", default=""),
        "start": g(st, "startDateStruct", "date", default=""),
        "primary_completion": g(st, "primaryCompletionDateStruct", "date", default=""),
        "results_first_posted": g(st, "resultsFirstPostDateStruct", "date", default=""),
        "last_update": g(st, "lastUpdatePostDateStruct", "date", default=""),
        "status": st.get("overallStatus"), "why_stopped": st.get("whyStopped", "") or "",
        "kind": kind, "detail": detail,
        "primary_outcomes": [o.get("measure", "") for o in (g(ps, "outcomesModule", "primaryOutcomes", default=[]) or [])],
        "summary": (g(ps, "descriptionModule", "briefSummary", default="") or "")[:800],
    }


def main():
    out, ctrl = [], []
    stats = collections.Counter()
    for fn in sys.argv[1:-2]:
        for line in open(fn):
            s = json.loads(line)
            st = s["protocolSection"]["statusModule"]
            if st.get("overallStatus") == "TERMINATED":
                c = classify_terminated(st.get("whyStopped", ""), s["protocolSection"]["identificationModule"]["nctId"])
                if not c:
                    stats["term_not_efficacy_or_safety"] += 1
                    continue
                r = row(s, "terminated", c)
                if r:
                    out.append(r)
                    stats["term_ok"] += 1
                else:
                    stats["term_excluded"] += 1
                continue
            prim, an = primary_analyses(s)
            if not an:
                stats["comp_no_efficacy_p"] += 1
                continue
            sig = [a for a in an if a["p"][1] <= 0.05 and a["p"][0] in ("=", "<", "<=")]
            if sig:
                first = next((o.get("title", "") for o in prim if not NONEFF_OUTCOME.search(o.get("title", ""))), "")
                if any(a["title"] == first for a in sig):
                    r = row(s, "succeeded", "primary endpoint met (p<=0.05)")
                    if r:
                        r["analyses"] = [dict(a, p=list(a["p"])) for a in an[:6]]
                        ctrl.append(r)
                        stats["comp_success"] += 1
                else:
                    stats["comp_mixed"] += 1
                continue
            if any(a["ni"].upper() in ("NON_INFERIORITY", "EQUIVALENCE", "NON_INFERIORITY_OR_EQUIVALENCE") for a in an):
                stats["comp_ni_skip"] += 1
                continue
            r = row(s, "endpoint_not_met", "primary endpoint not met (all efficacy primary p>0.05)")
            if r:
                r["analyses"] = [dict(a, p=list(a["p"])) for a in an[:6]]
                out.append(r)
                stats["comp_fail_ok"] += 1
            else:
                stats["comp_fail_excluded"] += 1
    json.dump(out, open(sys.argv[-2], "w"))
    json.dump(ctrl, open(sys.argv[-1], "w"))
    print(dict(stats))


if __name__ == "__main__":
    main()
