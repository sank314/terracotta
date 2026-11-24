"""Rebuild every candidate from the second (independent) registry pull and check it against the first pass.

usage: python3 -I build.py fail_cands.json ctrl_cands.json refetch_dir original.csv out_fail.json out_ctrl.json
"""
import json, os, re, sys, csv, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parse
from dedupe import drug_key, cond_key, ONC

COMPARATOR = {"PLACEBO_COMPARATOR", "ACTIVE_COMPARATOR", "NO_INTERVENTION", "SHAM_COMPARATOR"}


def investigational(study):
    ps = study["protocolSection"]
    aim = ps.get("armsInterventionsModule", {}) or {}
    arms = {a.get("label"): a.get("type", "") for a in aim.get("armGroups", []) or []}
    ivs = [i for i in aim.get("interventions", []) or [] if i.get("type") in ("DRUG", "BIOLOGICAL")]
    act = [i for i in ivs if not parse.PLACEBO.search(i.get("name", ""))]
    if not act:
        return []
    comp_arms = {l for l, t in arms.items() if t in COMPARATOR}
    exp_arms = {l for l, t in arms.items() if t not in COMPARATOR}
    def in_comp(i):
        return bool(set(i.get("armGroupLabels") or []) & comp_arms)
    def in_exp(i):
        labs = set(i.get("armGroupLabels") or [])
        return not labs or bool(labs & exp_arms) or not exp_arms
    comp_keys = {drug_key(i.get("name", "")) for i in act if in_comp(i)}
    novel = [i for i in act if in_exp(i) and not in_comp(i) and drug_key(i.get("name", "")) not in comp_keys]
    if not novel:
        # e.g. all arms get the same backbone, or the comparator arm is the drug at another dose
        novel = [i for i in act if in_exp(i)] or act
    title = (ps["identificationModule"].get("briefTitle", "") + " " + ps["identificationModule"].get("officialTitle", "")).lower()
    def pos(i):
        best = 10 ** 6
        for n in [i.get("name", "")] + (i.get("otherNames") or []):
            k = drug_key(n)
            if k and len(k) > 2:
                j = title.find(k)
                if j >= 0:
                    best = min(best, j)
        return best
    novel.sort(key=pos)
    # collapse dose variants of the same drug
    seen, out = set(), []
    for i in novel:
        k = drug_key(i.get("name", ""))
        if k in seen:
            continue
        seen.add(k)
        out.append(i)
    return out


def norm_p(an):
    return sorted((a["title"], a["raw"]) for a in an)


def rebuild(c, study):
    """Return (row, problems)."""
    st = study["protocolSection"]["statusModule"]
    problems = []
    if st.get("overallStatus") != c["status"]:
        problems.append(f"status changed {c['status']} -> {st.get('overallStatus')}")
    if c["kind"] == "terminated":
        why = st.get("whyStopped", "") or ""
        if why != c["why_stopped"]:
            problems.append("whyStopped text differs between pulls")
        if parse.classify_terminated(why, c["nct"]) != c["detail"]:
            problems.append("stop-reason class differs between pulls")
    else:
        prim, an = parse.primary_analyses(study)
        old = [dict(a, p=tuple(a["p"])) for a in c.get("analyses", [])]
        if norm_p([dict(a, p=tuple(a["p"])) for a in an[:6]]) != norm_p(old):
            problems.append("primary p-values differ between pulls")
        sig = [a for a in an if a["p"][1] <= 0.05 and a["p"][0] in ("=", "<", "<=")]
        if c["kind"] == "endpoint_not_met" and sig:
            problems.append("fresh pull shows a significant primary result")
        if c["kind"] == "succeeded" and not sig:
            problems.append("fresh pull shows no significant primary result")
    inv = investigational(study)
    if not inv:
        problems.append("no investigational drug found")
    row = dict(c)
    row["inv_drugs"] = [i.get("name", "") for i in inv]
    row["inv_other_names"] = [n for i in inv for n in (i.get("otherNames") or [])]
    row["drug"] = inv[0].get("name", "") if inv else c["drug"]
    row["arm_types"] = sorted({a.get("type", "") for a in study["protocolSection"].get("armsInterventionsModule", {}).get("armGroups", []) or []})
    return row, problems


def pubs_for(row, epmc):
    names = [drug_key(n) for n in row["inv_drugs"] + row["inv_other_names"]]
    names = [n for n in names if n and len(n) > 3]
    keep = []
    for p in epmc:
        t = (p.get("title") or "").lower()
        if p.get("pmid") and any(n in t.replace(" ", "") or n in t for n in names) and not re.search(r"protocol|design and rationale|rationale and design|review|meta-analysis|cost-effect|post hoc|post-hoc|secondary analysis|subgroup", t):
            keep.append(p)
    keep.sort(key=lambda p: p.get("firstPublicationDate") or "9999")
    return keep


def main():
    fail = json.load(open(sys.argv[1]))
    ctrl = json.load(open(sys.argv[2]))
    rdirs = sys.argv[3].split(",")
    orig = list(csv.DictReader(open(sys.argv[4])))
    orig_drugs = set()
    for o in orig:
        m = re.search(r"\(([^)]+)\)", o["company_or_program"])
        if m:
            for part in re.split(r"[/,]", m.group(1)):
                orig_drugs.add((drug_key(part), cond_key(o["indication"])))
    outs = {}
    for name, cands in (("fail", fail), ("ctrl", ctrl)):
        rows, dropped = [], collections.Counter()
        for c in cands:
            p = next((os.path.join(d, c["nct"] + ".json") for d in rdirs if os.path.exists(os.path.join(d, c["nct"] + ".json"))), "")
            if not p:
                dropped["not refetched"] += 1
                continue
            rec = json.load(open(p))
            if "_error" in rec["study"]:
                dropped["refetch error"] += 1
                continue
            row, problems = rebuild(c, rec["study"])
            if problems:
                dropped["; ".join(problems)] += 1
                continue
            row["fetched_at"] = rec["fetched_at"]
            row["pubs"] = pubs_for(row, rec["epmc"])
            row["drug_key"] = drug_key(row["drug"])
            row["cond_key"] = cond_key(row["conditions"][0])
            row["oncology"] = bool(ONC.search(" ".join(row["conditions"]) + " " + row["title"]))
            rows.append(row)
        # one case per investigational drug + indication; prefer Phase 3, then latest
        groups = collections.defaultdict(list)
        for r in rows:
            groups[(r["drug_key"], r["cond_key"])].append(r)
        picked = []
        for k, rs in groups.items():
            rs.sort(key=lambda r: ("Phase 3" in r["phase"], r["primary_completion"], r["enrollment"]), reverse=True)
            best = rs[0]
            best["sibling_ncts"] = [x["nct"] for x in rs[1:]]
            if name == "fail" and any(k[0] == od and (set(oc.split()) & set(k[1].split())) for od, oc in orig_drugs):
                dropped["already in original 100"] += 1
                continue
            picked.append(best)
        picked.sort(key=lambda r: r["primary_completion"], reverse=True)
        outs[name] = picked
        print(name, "in", len(cands), "kept", len(picked), "dropped", dict(dropped))
        print("  oncology", sum(r["oncology"] for r in picked), "2023+", sum(r["primary_completion"][:4] >= "2023" for r in picked),
              "with publication", sum(bool(r["pubs"]) for r in picked))
    json.dump(outs["fail"], open(sys.argv[5], "w"))
    json.dump(outs["ctrl"], open(sys.argv[6], "w"))


if __name__ == "__main__":
    main()
