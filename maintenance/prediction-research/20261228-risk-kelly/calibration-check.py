"""Date-ordered diagnostics; saved prediction timestamps are not verified pre-off."""
import pathlib,json,gzip,runpy
import numpy as np
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];F=runpy.run_path(str(R/'scripts/fit-race-competition.py'));records=json.loads(gzip.decompress((R/'maintenance/prediction-research/20261228-whole-field/horse-ledger.json.gz').read_bytes()));records=[r for r in records if r['engine']=='shared-six-race-level-v3'];predictions=[];folds=[]
for day in sorted({r['date'] for r in records}):
 train=[r for r in records if r['date']<day];test=[r for r in records if r['date']==day];m=F['fit_models'](train).get('shared-six-race-level-v3') if train else None
 if not m or m['status']!='fitted':continue
 folds.append({'day':day,'trainingRaces':m['races'],'trainingMaxDate':max(r['date'] for r in train),'testRaces':len(test)})
 for rec in test:
  X=F['design'](rec['runners']);z=X@np.array(m['coefficients']);p=np.exp(z-z.max());p/=p.sum()
  for h,q in zip(rec['runners'],p):predictions.append({'raceId':rec['raceId'],'date':day,'num':h['num'],'known':h['score'] is not None,'p':float(q),'win':int(h['finish']==1)})
summary={'mode':'date-ordered model diagnostics; not verified pre-off predictions','folds':folds,'testRaces':len({p['raceId'] for p in predictions}),'bins':[],'productionCalibrationProven':False}
for scope in ['all','scored']:
 for low,high in [(0,.05),(.05,.1),(.1,.2),(.2,.4),(.4,1.01)]:
  g=[p for p in predictions if low<=p['p']<high and (scope=='all' or p['known'])]
  if g:summary['bins'].append({'scope':scope,'min':low,'max':high,'starts':len(g),'races':len({p['raceId'] for p in g}),'predictedMean':float(np.mean([p['p'] for p in g])),'actualWinRate':float(np.mean([p['win'] for p in g])),'wins':sum(p['win'] for p in g)})
(P/'calibration-diagnostics.json').write_text(json.dumps(summary,indent=2)+'\n');(P/'calibration-predictions.json.gz').write_bytes(gzip.compress(json.dumps(predictions).encode(),mtime=0));print(json.dumps(summary,indent=2))
