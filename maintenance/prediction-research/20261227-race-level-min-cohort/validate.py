import pathlib,json,gzip,hashlib,math,collections
import numpy as np,pandas as pd
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];load=lambda n:json.loads((P/n).read_text());plan=load('plan.json');prov=load('provenance.json');d=pd.DataFrame(load('rows.json'));target=pd.DataFrame(load('targets.json'));trials=pd.read_csv(P/'horse-trials.csv.gz',dtype={'race_id':str,'date':str})
for f in prov['inputs']:assert hashlib.sha256((R/f['path']).read_bytes()).hexdigest()==f['sha256'],f['path']
assert not d.duplicated(['race_id','num']).any();assert d.race_id.nunique()==101 and target.strictMatch.sum()==60
assert set(target[target.date.isin(['20261226','20261227'])].raceId)==set(target[target.date.isin(['20261226','20261227'])&target.strictMatch].raceId)
assert target[target.date.isin(['20261226','20261227'])].shape[0]==24
assert all(x['reason']=='favorite-nonstarter' for x in load('held.json'))
evidence=json.loads(gzip.decompress((P/'run-evidence.json.gz').read_bytes()));by=collections.defaultdict(list)
for x in evidence:
 by[(x['raceId'],x['num'])].append(x);source_date=json.loads(x['sourceRaceIdentity'])[0].replace('-','');assert source_date<x['date'];assert x['referenceCount']>=5;assert 0<=x['points']<=6+1e-8
for a in d.to_dict('records'):
 runs=by[(a['race_id'],a['num'])];assert len(runs)==a['reconstructed_level_count'];assert len(set(x['sourceRaceIdentity'] for x in runs))==len(runs)
 for v in plan['variants']:
  name=v['name'];kept=[] if v['minimum'] is None else [x for x in runs if x['referenceCount']>=v['minimum']];den=len(runs) if v['denominator']=='baseline' else len(kept);expected=sum(x['points'] for x in kept)/den*.75 if den else 0
  assert abs(expected-a[name+'_bonus'])<1e-8;assert a[name+'_runs']==len(kept)
  row=trials[(trials.race_id==a['race_id'])&(trials.num==a['num'])].iloc[0];assert abs(row[name]-(a['score']-a['saved_level_bonus']+expected))<1e-8
 assert a['min100_zero_bonus']<=a['min50_zero_bonus']+1e-8<=a['baseline_bonus']+2e-8
 if a['strict_race_match']:assert a['bonus_matches'] and abs(a['saved_level_bonus']-a['baseline_bonus'])<1e-8
for _,g in trials[trials.strict_race_match].groupby('race_id'):
 assert g.sort_values(['baseline','score_rank','num'],ascending=[False,True,True]).iloc[0].original_top
for x in load('condition-cohorts.json'):
 assert all(g['maximumDate'].replace('-','')<x['date'] for g in x['groups']);assert sum(g['count'] for g in x['groups'])<=x['pastWholeReviews']
assert prov['dbReads']==prov['dbWrites']==prov['productionChanges']==0
summary={'status':'PASS','strictSavedRaces':60,'newWeekendRaces':24,'allLevelReplayRaces':101,'scoredHorseRows':len(d),'reconstructedRunRows':len(evidence),'unreproducedHorses':prov['reconstructionMismatchHorses'],'sourceDatesBeforeTargets':True,'zeroContributionBonusNeverIncreases':True,'dbReads':0,'dbWrites':0,'productionChanges':0}
(P/'validation.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary))
