"""Build Atlas cases from hand-picked FDA complete response letters (openFDA CRL dataset).

Each row is keyed by (file_name, letter_date). Drug and indication were read from the letter by hand.
usage: python3 -I crl_rows.py crl.json out.json
"""
import json, re, sys

# (file_name, letter_date): (sponsor, drug, indication)
PICKS = {
    ("212904Orig1s000OtherActionLtrs.pdf", "06/06/2013"): ("AVEO Pharmaceuticals", "Tivozanib", "Advanced renal cell carcinoma"),
    ("CRL_BLA761458_20251216.pdf", "12/16/2025"): ("GlaxoSmithKline", "Depemokimab", "Chronic rhinosinusitis with nasal polyps"),
    ("CRL_BLA761320_20250827.pdf", "08/27/2025"): ("Outlook Therapeutics", "Bevacizumab-vikg (ONS-5010)", "Neovascular age-related macular degeneration"),
    ("CRL_NDA220054_20261019.pdf", "10/19/2026"): ("Cristcot HCA", "Hydrocortisone acetate rectal suppository", "Ulcerative proctitis"),
    ("CRL_NDA220707_20260213.pdf", "02/13/2026"): ("Disc Medicine", "Bitopertin", "Erythropoietic protoporphyria"),
    ("CRL_NDA215455_20240808.pdf", "08/08/2024"): ("Lykos Therapeutics", "Midomafetamine (MDMA)", "Post-traumatic stress disorder"),
    ("211150Orig2s000OtherActionLtrs.pdf", "08/14/2019"): ("Bioprojet", "Pitolisant", "Cataplexy in narcolepsy"),
    ("202049_2021_Orig1s000OtherActionLtrs.pdf", "03/18/2013"): ("Pharmaxis", "Inhaled mannitol", "Cystic fibrosis"),
    ("212122_2021_Orig1s000OtherActionLtrs.pdf", "09/30/2019"): ("AstraZeneca", "Budesonide/glycopyrrolate/formoterol (Breztri)", "Chronic obstructive pulmonary disease"),
    ("022231Orig1s000OtherActionLtrs.pdf", "11/04/2009"): ("Orphan Therapeutics", "Terlipressin", "Hepatorenal syndrome type 1"),
    ("CRL_NDA219624_20251223.pdf", "12/23/2025"): ("Sanofi/Genzyme", "Tolebrutinib", "Non-relapsing secondary progressive multiple sclerosis"),
    ("209311_2018_Orig1s000OtherActionLtrs.pdf", "07/28/2017"): ("Ironshore Pharmaceuticals", "Methylphenidate modified-release (Jornay PM)", "ADHD"),
    ("CRL_BLA761440_20251023.pdf", "10/23/2025"): ("GlaxoSmithKline", "Belantamab mafodotin (DREAMM-8 regimen)", "Relapsed or refractory multiple myeloma"),
    ("214927_2024_Orig1s000OtherActionLtrs.pdf", "06/17/2021"): ("Orphazyme", "Arimoclomol", "Niemann-Pick disease type C"),
    ("201848_2024_Orig1s000OtherActionLtrs.pdf", "09/12/2013"): ("Delcath Systems", "Melphalan hepatic delivery system (Melblez Kit)", "Hepatic-dominant metastatic ocular melanoma"),
    ("CRL_BLA761524_20261113.pdf", "11/13/2026"): ("Summit Therapeutics", "Ivonescimab", "Non-small cell lung cancer"),
    ("211970_2019_Orig1s000OtherActionLtrs.pdf", "08/19/2019"): ("Sarepta Therapeutics", "Golodirsen", "Duchenne muscular dystrophy (exon 53)"),
    ("CRL_NDA202293_20120117.pdf", "01/17/2012"): ("Bristol-Myers Squibb", "Dapagliflozin", "Type 2 diabetes"),
    ("CRL_NDA210934_20241220.pdf", "12/20/2024"): ("Lexicon Pharmaceuticals", "Sotagliflozin", "Type 1 diabetes with chronic kidney disease"),
    ("213976_2024_Orig1s000OtherActionLtrs.pdf", "12/17/2021"): ("Takeda", "Budesonide oral suspension (Eohilia)", "Eosinophilic esophagitis"),
    ("CRL_NDA204569_20130628.pdf", "06/28/2013"): ("Merck & Co.", "Suvorexant", "Insomnia"),
    ("215192_2024_Orig1s000OtherActionLtrs.pdf", "03/29/2022"): ("Akebia Therapeutics", "Vadadustat", "Anemia of chronic kidney disease"),
    ("761062_2019_Orig1s000OtherActionLtrs.pdf", "07/13/2017"): ("Amgen", "Romosozumab", "Postmenopausal osteoporosis"),
    ("CRL_BLA761152_20211015.pdf", "10/15/2021"): ("Omeros", "Narsoplimab (OMS721)", "Transplant-associated thrombotic microangiopathy"),
    ("214759_2025_Orig1s000OtherActionLtrs.pdf", "07/30/2021"): ("medac", "Treosulfan", "Conditioning before allogeneic stem cell transplant (AML/MDS)"),
    ("CRL_NDA203202_20120328.pdf", "03/28/2012"): ("Chelsea Therapeutics", "Droxidopa", "Neurogenic orthostatic hypotension"),
    ("022517Orig1s000OtherActionLtrs.pdf", "01/30/2013"): ("Ferring Pharmaceuticals", "Desmopressin sublingual tablet (Nocdurna)", "Nocturia"),
    ("CRL_NDA216442_20250402.pdf", "04/02/2025"): ("Aldeyra Therapeutics", "Reproxalap", "Dry eye disease"),
    ("CRL_NDA219195_20241127.pdf", "11/27/2024"): ("Applied Therapeutics", "Govorestat", "Classic galactosemia"),
    ("210730_2020_Orig1s000OtherActionLtrs.pdf", "11/02/2018"): ("Trevena", "Oliceridine", "Acute pain"),
    ("022561Orig1s000OtherActionLtrs.pdf", "02/28/2011"): ("EMD Serono", "Cladribine tablets", "Relapsing-remitting multiple sclerosis"),
    ("206089_2019_Orig1s000OtherActionLtrs.pdf", "11/03/2014"): ("Clarus Therapeutics", "Oral testosterone undecanoate", "Male hypogonadism"),
    ("CRL_BLA761326_20240710.pdf", "07/10/2024"): ("Novo Nordisk", "Insulin icodec (NNC0148-0287)", "Type 1 diabetes"),
    ("CRL_NDA218679_20250827.pdf", "08/27/2025"): ("Saol International", "Sodium dichloroacetate", "Pyruvate dehydrogenase complex deficiency"),
    ("CRL_NDA215244_20250515.pdf", "05/15/2025"): ("Stealth BioTherapeutics", "Elamipretide", "Barth syndrome"),
    ("CRL_NDA217002_20240226.pdf", "02/26/2024"): ("Minerva Neurosciences", "Roluperidone", "Negative symptoms of schizophrenia"),
    ("CRL_NDA218828_20241219.pdf", "12/19/2024"): ("Zealand Pharma", "Glepaglutide", "Short bowel syndrome"),
    ("210933_2021_Orig1s000OtherActionLtrs.pdf", "08/07/2019"): ("Kala Pharmaceuticals", "Loteprednol etabonate 0.25% (Eysuvis)", "Dry eye disease"),
    ("CRL_NDA220049_20250818.pdf", "08/18/2025"): ("PTC Therapeutics", "Vatiquinone", "Friedreich's ataxia"),
    ("CRL_NDA219398_20260128.pdf", "01/28/2026"): ("Corcept Therapeutics", "Relacorilant", "Endogenous hypercortisolism (Cushing's syndrome)"),
    ("215559_2023_Orig1s000OtherActionLtrs.pdf", "12/23/2022"): ("Ipsen", "Palovarotene", "Fibrodysplasia ossificans progressiva"),
    ("CRL_NDA218223_20240308.pdf", "03/08/2024"): ("Mapi Pharma", "Glatiramer acetate depot", "Relapsing multiple sclerosis"),
    ("210583_2020_Orig1s000OtherActionLtrs.pdf", "05/23/2018"): ("Recro Pharma", "Meloxicam injection (Anjeso)", "Moderate-to-severe pain"),
    ("213931_2024_Orig1s000OtherActionLtrs.pdf", "07/28/2021"): ("Ardelyx", "Tenapanor", "Hyperphosphatemia in dialysis patients"),
    ("CRL_NDA219694_20251022.pdf", "10/22/2025"): ("Sydnexis", "Atropine 0.01% eye drops", "Myopia progression in children"),
    ("CRL_BLA761427_20251212.pdf", "12/12/2025"): ("LIB Therapeutics", "Lerodalcibep", "Homozygous familial hypercholesterolemia"),
    ("201110_2020_Orig1s000OtherActionLtrs.pdf", "02/28/2011"): ("Teva Women's Health", "Progesterone vaginal ring", "Luteal support in assisted reproduction"),
    ("204017_2020_Orig1s000OtherActionLtrs.pdf", "02/13/2013"): ("Agile Therapeutics", "Levonorgestrel/ethinyl estradiol patch (Twirla)", "Contraception"),
    ("205054Orig1s000OtherActionLtr.pdf", "05/29/2015"): ("ELC Group", "Leuprolide acetate depot (Lutrate)", "Advanced prostate cancer"),
    ("208352_2020_Orig1s000OtherActionLtrs.pdf", "04/28/2016"): ("Evofem", "Lactic acid/citric acid/potassium bitartrate gel (Amphora)", "Contraception"),
}

HEAD = re.compile(r"\n\s*(?:\d+\.\s*)?(CLINICAL[^\n]*|COMPLETE RESPONSE ISSUES|DEFICIENC[^\n]*|EFFECTIVENESS|Clinical(?: and Statistical)?|Complete Response Deficiencies)\s*\n")
START = re.compile(r"(cannot approve|not approve|unable to approve)[^\n]*", re.I)


def clean(s):
    s = re.sub(r"Reference ID: ?\d+.*?Page \d+", " ", s)
    s = re.sub(r"\(b\) ?\(4\)|\b(?:oe|om|oo|me|ye)\b(?= [,.)])|[©®°!|»]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def excerpt(text):
    m = START.search(text)
    body = text[m.end():] if m else text
    h = HEAD.search(body)
    seg = body[h.end():] if h else body
    seg = clean(seg)
    seg = re.sub(r"^(?:our recommendations to address these issues\.|where possible, our recommendations to address these issues\.)\s*", "", seg)
    sents = re.split(r"(?<=[.])\s+(?=[A-Z])", seg)
    out = ""
    for s in sents:
        if len(out) + len(s) > 420 and out:
            break
        out += (" " if out else "") + s
    return out[:600]


def main():
    allr = json.load(open(sys.argv[1]))
    rows = []
    for r in allr:
        key = (r["file_name"], r["letter_date"])
        if key not in PICKS:
            continue
        sponsor, drug, ind = PICKS[key]
        mm, dd, yy = r["letter_date"].split("/")
        rows.append({
            "file_name": r["file_name"], "letter_date": f"{yy}-{mm}-{dd}", "sponsor": sponsor, "drug": drug, "indication": ind,
            "company_in_letter": r.get("company_name", ""), "application": r.get("application_number", ""),
            "openfda_approval_status": r.get("approval_status", ""),
            "excerpt": excerpt(r.get("text") or ""),
            "url": "https://download.open.fda.gov/crl/" + r["file_name"],
        })
    missing = set(PICKS) - {(x["file_name"], "/".join([x["letter_date"][5:7], x["letter_date"][8:10], x["letter_date"][:4]])) for x in rows}
    print("rows", len(rows), "missing", missing)
    json.dump(rows, open(sys.argv[2], "w"), indent=1)


if __name__ == "__main__":
    main()
