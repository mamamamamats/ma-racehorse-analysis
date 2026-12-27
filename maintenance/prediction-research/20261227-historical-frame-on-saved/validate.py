"""Offline source, denominator, frame, probability and temporal-integrity checks."""
import hashlib,json,pathlib,gzip,itertools
import numpy as np,pandas as pd
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];load=lambda n:json.loads((P/n).read_text());prov=load('input-provenance.json');plan=load('plan.json');summary=load('run-summary.json')
for f in prov['inputFiles']:assert hashlib.sha256((R/f['path']).read_bytes()).hexdigest()==f['sha256'],f['path']
assert hashlib.sha256((P/'plan.json').read_bytes()).hexdigest()==summary['planSha256']
assert summary['historicalLatestDate']<'2026-01-01' and summary['savedEarliestDate']>'20251231'
s=pd.DataFrame(load('saved-runners.json'));d=pd.read_csv(P/'all-scored-trials.csv.gz',dtype={'date':str});b=pd.DataFrame(json.loads(gzip.decompress((P/'bonus-provenance.json.gz').read_bytes())))
assert len(s)==len(d)==2810 and s.race_id.nunique()==228
assert not d.duplicated(['race_id','num']).any() and d.groupby('race_id').saved_top.sum().eq(1).all()
assert len(load('held-races.json'))==3 and all(x['reasons']==['favorite-nonstarter'] for x in load('held-races.json'))
assert all(x['match'] for x in load('frame-audit.json'))
assert summary['dbReads']==summary['dbWrites']==summary['productionChanges']==0 and not summary['adopted']
# Check saved scores against original public prediction documents, not only the derived copy.
manifest=json.loads((R/'prediction-data/manifest.json').read_text());ps={}
for f in manifest['files']:
 if f['collection']=='predictions':
  for p in json.loads((R/'prediction-data'/f['path']).read_text())['documents']:ps[p['_docId']]=p
original={(pid,int(h['num'])):h.get('score') for pid,p in ps.items() for h in p['horses']}
for row in d.itertuples():assert abs(original[(row.prediction_id,row.num)]-row.score)<1e-12
assert np.isfinite(d.score).all()
for x in plan['methods']:
 m=x['name'];g=b[b.method==m];assert len(g)==len(d);assert g.bonus.abs().le(plan['capPoints']+1e-12).all();assert g.loc[g.level.isna(),'bonus'].eq(0).all()
 assert g.loc[g.level.notna(),'frameStarts'].ge(plan['minFrameStarts']).all() and g.loc[g.level.notna(),'frameRaces'].ge(plan['minFrameRaces']).all()
 assert g.originalScore.notna().all();a=d[['race_id','num','score',m]].merge(g[['raceId','num','bonus']],left_on=['race_id','num'],right_on=['raceId','num'],validate='one_to_one');assert np.allclose(a[m],a.score+a.bonus,atol=1e-12,rtol=0)
 e=g.dropna(subset=['residual']);assert np.allclose(e.bonus,np.clip(x['strength']*plan['coefficient']*e.residual,-plan['capPoints'],plan['capPoints']),atol=1e-12)
e=pd.read_csv(P/'historical-expectations.csv.gz',dtype={'race_id':str});g=e.groupby('race_id').agg(n=('horse_number','size'),uniform=('uniform_top3','sum'),market=('plackett_luce_top3_final_odds','sum'))
assert np.allclose(g.uniform,np.minimum(3,g.n)) and np.allclose(g.market,np.minimum(3,g.n),atol=1e-7)
# Independently enumerate ordered top-three outcomes for small historical fields.
h=pd.read_csv(R/'maintenance/prediction-research/20261227-jra-history-source/normalized-runners.csv.gz',dtype={'race_id':str});h=h[h.starter]
counts=h.groupby('race_id').size();probes=list(counts[(counts>=4)&(counts<=8)].index[:20]);assert len(probes)==20
for rid in probes:
 a=h[h.race_id==rid].sort_values('horse_number');prob=1/a.odds.to_numpy();prob/=prob.sum();q=np.zeros(len(a))
 for order in itertools.permutations(range(len(a)),3):
  remain=1.;p_order=1.
  for i in order:p_order*=prob[i]/remain;remain-=prob[i]
  q[list(order)]+=p_order
 actual=e[e.race_id==rid].sort_values('horse_number').plackett_luce_top3_final_odds.to_numpy();assert np.allclose(q,actual,atol=1e-10)
for x in load('metrics.json'):
 if x['period']=='all_saved':assert x['races']==228 and x['winPayoutRaces']==x['placePayoutRaces']==228
 if x['period']=='latest_weekend':assert x['races']==37
for x in load('stratified-metrics.json'):
 if x['period']=='current_engine_v3':assert x['races']==77
# The reported baseline must reproduce the actual saved favorite for every eligible race.
for _,g in d.groupby('race_id'):
 assert g.sort_values(['baseline','saved_rank','num'],ascending=[False,True,True]).iloc[0].saved_top
out={'status':'PASS','savedRaces':228,'currentEngineRaces':77,'originalScoreMatches':len(d),'sourceFrameMismatches':0,'historicalProbabilityRows':len(e),'independentTop3EnumerationRaces':len(probes),'historicalLatestDate':summary['historicalLatestDate'],'targetEarliestDate':summary['savedEarliestDate'],'dbReads':0,'dbWrites':0,'productionChanges':0}
(P/'validation.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
