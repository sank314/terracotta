"""Dedupe failure candidates to one case per drug + indication and report the mix.

usage: python3 -I select.py fail_cands.json original_failures.csv out.json
"""
import json, re, sys, csv, collections

ONC = re.compile(r"cancer|carcinoma|tumou?r|lymphoma|leuka?emia|myeloma|melanoma|sarcoma|glioma|glioblastoma|neoplasm|oncolog|malignan|metasta|mesothelioma|myelodysplastic|blastoma|nsclc|sclc|\bhcc\b|macroglobulinemia|myelofibrosis|polycythemia", re.I)
STOP = r"\b(tablets?|capsules?|injections?|infusion|oral|iv|sc|subcutaneous|intravenous|solution|suspension|cream|gel|ointment|spray|patch|low|high|dose|mg|mcg|ug|ml|kg|q\d+w|qd|bid|tid|once|twice|daily|weekly|monthly|extended|release|er|xr|sr|hydrochloride|hcl|sodium|potassium|mesylate|maleate|tartrate|citrate|succinate|acetate|besylate|fumarate|phosphate|sulfate|bromide|chloride|arm|group|cohort|regimen|part|stage|plus|and|with|treatment|drug|study|active|investigational|product)\b"


def drug_key(name):
    n = name.lower()
    n = re.sub(r"\(.*?\)|\[.*?\]", " ", n)
    n = re.split(r"[,;/+]| \+ | in combination| combined", n)[0]
    n = re.sub(r"\d+(\.\d+)?\s*(%|mg|mcg|µg|ug|g|ml|mg/kg|iu|units?)\b", " ", n)
    n = re.sub(STOP, " ", n)
    n = re.sub(r"[^a-z0-9-]+", " ", n).strip()
    n = re.sub(r"\s+", " ", n).strip()
    m = re.match(r"^([a-z]{1,6})[ -]?(\d[\d-]*[a-z]?)\b", n)
    if m:  # company codes such as "BI 655064", "PF-06649751", "SAGE-718"
        return m.group(1) + m.group(2).replace("-", "")
    n = re.sub(r"\s+\d+$", "", n)
    return n.split(" ")[0] if n else name.lower()[:20]


def cond_key(c):
    c = c.lower()
    c = re.sub(r"\(.*?\)", " ", c)
    c = re.sub(r"[^a-z0-9]+", " ", c).strip()
    c = re.sub(r"\b(disease|disorder|syndrome|the|of|and|with|in|patients?|adults?|participants?|subjects?)\b", " ", c)
    return " ".join(sorted(set(c.split())))[:40]


def phase_rank(p):
    return 3 if "Phase 3" in p else (2.5 if "Phase 2/Phase 3" == p else 2)


def main():
    cands = json.load(open(sys.argv[1]))
    orig = list(csv.DictReader(open(sys.argv[2])))
    orig_keys = set()
    for o in orig:
        m = re.search(r"\(([^)]+)\)", o["company_or_program"])
        if m:
            for part in re.split(r"[/,]", m.group(1)):
                orig_keys.add((drug_key(part), cond_key(o["indication"])))
                orig_keys.add((drug_key(part), None))
    groups = collections.defaultdict(list)
    for r in cands:
        r["drug_key"] = drug_key(r["drug"])
        r["cond_key"] = cond_key(r["conditions"][0])
        r["oncology"] = bool(ONC.search(" ".join(r["conditions"]) + " " + r["title"]))
        groups[(r["drug_key"], r["cond_key"])].append(r)
    picked, overlap = [], []
    for k, rs in groups.items():
        rs.sort(key=lambda r: (phase_rank(r["phase"]), r["primary_completion"], r["enrollment"]), reverse=True)
        best = rs[0]
        best["sibling_ncts"] = [x["nct"] for x in rs[1:]]
        # drug already in the original 100 for the same disease area -> skip as duplicate
        if (k[0], None) in orig_keys and any(k[0] == ok[0] and ok[1] and (set(ok[1].split()) & set(k[1].split())) for ok in orig_keys):
            overlap.append(best)
            continue
        picked.append(best)
    picked.sort(key=lambda r: r["primary_completion"], reverse=True)
    yr = collections.Counter(r["primary_completion"][:4] for r in picked)
    print("candidates", len(cands), "groups", len(groups), "picked", len(picked), "overlap_with_original", len(overlap))
    print("overlap:", [(o["drug"], o["conditions"][0]) for o in overlap])
    print("oncology", sum(r["oncology"] for r in picked))
    print("2023+", sum(r["primary_completion"][:4] >= "2023" for r in picked), "2019-22", sum("2019" <= r["primary_completion"][:4] <= "2022" for r in picked), "pre2019", sum(r["primary_completion"][:4] < "2019" for r in picked))
    print(collections.Counter(r["kind"] for r in picked), collections.Counter(r["phase"] for r in picked))
    json.dump(picked, open(sys.argv[3], "w"))


if __name__ == "__main__":
    main()
