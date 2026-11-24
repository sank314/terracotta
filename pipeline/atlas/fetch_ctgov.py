import json, sys, time, urllib.request, urllib.parse
BASE="AREA[StudyType]INTERVENTIONAL AND AREA[LeadSponsorClass]INDUSTRY AND (AREA[Phase]PHASE2 OR AREA[Phase]PHASE3) AND (AREA[InterventionType]DRUG OR AREA[InterventionType]BIOLOGICAL)"
FIELDS=",".join([
 "protocolSection.identificationModule","protocolSection.statusModule",
 "protocolSection.sponsorCollaboratorsModule.leadSponsor","protocolSection.conditionsModule",
 "protocolSection.designModule","protocolSection.armsInterventionsModule.interventions",
 "protocolSection.outcomesModule.primaryOutcomes","protocolSection.descriptionModule.briefSummary",
 "resultsSection.outcomeMeasuresModule","hasResults"])
def fetch(term, extra, out):
    token=None; n=0
    with open(out,"w") as f:
        while True:
            p={"query.term":term,"pageSize":200,"fields":FIELDS,"format":"json"}; p.update(extra)
            if token: p["pageToken"]=token
            url="https://clinicaltrials.gov/api/v2/studies?"+urllib.parse.urlencode(p)
            for attempt in range(4):
                try:
                    with urllib.request.urlopen(url, timeout=120) as r: d=json.load(r); break
                except Exception as e:
                    print("retry",attempt,e,file=sys.stderr); time.sleep(5*(attempt+1))
            for s in d.get("studies",[]): f.write(json.dumps(s)+"\n"); n+=1
            token=d.get("nextPageToken")
            print(out, n, file=sys.stderr)
            if not token: break
            time.sleep(1.2)
    return n
which=sys.argv[1]
if which=="terminated":
    term=BASE+' AND AREA[OverallStatus]TERMINATED AND AREA[WhyStopped](futility OR efficacy OR "lack of" OR safety OR toxicity OR adverse OR "benefit") AND AREA[PrimaryCompletionDate]RANGE[2010-01-01,MAX]'
    print(fetch(term,{},sys.argv[2]))
elif which=="completed":
    lo,hi=sys.argv[3],sys.argv[4]
    term=BASE+f' AND AREA[OverallStatus]COMPLETED AND AREA[PrimaryCompletionDate]RANGE[{lo},{hi}]'
    print(fetch(term,{"aggFilters":"results:with"},sys.argv[2]))
