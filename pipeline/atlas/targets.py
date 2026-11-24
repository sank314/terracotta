"""Look up each drug's mechanism and target in ChEMBL. Results are cached per name.

usage: python3 -I targets.py names.json cache.json
A name only gets a target when ChEMBL has an exact name/synonym match AND a curated mechanism record.
"""
import json, os, re, sys, time, urllib.parse, urllib.request, concurrent.futures as cf, threading

API = "https://www.ebi.ac.uk/chembl/api/data/"
lock = threading.Lock()


def get(path):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + path, headers={"Accept": "application/json"}), timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            time.sleep(3 * (i + 1))
        except Exception:
            time.sleep(3 * (i + 1))
    return None


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def clean_name(n):
    n = re.sub(r"\(.*?\)", " ", n)
    n = re.sub(r"\b\d+(\.\d+)?\s*(mg|mcg|µg|ug|g|ml|%|mg/kg|iu)\b.*", " ", n, flags=re.I)
    n = re.split(r"[,;+/]| and | plus ", n)[0]
    n = re.sub(r"\b(tablets?|capsules?|injection|oral|iv|sc|solution|suspension|high|low|dose|placebo|matching)\b", " ", n, flags=re.I)
    return re.sub(r"\s+", " ", n).strip()


def lookup(name):
    q = clean_name(name)
    if len(norm(q)) < 4:
        return {"query": q, "status": "name too short"}
    d = get("molecule/search.json?limit=10&q=" + urllib.parse.quote(q))
    if d is None:
        return {"query": q, "status": "error"}
    mols = d.get("molecules", []) or []
    hit = None
    for m in mols:
        names = [m.get("pref_name")] + [s.get("molecule_synonym") for s in (m.get("molecule_synonyms") or [])]
        if norm(q) in {norm(x) for x in names if x}:
            hit = m
            break
    if not hit:
        return {"query": q, "status": "no exact ChEMBL match"}
    ids = [hit["molecule_chembl_id"]]
    parent = (hit.get("molecule_hierarchy") or {}).get("parent_chembl_id")
    if parent and parent not in ids:
        ids.append(parent)
    mechs = []
    for mid in ids:
        md = get("mechanism.json?limit=20&molecule_chembl_id=" + mid)
        mechs += (md or {}).get("mechanisms", []) or []
        if mechs:
            break
    out = {"query": q, "chembl_id": hit["molecule_chembl_id"], "pref_name": hit.get("pref_name"), "status": "no mechanism record"}
    tl = []
    for m in mechs:
        t = m.get("target_chembl_id")
        td = get(f"target/{t}.json") if t else {}
        tl.append({"target_chembl_id": t, "target_name": (td or {}).get("pref_name"), "target_type": (td or {}).get("target_type"),
                   "mechanism": m.get("mechanism_of_action"), "action_type": m.get("action_type")})
    if tl:
        out.update(status="ok", targets=tl)
    return out


def main():
    names = json.load(open(sys.argv[1]))
    cache_path = sys.argv[2]
    cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}
    todo = [n for n in dict.fromkeys(names) if n not in cache or cache[n].get("status") == "error"]
    print("to look up", len(todo))
    done = 0
    with cf.ThreadPoolExecutor(4) as ex:
        for n, res in zip(todo, ex.map(lookup, todo)):
            with lock:
                cache[n] = res
                done += 1
                if done % 50 == 0:
                    json.dump(cache, open(cache_path, "w"))
    json.dump(cache, open(cache_path, "w"))
    st = {}
    for n in names:
        s = cache.get(n, {}).get("status")
        st[s] = st.get(s, 0) + 1
    print(st)


if __name__ == "__main__":
    main()
