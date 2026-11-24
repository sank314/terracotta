"""Second, independent pull of each candidate trial straight from ClinicalTrials.gov,
plus a Europe PMC lookup for publications that cite the NCT number.

usage: python3 -I refetch.py cands.json outdir
"""
import json, os, sys, time, urllib.request, urllib.parse, concurrent.futures as cf

CTG = "https://clinicaltrials.gov/api/v2/studies/{}?format=json"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&pageSize=25&resultType=lite&query={}"


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "terracotta-atlas/0.1"}), timeout=60) as r:
                return json.loads(r.read())
        except Exception as e:
            if i == tries - 1:
                return {"_error": str(e)}
            time.sleep(2 * (i + 1))


def one(nct, outdir):
    path = os.path.join(outdir, nct + ".json")
    if os.path.exists(path):
        return nct, "cached"
    study = get(CTG.format(nct))
    q = urllib.parse.quote(f'"{nct}"')
    pubs = get(EPMC.format(q))
    json.dump({"fetched_at": time.strftime("%Y-%m-%d"), "study": study,
               "epmc": [{k: p.get(k) for k in ("pmid", "pmcid", "doi", "title", "journalTitle", "pubYear", "firstPublicationDate", "pubType", "source")}
                        for p in (pubs.get("resultList", {}) or {}).get("result", [])]},
              open(path, "w"))
    return nct, "ok" if "_error" not in study else "err"


def main():
    cands = json.load(open(sys.argv[1]))
    outdir = sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    ncts = sorted({c["nct"] for c in cands})
    res = {}
    with cf.ThreadPoolExecutor(8) as ex:
        for nct, st in ex.map(lambda n: one(n, outdir), ncts):
            res[st] = res.get(st, 0) + 1
    print(res)


if __name__ == "__main__":
    main()
