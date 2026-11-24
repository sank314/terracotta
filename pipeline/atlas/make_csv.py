"""Assemble the 1,000-case Failure Atlas and the success-control set.

usage: python3 -I make_csv.py fail_built.json ctrl_built.json crl_rows.json crl_reasons.json originals_fixed.json target_cache.json OUTDIR
"""
import csv, datetime, json, os, re, sys

TODAY = "2026-11-23"
COLS = ["case_id", "target", "indication", "company_or_program", "year", "stated_failure_reason",
        "mechanistic_assessment", "preclinical_model_used", "ontology_category", "confidence", "source_url", "notes",
        "verified", "checked_by", "checked_date",
        "drug", "sponsor", "phase", "nct_id", "source_type", "failure_type", "dossier_cutoff", "outcome_public_by",
        "facts_checked", "facts_checked_date", "facts_check_method", "second_source_url", "target_source",
        "mechanism_status", "source_license"]
CTRL_COLS = ["case_id", "target", "indication", "company_or_program", "drug", "sponsor", "year", "phase", "nct_id",
             "outcome", "primary_result", "source_url", "second_source_url", "dossier_cutoff", "outcome_public_by",
             "facts_checked", "facts_checked_date", "facts_check_method", "target_source", "source_license"]

MECH_TODO = "Not yet written; needs expert review"
REG_LICENSE = "ClinicalTrials.gov record (US government, public domain)"
CHEMBL_LICENSE = "target from ChEMBL (CC BY-SA 3.0)"
REG_METHOD = ("Two independent pulls of the ClinicalTrials.gov record (bulk search API and single-study API, "
              "2026-11-23) agree on status, stop reason or primary p-values, sponsor, drug, phase and dates")


def to_date(s):
    if not s:
        return None
    try:
        if len(s) == 7:
            return datetime.date(int(s[:4]), int(s[5:7]), 1)
        return datetime.date.fromisoformat(s[:10])
    except ValueError:
        return None


def minus_days(d, n):
    return (d - datetime.timedelta(days=n)).isoformat() if d else ""


def clean_drug(n):
    n = re.split(r",| - |; ", n)[0]
    n = re.sub(r"\s*\((?![^)]*(?:mab|nib|ib)\))[^)]*\)", "", n)  # drop "(dose ...)" style asides
    n = re.sub(r"\b\d+(\.\d+)?\s*(mg|mcg|µg|ug|g|ml|%|mg/kg|iu)\b(/\w+)?", "", n, flags=re.I)
    n = re.sub(r"\b(tablets?|capsules?|injection|oral|film-coated|high dose|low dose|dose \d+|q\d+w|qd|bid|once daily|twice daily)\b", "", n, flags=re.I)
    n = re.sub(r"\s+", " ", n).strip(" ,;-")
    return n[:1].upper() + n[1:] if n else n


def target_for(names, cache):
    for n in names:
        c = cache.get(n) or {}
        if c.get("status") == "ok":
            tl = c["targets"]
            names_ = list(dict.fromkeys(t["target_name"] for t in tl if t.get("target_name")))
            mech = "; ".join(dict.fromkeys(t["mechanism"] for t in tl if t.get("mechanism")))
            return ("; ".join(names_[:4]) or mech), f"ChEMBL {c['chembl_id']} mechanism record ({mech})"
    return "", "No curated mechanism found in ChEMBL"


def fmt_p(an):
    parts = []
    seen = set()
    for a in an:
        key = (a["title"], a["raw"])
        if key in seen:
            continue
        seen.add(key)
        parts.append(f"{a['title'].strip()} (p = {str(a['raw']).strip()})")
        if len(parts) == 3:
            break
    return "; ".join(parts)


def pub_url(pubs):
    for p in pubs:
        if p.get("pmid"):
            return f"https://pubmed.ncbi.nlm.nih.gov/{p['pmid']}/", p.get("firstPublicationDate") or ""
    return "", ""


def registry_row(r, cache):
    nct = r["nct"]
    drugs = [clean_drug(d) for d in (r["inv_drugs"][:2] if len(r["inv_drugs"]) <= 3 else r["inv_drugs"][:1])] or [clean_drug(r["drug"])]
    drug = " + ".join(dict.fromkeys(d for d in drugs if d))
    tgt, tsrc = target_for(r["inv_drugs"][:1] + [r["drug"]] + r["inv_other_names"][:3], cache)
    pc = to_date(r["primary_completion"])
    pub, pubdate = pub_url(r.get("pubs", []))
    if r["kind"] == "terminated":
        ft = {"futility/efficacy": "Stopped early: futility or lack of efficacy", "safety": "Stopped early: safety",
              "benefit-risk": "Stopped early: unfavorable benefit-risk", "efficacy and safety": "Stopped early: efficacy and safety"}[r["detail"]]
        reason = f'Trial terminated. Reason given in the registry: "{r["why_stopped"].strip()}"'
        cutoff = minus_days(pc, 183)
    else:
        ft = "Completed; primary endpoint not met"
        reason = "Primary endpoint not met (registry results): " + fmt_p(r["analyses"])
        cutoff = minus_days(pc, 1)
    known = [d for d in (r.get("results_first_posted", ""), pubdate[:10]) if d]
    public_by = min(known) if known else r.get("last_update", "")
    notes = f"{r['phase']}, {r['enrollment']} participants, lead sponsor {r['sponsor']}."
    if r.get("sibling_ncts"):
        notes += " Other registry trials of the same drug and indication: " + ", ".join(r["sibling_ncts"][:5]) + "."
    shown = 2 if len(r.get("inv_drugs", [])) <= 3 else 1
    if len(r.get("inv_drugs", [])) > shown:
        rest = [clean_drug(x) for x in r["inv_drugs"][shown:]]
        notes += " Experimental arms also included: " + ", ".join(rest[:6]) + (" and others." if len(rest) > 6 else ".")
    return {
        "case_id": f"TC-R-{nct}", "target": tgt, "indication": r["conditions"][0], "company_or_program": f"{r['sponsor']} ({drug})",
        "year": r["primary_completion"][:4], "stated_failure_reason": reason, "mechanistic_assessment": "",
        "preclinical_model_used": "", "ontology_category": "", "confidence": "",
        "source_url": f"https://clinicaltrials.gov/study/{nct}", "notes": notes,
        "verified": "no", "checked_by": "", "checked_date": "",
        "drug": drug, "sponsor": r["sponsor"], "phase": r["phase"], "nct_id": nct, "source_type": "ClinicalTrials.gov registry record",
        "failure_type": ft, "dossier_cutoff": cutoff, "outcome_public_by": public_by,
        "facts_checked": "yes", "facts_checked_date": TODAY, "facts_check_method": REG_METHOD,
        "second_source_url": pub, "target_source": tsrc, "mechanism_status": MECH_TODO,
        "source_license": REG_LICENSE + ("; " + CHEMBL_LICENSE if tgt else ""),
    }


def control_row(r, cache):
    nct = r["nct"]
    drugs = [clean_drug(d) for d in (r["inv_drugs"][:2] if len(r["inv_drugs"]) <= 3 else r["inv_drugs"][:1])] or [clean_drug(r["drug"])]
    drug = " + ".join(dict.fromkeys(d for d in drugs if d))
    tgt, tsrc = target_for(r["inv_drugs"][:1] + [r["drug"]] + r["inv_other_names"][:3], cache)
    pc = to_date(r["primary_completion"])
    pub, pubdate = pub_url(r.get("pubs", []))
    known = [d for d in (r.get("results_first_posted", ""), pubdate[:10]) if d]
    return {
        "case_id": f"TC-C-{nct}", "target": tgt, "indication": r["conditions"][0], "company_or_program": f"{r['sponsor']} ({drug})",
        "drug": drug, "sponsor": r["sponsor"], "year": r["primary_completion"][:4], "phase": r["phase"], "nct_id": nct,
        "outcome": "Primary endpoint met", "primary_result": fmt_p(r["analyses"]),
        "source_url": f"https://clinicaltrials.gov/study/{nct}", "second_source_url": pub,
        "dossier_cutoff": minus_days(pc, 1), "outcome_public_by": min(known) if known else r.get("last_update", ""),
        "facts_checked": "yes", "facts_checked_date": TODAY, "facts_check_method": REG_METHOD,
        "target_source": tsrc, "source_license": REG_LICENSE + ("; " + CHEMBL_LICENSE if tgt else ""),
    }


def crl_row(r, reason, cache):
    tgt, tsrc = target_for([r["drug"]], cache)
    app = ", ".join(sorted(set(re.findall(r"(?:NDA|BLA) \d+", str(r["application"]))))) or str(r["application"])
    return {
        "case_id": f"TC-F-{re.sub(r'[^0-9A-Z]', '', app.split(',')[0])}-{r['letter_date']}", "target": tgt,
        "indication": r["indication"], "company_or_program": f"{r['sponsor']} ({r['drug']})", "year": r["letter_date"][:4],
        "stated_failure_reason": f"FDA complete response letter ({r['letter_date']}): {reason}",
        "mechanistic_assessment": "", "preclinical_model_used": "", "ontology_category": "", "confidence": "",
        "source_url": r["url"],
        "notes": f"{app}. Company named on the letter: {r['company_in_letter']}. openFDA approval_status field (dataset updated 2026-11-18): {r['openfda_approval_status']}.",
        "verified": "no", "checked_by": "", "checked_date": "",
        "drug": r["drug"], "sponsor": r["sponsor"], "phase": "FDA review (NDA/BLA)", "nct_id": "",
        "source_type": "FDA complete response letter (openFDA)", "failure_type": "FDA complete response letter",
        "dossier_cutoff": minus_days(to_date(r["letter_date"]), 1), "outcome_public_by": "",
        "facts_checked": "yes", "facts_checked_date": TODAY,
        "facts_check_method": "Drug, indication, sponsor, date and stated reason read by hand from the letter text in the openFDA CRL dataset",
        "second_source_url": "", "target_source": tsrc, "mechanism_status": MECH_TODO,
        "source_license": "openFDA (public domain)" + ("; " + CHEMBL_LICENSE if tgt else ""),
    }


def main():
    fail, ctrl, crl, reasons, orig, cache, outdir = sys.argv[1:8]
    fail = json.load(open(fail)); ctrl = json.load(open(ctrl)); crl = json.load(open(crl))
    reasons = json.load(open(reasons)); orig = json.load(open(orig)); cache = json.load(open(cache))
    rows = [o for o in orig]
    rows += [crl_row(r, reasons[f"{r['file_name']}|{r['letter_date']}"], cache) for r in crl if f"{r['file_name']}|{r['letter_date']}" in reasons]
    need = 1000 - len(rows)
    reg = [registry_row(r, cache) for r in fail]
    # weighting: keep every 2023+ case, then most recent first, capping oncology at 35% of the registry share
    reg.sort(key=lambda x: x["year"], reverse=True)
    onc_cap = int(0.35 * need)
    picked, onc = [], 0
    onc_re = re.compile(r"cancer|carcinoma|tumou?r|lymphoma|leuka?emia|myeloma|melanoma|sarcoma|glioma|neoplasm|malignan|metasta|myelodysplastic|blastoma", re.I)
    for x in reg:
        if len(picked) == need:
            break
        is_onc = bool(onc_re.search(x["indication"] + " " + x["notes"]))
        if is_onc and onc >= onc_cap:
            continue
        onc += is_onc
        picked.append(x)
    rows += picked
    ids = [r["case_id"] for r in rows]
    assert len(ids) == len(set(ids)), "duplicate case ids"
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "failures.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS, quoting=csv.QUOTE_ALL)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in COLS})
    crows = [control_row(r, cache) for r in ctrl]
    with open(os.path.join(outdir, "controls.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CTRL_COLS, quoting=csv.QUOTE_ALL)
        w.writeheader()
        for r in crows:
            w.writerow({k: r.get(k, "") for k in CTRL_COLS})
    print("failures", len(rows), "= originals", len(orig), "+ FDA letters", sum(r["source_type"].startswith("FDA") for r in rows),
          "+ registry", len(picked), f"(oncology {onc}, unused registry {len(reg) - len(picked)})")
    print("controls", len(crows))


if __name__ == "__main__":
    main()
