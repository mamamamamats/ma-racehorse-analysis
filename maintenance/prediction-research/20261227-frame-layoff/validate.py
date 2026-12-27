import pathlib,json,gzip,hashlib,subprocess,datetime,urllib.request
import numpy as np,pandas as pd
P=pathlib.Path;O=P(__file__).parent;ROOT=O.resolve().parents[2];load=lambda p:json.loads(P(p).read_text());plan=load(O/'plan.json');source=ROOT/plan['input'];assert hashlib.sha256(source.read_bytes()).hexdigest()==plan['sha256'];data=json.loads(gzip.decompress(source.read_bytes()));rows=data['rows'];r=load(O/'results.json');picks=load(O/'pick-ledger.json');folds=load(O/'folds.json');snap=load(O/'saved-penalty-picks.json');states=load(O/'models-frozen-for-next-results.json');assert states['trainedThrough']=='20261220' and not states['productionAdopted']
for f in folds:
 prior=[x for x in rows if x['date']<f['testDate']]
 assert f['trainThrough']<f['testDate'] and f['trainRaces']==len({x['race_id'] for x in prior}) and f['trainRaces']>=36 and len({x['date'] for x in prior})>=3
for x in rows:assert all(t['date']<x['date'] for t in x['review_trace'])
for period,count in [('all_oot',135),('latest_weekend_frozen',24)]:
 base={x['raceId'] for x in picks if x['period']==period and x['method']=='score'};assert len(base)==count
 for method in r['metrics'][period]:
  if method=='paired':continue
  selected=[x for x in picks if x['period']==period and x['method']==method];assert len(selected)==count and {x['raceId'] for x in selected}==base;assert sum(x['place'] for x in selected)==r['metrics'][period][method]['places']
for period,count in [('previous',40),('latest',37)]:
 for method in r['savedForecastPenalties'][period]:
  selected=[x for x in snap if x['period']==period and x['method']==method];assert len(selected)==count and len({x['raceId'] for x in selected})==count
  for x in selected:
   decrease=x['originalScore']-x['trialScore'];assert decrease>=-1e-9
   cap=.5 if method=='penalty_both' else .25 if method!='score' else 0;assert decrease<=cap+1e-9
coverage=r['coverage'];assert coverage['latestWeekendPreviousStartKnownRows']==0;assert coverage['truePreviousStartKnownRows']==664;assert coverage['frameDiscrepancies']==17
cv=pd.read_csv(O/'out-of-time.csv',dtype={'date':str});unknown=cv.gap_days.isna();assert cv.loc[unknown,['layoff3','layoff6']].isna().all().all();assert cv.post_fraction.between(0,1).all()
for key in plan['models']:assert cv[key].between(0,1).all()
frozen=load(O/'frozen-weekend-training.json');assert frozen['trainThrough']=='20261213';assert not set(frozen['trainRaceIds'])&set(frozen['testRaceIds']);assert all(len(v['trainRaceIds'])==174 for v in states['models'].values())
# Confirm that the latest public source still does not contain new current-week outcomes.
url='https://mamamamamats.github.io/ma-racehorse-analysis/prediction-data/manifest.json'
with urllib.request.urlopen(url,timeout=30) as response:remote=json.load(response)
local=load(ROOT/'prediction-data/manifest.json');assert remote['generation']==local['generation'],'New public data exists; refresh before reporting'
protected={}
for f in ['index.html','keiba-data.json.zip','shared-prediction-engine.js','shared-prediction-runtime.js','race-lap-ranking.js','prediction-data/manifest.json','verified-review-links.json','maintenance/prediction-research/20261221/fitted-models-for-next-week.json']:
 raw=(ROOT/f).read_bytes();assert raw==subprocess.check_output(['git','show','HEAD:'+f],cwd=ROOT);protected[f]=hashlib.sha256(raw).hexdigest()
report={'passed':True,'checks':['same race cohorts135/24 and40/37','strict prior-date features/train folds','bounded subtractive penalties only','unknown layoff flags remain missing','normalized posts in0..1','models frozen throughDec20; replay agreement asserted in study','17 saved-frame conflicts kept separate','production and prior frozen models unchanged'],'publicArchiveExportedAt':remote['exportedAt'],'sourceInputSha256':plan['sha256'],'protectedFiles':protected,'dbReads':0,'dbWrites':0,'productionChanges':0,'validatedAtUTC':datetime.datetime.now(datetime.timezone.utc).isoformat()};(O/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print('PASS: chronological/cohort/penalty/missingness/source invariants; DB0, production0')
