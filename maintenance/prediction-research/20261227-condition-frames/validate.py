import pathlib,json,gzip,hashlib,subprocess,urllib.request,datetime,runpy
import pandas as pd,numpy as np
P=pathlib.Path;O=P(__file__).parent;ROOT=O.resolve().parents[2];load=lambda p:json.loads(P(p).read_text());plan=load(O/'plan.json');poolraw=(O/plan['calibrationExpansion']['pool']).read_bytes();assert hashlib.sha256(poolraw).hexdigest()==plan['calibrationExpansion']['poolSha256'];cal=json.loads(gzip.decompress(poolraw))['rows'];pred=json.loads(gzip.decompress((ROOT/plan['input']).read_bytes()))['rows'];assert hashlib.sha256((ROOT/plan['input']).read_bytes()).hexdigest()==plan['inputSha256'];r=load(O/'results.json');folds=load(O/'folds.json');trace=load(O/'bonus-provenance.json');ledger=load(O/'pick-ledger.json');weights=load(O/'final-frame-weights.json');summaries=load(O/'condition-summary.json');assert len({x['race_id'] for x in cal})==492 and len(cal)==6897
assert len({(x['race_id'],x['num']) for x in cal})==len(cal)
for f in folds:
 past=[x for x in cal if x['date']<f['testDate']];assert max(x['date'] for x in past)==f['trainThrough'] and f['trainThrough']<f['testDate'];assert len({x['race_id'] for x in past})==f['calibrationTrainRaces']
for x in trace:
 assert x['trainThrough']<x['testDate'] and abs(x['bonusPoints'])<=.3+1e-12
 if x['basis']:assert x['basis']['supported'] and x['basis']['horses']>=20 and x['basis']['conditionRaces']>=20 and x['basis']['frame']==x['frame']
for period,n in [('cumulative_oot',135),('latest_weekend_frozen',24)]:
 base={x['raceId'] for x in ledger if x['period']==period and x['method']=='score'};assert len(base)==n
 for method in ['score','score_missing','score_frame','score_frame_missing']:
  xs=[x for x in ledger if x['period']==period and x['method']==method];assert len(xs)==n and {x['raceId'] for x in xs}==base;assert sum(x['place'] for x in xs)==r[period][method]['places']
for x in weights['cells']:
 assert abs(x['bonusPoints'])<=.3+1e-12 and x['places']<=x['horses']
 if not x['supported']:assert x['bonusPoints']==0
for x in summaries:
 assert sum(v['horses'] for v in x['groups'].values())==sum(c['horses'] for c in weights['cells'] if c['tier']==x['tier'] and c['condition']==x['condition'])
assert weights['trainedThrough']=='20261220' and not weights['productionAdopted'];frozen=load(O/'frozen-weekend-training.json');assert not set(frozen['trainRaceIds'])&set(frozen['testRaceIds']) and frozen['trainThrough']<'20261219'
# Independent stored result checks cover full tables, not only selected horses.
checks=load(O/'frame-layout-verification.json');assert sum(len(x['checks']) for x in checks)==110 and len(checks)==8
for table in checks:assert all(x['actual']==x['derived'] for x in table['checks'])
# Record every public source used to construct the calibration pool.
manifest=load(ROOT/'prediction-data/manifest.json');files=['keiba-data.json.zip','prediction-data/manifest.json']
for f in manifest['files']:
 if f['collection'] in ['raceDays','raceResults']:
  path=ROOT/'prediction-data'/f['path'];assert hashlib.sha256(path.read_bytes()).hexdigest()==f['sha256'];files.append('prediction-data/'+f['path'])
provenance={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in files};(O/'source-provenance.json').write_text(json.dumps({'inputFiles':provenance,'poolSha256':plan['calibrationExpansion']['poolSha256'],'querySource':'public files and saved responses only','dbReads':0,'dbWrites':0},ensure_ascii=False,indent=2)+'\n')
with urllib.request.urlopen('https://mamamamamats.github.io/ma-racehorse-analysis/prediction-data/manifest.json',timeout=30) as response:remote=json.load(response)
assert remote['generation']==manifest['generation'],'Refresh required; public archive changed'
protected={}
for f in ['index.html','keiba-data.json.zip','shared-prediction-engine.js','shared-prediction-runtime.js','race-lap-ranking.js','prediction-data/manifest.json','verified-review-links.json']:
 raw=(ROOT/f).read_bytes();assert raw==subprocess.check_output(['git','show','HEAD:'+f],cwd=ROOT);protected[f]=hashlib.sha256(raw).hexdigest()
v={'passed':True,'calibrationRaces':492,'calibrationRows':6897,'sameChronologicalTestRaces':135,'frozenWeekendRaces':24,'savedLayoutTables':8,'savedLayoutHorseRows':110,'strictPastOnly':True,'bonusesBoundedAndSupportChecked':True,'allPublicInputsHashVerified':True,'publicArchiveExportedAt':remote['exportedAt'],'protectedFilesSha256':protected,'productionChanges':0,'dbReads':0,'dbWrites':0,'validatedAt':datetime.datetime.now(datetime.timezone.utc).isoformat()};(O/'validation.json').write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n');print('PASS492R calibration,135R matched test,24R frozen test; production/DB0')
