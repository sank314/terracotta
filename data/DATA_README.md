# Terracotta Failure Atlas: 1,000 cases

`failures.csv` holds 1,000 failed drug programs. `controls.csv` holds 973 trials that succeeded, so a model can't score well by always predicting "fail". Built and checked on 2026-11-23.

## What's in it

| Source | Cases | What counts as a failure | Main link |
|---|---|---|---|
| ClinicalTrials.gov registry | 905 | Industry-sponsored Phase 2 or 3 drug/biologic trial, 40+ participants, that either (a) was terminated with a stated futility, efficacy, safety or benefit-risk reason, or (b) completed with posted results where every efficacy primary-endpoint p-value was above 0.05 | `https://clinicaltrials.gov/study/NCT…` |
| FDA complete response letters (openFDA) | 45 | FDA declined approval for a clinical efficacy or safety reason (letters about manufacturing, labeling, device handling or bioequivalence only were left out) | `https://download.open.fda.gov/crl/…` |
| Original curated cases | 50 | Well-known failures from the first 100-entry CSV that name one drug and have a real, matching trial report | PubMed |

- Readout years: 2017 to 2026 for registry cases, weighted to the most recent; 325 of the 1,000 cases are from 2023 or later.
- Cancer is about 23% of registry cases (capped at 35%).
- One case per drug and indication. When several trials exist, the Phase 3 and most recent trial is kept, and the others are listed in `notes`.
- Left out on purpose: infectious disease, vaccines, toxins, healthy-volunteer studies, diagnostics.

## How facts were checked

`facts_checked = yes` means the who/what/when/outcome facts were checked against the source. It does **not** mean an expert reviewed the mechanism.

- **Registry cases:** each trial was pulled twice from ClinicalTrials.gov, once through the bulk search API and once through the single-study API. Status, stop reason, primary p-values, sponsor, drug, phase and dates had to match exactly or the case was dropped. A final script re-read every row of the finished CSV against the record: 905 of 905 matched.
- **FDA letters:** drug, sponsor, indication, date and reason were read by hand from each letter's text.
- **Original cases:** drug, sponsor, indication and outcome were checked by hand against the PubMed abstract of the cited report.

## The original 100: what changed

63 of the original 100 source links opened an article that never mentions the named drug (61 of them PubMed Central links), and 23 more could not be resolved automatically. Several rows also named the wrong company.

- **Kept 50:** each now links to the real trial report, with a rewritten failure reason that matches the abstract. Corrections are noted in `notes`, for example secukinumab is Novartis (not Eli Lilly), bosentan's heart-failure trials were Actelion's, and RILOMET-1 enrolled MET-positive patients.
- **Removed 50:** listed in `removed_original_rows.csv`. These were "various programs" rows, drugs that actually succeeded (PCSK9, trastuzumab in gastric cancer, cariprazine, rocatinlimab), or failures no real source could confirm.
- **Year:** for these 50, `year` is the publication year of the cited report. The failure was often announced earlier.

## Not expert-reviewed

- `mechanistic_assessment`, `ontology_category`, `preclinical_model_used` and `confidence` are blank for registry and FDA cases.
- For the 50 original cases, these fields are the original AI-written drafts. `mechanism_status` says so.
- `verified` stays `no` everywhere until an expert signs off (`checked_by`, `checked_date`).

## Columns added for the benchmark

| Column | Meaning |
|---|---|
| `case_id` | `TC-R-` registry, `TC-F-` FDA letter, `TC-O-` original |
| `drug`, `sponsor`, `phase`, `nct_id` | As in the source |
| `source_type`, `failure_type` | Where the case came from and how it failed |
| `dossier_cutoff` | Latest date a task dossier may use. For completed trials: the day before primary completion. For terminated trials: 183 days before, since stop decisions are often announced early. For FDA letters: the day before the letter. |
| `outcome_public_by` | Earliest known date the outcome was public: registry results posting or first publication. Where neither exists, the latest registry update is used, which is only an upper bound. Blank for FDA letters, since companies usually announce within days but FDA published the letters later. |
| `facts_checked`, `facts_checked_date`, `facts_check_method` | See above |
| `second_source_url` | A PubMed article whose title names the drug and that cites the trial (registry), or the DOI of the report (original cases) |
| `target`, `target_source` | From ChEMBL's curated mechanism records when an exact drug match exists. 616 of 1,000 cases have a target. |
| `mechanism_status` | Whether the mechanism text exists and who wrote it |
| `source_license` | ClinicalTrials.gov and openFDA are public domain; ChEMBL targets are CC BY-SA 3.0 |

## Benchmark task candidates

`benchmark_candidates.csv` lists the 392 cases whose outcome became public in 2025 or later: 205 failures and 187 successes, newest first. These are the raw material for time-locked tasks, because older outcomes are likely in models' training data.

- 70 of them (44 failures, 26 successes) became public after June 30, 2026, which is safe even for models with mid-2026 training cutoffs.
- Before turning one into a task, check the model's published training cutoff and search for a company press release. `outcome_public_by` comes from the registry or a publication, and a press release may have come out earlier.
- FDA letter dates are the letter date; companies usually announce a rejection within days.

## Rebuilding it

The scripts are in `pipeline/atlas/`, in run order: `fetch_ctgov.py` → `parse.py` → `refetch.py` → `targets.py` → `crl_rows.py` → `originals.py` → `build.py` → `make_csv.py`. The raw downloads (about 500 MB) are not committed.

## atlas_deep.jsonl (deep cases, built 2026-12-10)

One line per case: all 1,000 failures in `failures.csv` and all 973 successes in `controls.csv`,
each expanded from its public ClinicalTrials.gov record by `pipeline/atlas/deep.py`.

| Field | What it holds | Where it comes from |
|---|---|---|
| `design` | Randomization, masking, comparator, arms, enrollment, dates, primary endpoints and their kind, sites, countries | Registry record |
| `numbers` | Per-arm values, p-values and effect estimates for up to three primary outcomes; dropout; serious adverse events and deaths by arm | Registry results section |
| `kind_of_failure` | A plain reading of how it failed: stopped for futility or safety, no sign of an effect, weak signal, or narrow miss | The sponsor's stop reason, or the best primary p-value |
| `came_before` | Earlier cases in the same condition and with the same target, with their outcomes | The other cases in this file |
| `warning_signs` | Things visible before the readout: small for its phase, no control arm, open label with a subjective endpoint, many primary endpoints, a run of earlier failures | Computed rules |
| `matched_case` | The most similar case with the opposite outcome, and how the two designs differed | The other cases in this file |
| `papers` | Up to five linked non-review papers | Europe PMC |
| `mechanism` | Why the biology failed | Empty for 950 failures. Needs a named expert. |

Coverage: 1,827 of 1,973 cases have full registry numbers; 95 failures (PubMed and FDA letter cases) have a summary only.

Known limits:
- Nothing in this file is expert reviewed. The rules that compute `kind_of_failure` and `warning_signs` are simple and will be wrong on some cases.
- The computed warning signs appear about as often in successes as in failures, so they do not by themselves predict failure.
- "Same condition" is matched by shared words in the indication, which is rough.
