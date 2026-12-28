from pathlib import Path
import json,hashlib,csv,collections,gzip
P=Path(__file__).parent;root=P.parents[2]
d=json.loads(gzip.decompress((P/'dataset.json.gz').read_bytes()));r=json.loads((P/'results.json').read_text());p=json.loads((P/'source-provenance.json').read_text());rows=d['rows']
assert len({(x['race_id'],x['num']) for x in rows})==len(rows)
assert len({x['raceId'] for x in d['targets']})==len(d['targets'])
assert all(t['date']<x['date'] for x in rows for t in x['review_trace'])
assert all(not x['previous_date'] or x['previous_date']<x['date'] for x in rows)
assert all(max(f['trainDates'])<f['testDate'] for f in r['folds'])
assert all(x['coverage']>=.8 for x in d['targets'])
assert all(t['date']<= '20261227' for t in d['targets'])
for x in p['publicInputFiles']+p['codeFiles']:
 assert hashlib.sha256((root/x['path']).read_bytes()).hexdigest()==x['sha256'],x['path']
with (P/'out-of-time-predictions.csv').open() as f: predictions=list(csv.DictReader(f))
for period,metrics in r['metrics'].items():
 subset=[x for x in predictions if period=='outOfTimeCumulative' or (period=='weekend' and '20261226'<=x['date']<='20261227') or (period=='beforeWeekend' and x['date']<'20261226')]
 for name,m in metrics.items():
  if name=='paired':continue
  tops={}
  for x in subset:
   key=x['race_id'];rank=(float(x[name]),-int(x['num']))
   if key not in tops or rank>tops[key][0]:tops[key]=(rank,x)
  a=[x[1] for x in tops.values()]
  assert len(a)==m['races'] and sum(int(x['y']) for x in a)==m['places'] and sum(int(x['win']) for x in a)==m['wins']
  for k in ['win','place']:
   known=[float(x[k+'_payout']) for x in a if x[k+'_payout']!='']
   assert len(known)==m[k+'ROI']['races']
   assert abs(sum(known)/len(known)-m[k+'ROI']['percent'])<1e-8
assert r['frozenModelSerializationParity'] and r['dbReads']==r['dbWrites']==r['productionChanges']==0
(P/'validation.json').write_text(json.dumps({'passed':True,'checks':['unique horse/race keys','strict before-target reviews and actual previous starts','strict earlier-date training','80% coverage','target-day cutoff respected','all source/code hashes','CSV metrics and payout denominators independently recomputed','serialized model parity checked during fitting'],'horseRows':len(rows),'races':len(d['targets']),'testRaces':r['testRaces'],'dbReads':0,'dbWrites':0},ensure_ascii=False,indent=2)+'\n')
print('All research integrity checks passed')

# Independently recompute the frozen prior estimators' weekend selections.
f=json.loads((P/'previous-frozen-weekend.json').read_text())
with (P/'previous-frozen-weekend-predictions.csv').open() as file: frozen=list(csv.DictReader(file))
for name,m in f['models'].items():
 tops={}
 for x in frozen:
  key=x['race_id'];rank=(float(x[name]),-int(x['num']))
  if key not in tops or rank>tops[key][0]:tops[key]=(rank,x)
 picks=[x[1] for x in tops.values()]
 assert len(picks)==m['races'] and sum(int(x['y']) for x in picks)==m['places'] and sum(int(x['win']) for x in picks)==m['wins']
 for key in ['win','place']:
  ps=[float(x[key+'_payout']) for x in picks if x[key+'_payout']!='']
  assert len(ps)==m[key+'ROI']['races'] and abs(sum(ps)/len(ps)-m[key+'ROI']['percent'])<1e-8
 assert f['trainThrough'][name]<'20261226'
next_models=json.loads((P/'fitted-models-for-next-week.json').read_text())
assert next_models['trainedThrough']=='20261227'
for state in next_models['models'].values(): assert len(state['trainRaceIds'])==r['datasetRaces']
for x in json.loads((P/'previous-reference.json').read_text())['files']:
 assert hashlib.sha256((root/x['path']).read_bytes()).hexdigest()==x['sha256']
print('Frozen previous-model metrics and next-week training cutoff verified')

v=json.loads((P/'validation.json').read_text());v.update(previousFrozenModelMetricsVerified=True,nextWeekTrainCutoff='20261227',previousArtifactHashesVerified=True);(P/'validation.json').write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
