# Terracotta: Product Brief (v0)

## One-liner
Terracotta gives biotech and AI drug-discovery teams expert-checked, cited analysis of why drug programs failed, so they don't repeat the same mistakes.

Tagline on the site: "Scientific intelligence. Built on what didn't work."

## Who it's for
Small biotechs, AI drug-discovery startups, and translational research groups. Start with Alzheimer's. Oncology is the likely second area.

## What v0 does
A stranger opens helloterra.app/app, types a target, drug, or disease, and gets back in under a minute:
1. Matching failed programs from our dataset (mechanism, failure category, preclinical model, year, source link).
2. A short written analysis where every claim links to a source.
3. A verification badge and confidence flag on every entry, so users can see what has been checked.
4. A "download report as PDF" button.

## What we already have (in this repo)
- `data/failures.csv`: 1,000 failed drug programs (905 from ClinicalTrials.gov, 45 FDA rejection letters, 50 checked originals), with every fact checked against its source. `data/controls.csv`: 973 trials that succeeded. See `data/DATA_README.md` for columns, sources and how facts were checked.
- `data/lincs_cache.npy`, `data/lincs_meta.json`: LINCS gene-perturbation cache.
- `engines/discovery.py`: searches old and obscure literature (Europe PMC, PubMed) for gene-level signal.
- `engines/serendipity.py`: surfaces unexpected links using the LINCS cache.
- `engines/recursive_learning.py`: learning loop over the failures.
- Empty folders to fill: `agents/`, `static/`, `logs/`, `memory/`.

## Known problems to fix first
- No main app file loads the three engines.
- `serendipity.py` looks for differently named data files than the ones in `data/`.
- API keys must come from a `.env` file that is never committed.
- Every confidence score in the dataset is 6 or 8. Nothing is rated higher, so verification is the top priority.

## What Terracotta is NOT
- Not a figure/diagram generator.
- Not a big platform. One narrow offer first.
- Not a place for unchecked claims. One wrong entry costs us a customer.

## Long-term direction (not for v0)
Strong decision trees for specialized tasks, inspired by chess-solving methods (search, tablebases), that anyone can build. The failures dataset is the first source of known dead ends for that. Do not build this yet.

## Rules
1. All files live in the GitHub repo. If it isn't in the repo, it doesn't exist.
2. No API keys or secrets in the repo.
3. Unverified data is always labeled unverified.
4. Accuracy beats volume.

## Roles
- Cofounder: app, frontend, deployment, logging, report template.
- Phani: data verification, dataset expansion, research and strategy.
- Weekly 30-minute check-in on one number.

## Done means (2 weeks)
A stranger types a target into the app and gets a cited, honest report in under a minute. Then show it to three people before building more.

## Open decisions (Phani to fill in)
- Is the decision-tree idea a separate product or the same product later?
- Disease area to start with (default: Alzheimer's).
