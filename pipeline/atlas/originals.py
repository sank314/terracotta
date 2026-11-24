"""Rebuild the original 100 Atlas rows: keep the 50 that name one drug and have a real, matching trial report.

Each kept row was checked by hand against the PubMed abstract of the cited report (drug, indication, outcome).
usage: python3 -I originals.py failures_original.csv orig_abstracts.json target_cache.json out.json removed.csv
"""
import csv, json, sys

# idx: (sponsor, drug, indication, stated reason (from the cited abstract), pmid, note)
KEEP = {
    0: ("Eli Lilly", "Semagacestat", "Alzheimer's disease", "Phase 3 (IDENTITY): semagacestat did not improve cognition versus placebo, the higher dose significantly worsened daily function, and it caused more skin cancers and infections.", "23883379", ""),
    1: ("Pfizer and Janssen", "Bapineuzumab", "Mild-to-moderate Alzheimer's disease", "Two Phase 3 trials: bapineuzumab did not improve clinical outcomes, despite biomarker changes in APOE e4 carriers.", "24450891", ""),
    2: ("Eli Lilly", "Solanezumab", "Mild Alzheimer's disease", "Phase 3 (EXPEDITION3): solanezumab 400 mg every 4 weeks did not significantly slow cognitive decline.", "29365294", ""),
    3: ("Myriad Genetics", "Tarenflurbil", "Mild Alzheimer's disease", "Phase 3: tarenflurbil did not slow cognitive decline or the loss of daily activities.", "20009055", ""),
    4: ("Genentech (Roche)", "Semorinemab", "Prodromal to mild Alzheimer's disease", "Phase 2 (Tauriel): semorinemab did not slow clinical progression versus placebo over 73 weeks.", "35696185", "The original entry described mild-to-moderate disease; the cited trial is in prodromal to mild disease."),
    5: ("Merck", "Verubecestat", "Prodromal Alzheimer's disease", "Phase 3 (APECS): verubecestat did not improve clinical ratings, and some measures suggested worse cognition and daily function than placebo.", "30970186", ""),
    6: ("Genentech (Roche)", "Crenezumab", "Early Alzheimer's disease", "Phase 3 (CREAD, CREAD2): both studies were stopped after an interim analysis showed CREAD was unlikely to meet its primary endpoint.", "36121669", ""),
    7: ("Biogen", "Aducanumab", "Early Alzheimer's disease", "Phase 3 (EMERGE, ENGAGE): both trials were halted on a futility analysis; later analyses showed EMERGE met its endpoints while ENGAGE did not.", "35542991", ""),
    8: ("Pfizer", "Torcetrapib", "Patients at high risk of coronary events", "Phase 3 (ILLUMINATE): torcetrapib increased mortality and cardiovascular events; an off-target effect was found, but harm from CETP inhibition itself could not be ruled out.", "17984165", ""),
    9: ("Roche", "Dalcetrapib", "Recent acute coronary syndrome", "Phase 3 (dal-OUTCOMES): dalcetrapib raised HDL cholesterol but did not reduce recurrent cardiovascular events.", "23126252", ""),
    10: ("Eli Lilly", "Evacetrapib", "High-risk vascular disease", "Phase 3 (ACCELERATE): evacetrapib improved lipid markers but did not lower cardiovascular events.", "28514624", ""),
    11: ("NovaCardia (Merck)", "Rolofylline", "Acute heart failure with renal dysfunction", "Phase 3 (PROTECT): rolofylline did not improve the primary clinical composite, renal function or 60-day outcomes; seizures occurred only in the rolofylline group.", "20925544", ""),
    12: ("Reata Pharmaceuticals", "Bardoxolone methyl", "Type 2 diabetes with stage 4 chronic kidney disease", "Phase 3 (BEACON): no reduction in kidney failure or cardiovascular death; a higher rate of cardiovascular events led to the trial's termination.", "24206459", ""),
    13: ("GlaxoSmithKline", "Darapladib", "Stable coronary heart disease", "Phase 3 (STABILITY): darapladib did not significantly reduce cardiovascular death, heart attack or stroke.", "24678955", ""),
    14: ("Sanofi", "Iniparib", "Metastatic triple-negative breast cancer", "Phase 3: adding iniparib to gemcitabine and carboplatin did not meet the co-primary endpoints of progression-free and overall survival.", "25349301", ""),
    15: ("Abbott", "Atrasentan", "Metastatic hormone-refractory prostate cancer", "Phase 3: atrasentan did not delay disease progression despite effects on PSA and bone markers.", "17886253", ""),
    16: ("Genta", "Oblimersen", "Advanced melanoma", "Phase 3: the primary endpoint, overall survival, was not met (median 9.0 vs 7.8 months, P = .077), although progression-free survival and response improved.", "16966688", ""),
    17: ("Synta Pharmaceuticals", "Ganetespib", "Advanced lung adenocarcinoma, second line", "Phase 3 (GALAXY-2): adding ganetespib to docetaxel did not improve survival.", "31829907", ""),
    21: ("Johnson & Johnson", "Tipifarnib", "Acute myeloid leukemia in older patients", "Phase 3 versus best supportive care: tipifarnib did not improve survival.", "19470696", ""),
    22: ("Pfizer", "Figitumumab", "Advanced non-adenocarcinoma non-small cell lung cancer", "Phase 3: adding figitumumab to chemotherapy did not improve overall survival, and serious and fatal treatment-related adverse events were more common (grade 5: 5% vs 1%).", "24888810", ""),
    23: ("Isis Pharmaceuticals and Eli Lilly", "Aprinocarsen", "Advanced non-small cell lung cancer", "Phase 3: adding aprinocarsen to gemcitabine and cisplatin did not improve survival, and increased thrombocytopenia and clotting events.", "16549837", ""),
    25: ("Onconova Therapeutics", "Rigosertib", "Higher-risk myelodysplastic syndromes after hypomethylating agents", "Phase 3 (ONTIME): rigosertib did not improve overall survival compared with best supportive care.", "26968357", ""),
    26: ("Novartis and Schering AG", "Vatalanib", "Previously treated metastatic colorectal cancer", "Phase 3 (CONFIRM-2): adding vatalanib to FOLFOX4 did not improve overall survival, though progression-free survival improved.", "21464401", "The original entry said progression-free survival was not improved; in this trial overall survival was the endpoint that failed."),
    27: ("Pfizer (Wyeth)", "Gemtuzumab ozogamicin", "Acute myeloid leukemia, younger patients", "Phase 3 confirmatory trial (SWOG S0106): adding gemtuzumab ozogamicin to induction or post-consolidation therapy did not improve remission, disease-free or overall survival. Pfizer withdrew Mylotarg from the US market in 2010.", "23591789", ""),
    28: ("Eli Lilly", "Tabalumab", "Systemic lupus erythematosus", "Phase 3 (ILLUMINATE-1): key efficacy endpoints did not reach statistical significance despite biological activity on the BAFF pathway.", "26338095", ""),
    29: ("Isis Pharmaceuticals", "Alicaforsen", "Crohn's disease", "Randomized placebo-controlled study: alicaforsen failed to show efficacy on any primary outcome measure.", "17296530", ""),
    34: ("Merck", "MK-0777", "Cognitive impairment in schizophrenia", "Randomized trial: MK-0777 showed little benefit for cognitive impairment.", "21145041", ""),
    40: ("Bristol-Myers Squibb", "Muraglitazar", "Type 2 diabetes", "Analysis of the Phase 2 and 3 trials: muraglitazar was associated with an excess of death, major cardiovascular events and heart failure versus placebo or pioglitazone.", "16239637", ""),
    41: ("Roche", "Aleglitazar", "Type 2 diabetes after acute coronary syndrome", "Phase 3 (AleCardio): stopped in July 2013 for futility and increased safety events; aleglitazar did not reduce cardiovascular outcomes.", "24682069", ""),
    42: ("Zafgen", "Beloranib", "Prader-Willi syndrome (hyperphagia and obesity)", "Phase 3: beloranib improved hyperphagia and weight, but dosing was stopped early because of an imbalance in venous blood clots (2 fatal pulmonary embolisms, 2 deep vein thromboses), and development ceased.", "28556449", "The original entry described general obesity; the cited trial is in Prader-Willi syndrome."),
    44: ("Eisai", "Eritoran", "Severe sepsis", "Phase 3 (ACCESS): eritoran did not reduce 28-day mortality versus placebo.", "23512062", ""),
    45: ("Eli Lilly", "Drotrecogin alfa (activated)", "Septic shock", "Phase 3 (PROWESS-SHOCK): no reduction in 28- or 90-day mortality versus placebo. Lilly withdrew Xigris worldwide in 2011.", "22616830", ""),
    46: ("PTC Therapeutics", "Ataluren", "Nonsense-mutation Duchenne muscular dystrophy", "Phase 3 (ACT DMD): change in 6-minute walk distance did not differ significantly from placebo (difference 13.0 m, p = 0.213).", "28728956", ""),
    48: ("Gilead Sciences", "Simtuzumab", "NASH with bridging fibrosis or compensated cirrhosis", "Two Phase 2b trials: simtuzumab did not reduce liver collagen or portal pressure.", "29990488", ""),
    49: ("Pfizer and Eli Lilly", "Tanezumab", "Osteoarthritis pain", "Phase 3 program: joint-safety events, including rapidly progressive osteoarthritis and joint replacements, occurred mostly in tanezumab-treated patients. Pfizer and Lilly ended development in 2021.", "37652258", ""),
    50: ("AstraZeneca", "Ximelagatran", "Stroke prevention in atrial fibrillation", "Phase 3 (SPORTIF V): as effective as warfarin, but liver-enzyme elevations raised hepatotoxicity concerns. AstraZeneca withdrew the drug (Exanta) in 2006.", "15701910", ""),
    51: ("Merck", "Aprepitant", "Major depressive disorder", "Phase 3: aprepitant did not separate from placebo, while the active control paroxetine did.", "16248986", ""),
    53: ("Pfizer", "Maraviroc", "Rheumatoid arthritis", "Randomized trial: maraviroc 300 mg twice daily did not improve signs and symptoms of active rheumatoid arthritis on methotrexate.", "22251436", ""),
    54: ("Boehringer Ingelheim", "Doramapimod (BIRB 796)", "Active Crohn's disease", "Randomized trial: no evidence of clinical efficacy for the p38 MAPK inhibitor in active Crohn's disease.", "16527696", "The original entry listed rheumatoid arthritis; the published failed trial is in Crohn's disease."),
    58: ("Immunex (Amgen) and Wyeth", "Etanercept", "Chronic heart failure", "RENAISSANCE and RECOVER (pooled as RENEWAL): etanercept had no effect on death or heart-failure hospitalization, ruling out a clinically relevant benefit.", "15023878", "The original entry grouped etanercept and infliximab; this case covers etanercept only."),
    59: ("Actelion", "Bosentan", "Severe chronic heart failure", "Phase 3 (ENABLE): bosentan did not improve the clinical course and caused early fluid retention.", "28449795", "The original entry named Roche; the ENABLE trials were run by Actelion."),
    61: ("Elan and Wyeth", "AN1792 (amyloid-beta vaccine)", "Mild to moderate Alzheimer's disease", "Phase 2a: dosing was interrupted after 6% of immunized patients developed meningoencephalitis.", "15883316", ""),
    62: ("Prothena and Roche", "Prasinezumab", "Early Parkinson's disease", "Phase 2 (PASADENA): no meaningful effect on global or imaging measures of disease progression versus placebo; infusion reactions were more common.", "35921451", ""),
    64: ("Novartis", "Mavoglurant", "Fragile X syndrome", "Two Phase 2b trials: neither met the primary endpoint of improving behavioral symptoms on the Aberrant Behavior Checklist.", "26764156", ""),
    68: ("Sanofi-Aventis", "Rimonabant", "Abdominal obesity with cardiovascular risk", "Phase 3 (CRESCENDO): the trial and the drug were stopped after regulators judged its serious neuropsychiatric effects unacceptable.", "20709233", ""),
    71: ("Merck", "Rofecoxib", "Colorectal adenoma prevention", "Phase 3 (APPROVe): rofecoxib increased cardiovascular risk in patients with a history of colorectal adenomas.", "15713943", ""),
    77: ("Incyte and Merck", "Epacadostat", "Unresectable or metastatic melanoma", "Phase 3 (ECHO-301/KEYNOTE-252): adding epacadostat to pembrolizumab did not improve progression-free or overall survival.", "31221619", ""),
    86: ("Novartis", "Secukinumab", "Moderate to severe Crohn's disease", "Phase 2: IL-17A blockade was ineffective, with more adverse events than placebo.", "22595313", "The original entry named Eli Lilly; secukinumab is Novartis's drug."),
    88: ("Gilead Sciences", "Selonsertib", "NASH with bridging fibrosis or compensated cirrhosis", "Phase 3 (STELLAR-3, STELLAR-4): 48 weeks of selonsertib did not reduce fibrosis.", "32147362", ""),
    92: ("Amgen", "Rilotumumab", "MET-positive gastric or gastro-oesophageal junction adenocarcinoma", "Phase 3 (RILOMET-1): rilotumumab did not improve outcomes; median overall survival was 8.8 months versus 10.7 months with placebo.", "28958504", "The original entry said patients were unselected; RILOMET-1 enrolled MET-positive patients."),
}
MANUAL_TARGET = {61: ("Amyloid-beta (active immunization)", "Curated from the cited report")}
TODAY = "2026-11-23"


def main():
    rows = list(csv.DictReader(open(sys.argv[1])))
    ab = json.load(open(sys.argv[2]))
    cache = json.load(open(sys.argv[3]))
    info = ab["info"]
    out, removed = [], []
    for i, r in enumerate(rows):
        if i not in KEEP:
            removed.append({"original_row": i + 1, "company_or_program": r["company_or_program"], "indication": r["indication"],
                            "year": r["year"], "source_url": r["source_url"],
                            "why_removed": "Not a single drug and indication with a matching published trial report, or the claimed failure could not be confirmed from a real source"})
            continue
        sponsor, drug, ind, reason, pmid, note = KEEP[i]
        meta = info.get(pmid) or {}
        if pmid == "23591789":
            meta = {"year": "2013", "doi": "", "journal": "Blood"}
        tgt, tsrc = "", ""
        if i in MANUAL_TARGET:
            tgt, tsrc = MANUAL_TARGET[i]
        else:
            c = cache.get(drug) or cache.get(drug.split(" (")[0]) or {}
            if c.get("status") == "ok":
                names = list(dict.fromkeys(t["target_name"] for t in c["targets"] if t.get("target_name")))
                mech = "; ".join(dict.fromkeys(t["mechanism"] for t in c["targets"] if t.get("mechanism")))
                tgt, tsrc = ("; ".join(names[:4]) or mech), f"ChEMBL {c['chembl_id']} mechanism record ({mech})"
            else:
                tgt, tsrc = r["target"], "Original entry; no curated ChEMBL mechanism found"
        notes = f"Year shown is the publication year of the cited trial report ({meta.get('journal', '')}); the failure was often announced earlier."
        if note:
            notes += " Correction: " + note
        out.append({
            "case_id": f"TC-O-{i + 1:03d}", "target": tgt, "indication": ind, "company_or_program": f"{sponsor} ({drug})",
            "year": meta.get("year", ""), "stated_failure_reason": reason,
            "mechanistic_assessment": r["mechanistic_assessment"], "preclinical_model_used": r["preclinical_model_used"],
            "ontology_category": r["ontology_category"], "confidence": r["confidence"],
            "source_url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/", "notes": notes,
            "verified": "no", "checked_by": "", "checked_date": "",
            "drug": drug, "sponsor": sponsor, "phase": "", "nct_id": "", "source_type": "Published trial report (PubMed)",
            "failure_type": "Published trial failure", "dossier_cutoff": "", "outcome_public_by": "",
            "facts_checked": "yes", "facts_checked_date": TODAY,
            "facts_check_method": "Drug, sponsor, indication and outcome checked by hand against the PubMed abstract of the cited report; the original link was replaced because it pointed to an unrelated or unresolvable page",
            "second_source_url": f"https://doi.org/{meta['doi']}" if meta.get("doi") else "",
            "target_source": tsrc,
            "mechanism_status": "Original AI-written draft (mechanism, category, preclinical model, confidence); not expert-reviewed",
            "source_license": "PubMed citation; facts summarized from the abstract" + ("; target from ChEMBL (CC BY-SA 3.0)" if tsrc.startswith("ChEMBL") else ""),
        })
    json.dump(out, open(sys.argv[4], "w"), indent=1)
    with open(sys.argv[5], "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(removed[0].keys()), quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(removed)
    with open(sys.argv[4].replace(".json", ".csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["company_or_program", "indication"])
        w.writeheader()
        for o in out:
            w.writerow({"company_or_program": o["company_or_program"], "indication": o["indication"]})
    print("kept", len(out), "removed", len(removed))


if __name__ == "__main__":
    main()
