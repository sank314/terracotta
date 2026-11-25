"""
Loads data/failures.csv and searches it.

Every result keeps the dataset's own column names, so anything that reads
the CSV (engines, scripts, the PDF report) sees the same shape.
"""

import csv
import os
import re
from collections import Counter

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILURES_PATH = os.environ.get("FAILURES_PATH", os.path.join(BASE_DIR, "data", "failures.csv"))

COLUMNS = [
    "target", "indication", "company_or_program", "year",
    "stated_failure_reason", "mechanistic_assessment", "preclinical_model_used",
    "ontology_category", "confidence", "source_url", "notes",
    # verification fields
    "verified", "checked_by", "checked_date",
]

# Optional columns added with the 1,000-case Atlas (data-1000). Older CSVs without
# them still load; missing values are blank.
EXTRA_COLUMNS = [
    "case_id", "drug", "sponsor", "phase", "nct_id", "source_type", "failure_type",
    "dossier_cutoff", "outcome_public_by",
    "facts_checked", "facts_checked_date", "facts_check_method",
    "second_source_url", "target_source", "mechanism_status", "source_license",
]

# How much a match in each field counts toward the score.
FIELD_WEIGHTS = {
    "target": 4,
    "drug": 4,
    "nct_id": 4,
    "company_or_program": 4,
    "indication": 3,
    "ontology_category": 2,
    "preclinical_model_used": 1,
    "stated_failure_reason": 1,
    "mechanistic_assessment": 1,
    "notes": 1,
}

# Searching one of these words also matches the words it maps to.
SYNONYMS = {
    "oncology": ["cancer", "tumor", "tumors", "carcinoma", "leukemia", "lymphoma", "myeloma", "melanoma", "glioblastoma"],
    "cancer": ["tumor", "tumors", "carcinoma", "leukemia", "lymphoma", "myeloma", "melanoma", "glioblastoma"],
    "tumor": ["cancer", "tumors", "carcinoma"],
    "alzheimer": ["alzheimers"],
    "mouse": ["mice", "murine"],
    "mice": ["mouse", "murine"],
    "heart": ["cardiac", "cardiovascular"],
    "nash": ["nonalcoholic steatohepatitis", "mash"],
}

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "in", "for", "to", "with", "on",
    "drug", "drugs", "trial", "trials", "failed", "failure", "why",
}


def _norm(text):
    """Lowercase and strip punctuation so "Alzheimer's" matches "alzheimers"."""
    text = (text or "").lower().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _tokens(text):
    return [t for t in _norm(text).split() if len(t) > 1 and t not in STOPWORDS]


def _split_category(raw):
    """'A1 - Off-target pathway ...' -> ('A1', 'Off-target pathway ...')."""
    raw = (raw or "").strip()
    m = re.match(r"^([A-Z]\d+)\s*[-–—:]\s*(.+)$", raw)
    if m:
        return m.group(1), m.group(2).strip()
    return "", raw


def _confidence_label(score):
    try:
        n = int(score)
    except (TypeError, ValueError):
        return "Unknown"
    if n >= 8:
        return "Higher"
    if n >= 6:
        return "Medium"
    return "Low"


def load_failures(path=FAILURES_PATH):
    entries = []
    with open(path, newline="", encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f)):
            row = {k: (row.get(k) or "").strip() for k in COLUMNS + EXTRA_COLUMNS}
            code, label = _split_category(row["ontology_category"])
            row["id"] = i
            row["category_code"] = code
            row["category_label"] = label
            row["is_verified"] = row["verified"].lower() in ("yes", "true", "1", "y")
            # facts (who, what, when, outcome) checked against the source; separate from expert review
            row["is_facts_checked"] = row["facts_checked"].lower() in ("yes", "true", "1", "y")
            row["confidence_label"] = _confidence_label(row["confidence"])
            row["_search"] = {k: _norm(row[k]) for k in FIELD_WEIGHTS}
            entries.append(row)
    return entries


FAILURES = load_failures()


def public(entry):
    """Entry without internal search fields."""
    return {k: v for k, v in entry.items() if not k.startswith("_")}


def search(query, entries=None, limit=50):
    entries = FAILURES if entries is None else entries
    tokens = _tokens(query)
    phrase = _norm(query)
    if not tokens:
        return []

    scored = []
    for e in entries:
        score = 0
        matched = set()
        for field, weight in FIELD_WEIGHTS.items():
            text = e["_search"][field]
            words = set(text.split())
            for t in tokens:
                # whole-word match counts fully, a partial match (e.g. "bace" in "bace1") counts half
                best = 0
                for alt in [t] + SYNONYMS.get(t, []):
                    if alt in words or (" " in alt and alt in text):
                        best = max(best, weight)
                    elif alt in text:
                        best = max(best, weight / 2)
                if best:
                    score += best
                    matched.add(t)
            if len(tokens) > 1 and phrase and phrase in text:
                score += weight * 2
        # Multi-word queries: require most words to match somewhere.
        if score > 0 and len(matched) >= max(1, round(len(tokens) * 0.6)):
            scored.append((score, int(e["year"] or 0), e))

    scored.sort(key=lambda s: (-s[0], -s[1]))
    return [public(e) for _, _, e in scored[:limit]]


def browse(entries=None):
    """Every entry, newest first, for the browse view shown when there is no search."""
    entries = FAILURES if entries is None else entries
    ordered = sorted(entries, key=lambda e: (-int(e["year"] or 0) if e["year"].isdigit() else 0, e["company_or_program"].lower()))
    return [public(e) for e in ordered]


def build_analysis(results):
    """
    A short written summary of the matched entries.

    Nothing here is generated by a model: every sentence is built from the
    matched rows, and every sentence lists the entries it came from, so
    each claim links to a source.

    Returns a list of {"text": str, "refs": [entry index in results]}.
    """
    if not results:
        return []

    n = len(results)
    sentences = []

    years = sorted(int(r["year"]) for r in results if r["year"].isdigit())
    span = f", from {years[0]} to {years[-1]}" if years else ""
    sentences.append({
        "text": f"{n} failed program{'s' if n != 1 else ''} in the dataset match this search{span}.",
        "refs": [],
    })

    cats = Counter(r["category_code"] for r in results if r["category_code"])
    if cats:
        code, count = cats.most_common(1)[0]
        label = next(r["category_label"] for r in results if r["category_code"] == code)
        refs = [i for i, r in enumerate(results) if r["category_code"] == code]
        sentences.append({
            "text": f"The most common failure category is {code} ({label}): {count} of {n}.",
            "refs": refs,
        })

    models = Counter(r["preclinical_model_used"] for r in results if r["preclinical_model_used"])
    if models:
        model, count = models.most_common(1)[0]
        if count > 1:
            refs = [i for i, r in enumerate(results) if r["preclinical_model_used"] == model]
            sentences.append({
                "text": f"{count} of {n} relied on the same preclinical model: {model}.",
                "refs": refs,
            })

    for i, r in enumerate(results[:3]):
        reason = r["stated_failure_reason"].rstrip(".")
        if reason:
            sentences.append({
                "text": f"{r['company_or_program']} ({r['year']}): {reason}.",
                "refs": [i],
            })

    unverified = [i for i, r in enumerate(results) if not r["is_verified"]]
    if unverified:
        sentences.append({
            "text": f"{len(unverified)} of {n} entries have not been expert-verified yet.",
            "refs": unverified,
        })

    return sentences


def stats():
    years = [int(e["year"]) for e in FAILURES if e["year"].isdigit()]
    return {
        "years": f"{min(years)}–{max(years)}" if years else "—",
        "entries": len(FAILURES),
        "verified": sum(1 for e in FAILURES if e["is_verified"]),
        "facts_checked": sum(1 for e in FAILURES if e["is_facts_checked"]),
        "indications": len({e["indication"] for e in FAILURES}),
    }
