"""Offline conditional payout model, not live market odds. Separate target from outcome probabilities."""
from pathlib import Path
import math,json,runpy,hashlib
import numpy as np

def features(runners,numbers,ordered=False):
 known=[h['score'] for h in runners if h.get('score') is not None]; selected=[h for h in runners if h['num'] in numbers]
 if not known or len(selected)!=len(numbers) or any(h.get('score') is None for h in selected):return None
 mean=float(np.mean(known));s=[(h['score']-mean)/2 for h in selected]
 if ordered:
  scores={h['num']:(h['score']-mean)/2 for h in selected}
  return np.array([1,*[scores[num] for num in numbers],math.log(len(runners)/12),1-len(known)/len(runners)])
 return np.array([1,float(np.mean(s)),min(s),max(s)-min(s),math.log(len(runners)/12),1-len(known)/len(runners)])

def samples(records,engine,kind):
 out=[]
 for r in records:
  if r['engine']!=engine:continue
  pay=(r.get('payouts') or {}).get('types',{}).get(kind,{})
  if not pay.get('confirmed'):continue
  for p in pay.get('payouts',[]):
   ordered=kind in ('exacta','trifecta')
   if ordered and any(not any(h['num']==num and h['finish']==i+1 for h in r['runners']) for i,num in enumerate(p['numbers'])):continue
   x=features(r['runners'],p['numbers'],ordered)
   if x is None or p['yen']<100:continue
   out.append({'raceId':r['raceId'],'date':r['date'],'numbers':p['numbers'],'features':x.tolist(),'odds':p['yen']/100})
 return out

def fit(rows):
 X=np.array([r['features'] for r in rows]);y=np.log([r['odds'] for r in rows]);penalty=np.eye(X.shape[1]);penalty[0,0]=0;beta=np.linalg.solve(X.T@X+penalty,X.T@y);res=y-X@beta
 return {'coefficients':beta.tolist(),'smearing':float(np.exp(res).mean()),'featureMin':X.min(axis=0).tolist(),'featureMax':X.max(axis=0).tolist(),'races':len({r['raceId'] for r in rows}),'samples':len(rows)}

def calibrate(rows):
 predictions=[]
 for date in sorted({r['date'] for r in rows}):
  train=[r for r in rows if r['date']<date];test=[r for r in rows if r['date']==date]
  if len({r['raceId'] for r in train})<30:continue
  model=fit(train)
  for r in test:
   logMedian=float(np.dot(r['features'],model['coefficients']));predictions.append({**r,'predictedConditionalPayout':math.exp(logMedian)*model['smearing'],'logResidual':math.log(r['odds'])-logMedian})
 if not predictions:return {'status':'insufficient-heldout-payouts','heldoutSamples':0},predictions
 residual=np.array([r['logResidual'] for r in predictions]);ratio=np.array([r['predictedConditionalPayout']/r['odds'] for r in predictions]);return {'status':'diagnostic-only','heldoutSamples':len(predictions),'heldoutRaces':len({r['raceId'] for r in predictions}),'logResidualP10':float(np.quantile(residual,.1)),'logResidualP90':float(np.quantile(residual,.9)),'medianAbsoluteLogError':float(np.median(abs(np.log(ratio)))),'medianMultiplicativeError':float(np.exp(np.median(abs(np.log(ratio))))),'withinFactor2':float(np.mean((ratio>=.5)&(ratio<=2))),'notUnconditionalMarketQuoteError':True},predictions

def estimate(runners,numbers,model,calibration):
 x=features(runners,numbers,model.get('ordered',False))
 if x is None:return {'held':'unscored selected horse'}
 if calibration.get('heldoutSamples',0)<20:return {'held':'too few chronological payout checks'}
 if np.any(x<np.array(model['featureMin'])-1e-9) or np.any(x>np.array(model['featureMax'])+1e-9):return {'held':'outside observed score/field feature range'}
 logMedian=float(x@model['coefficients']);lower=math.exp(logMedian+calibration['logResidualP10']);upper=math.exp(logMedian+calibration['logResidualP90']);central=math.exp(logMedian)*model['smearing']
 # Extreme-tail extrapolation is censored and never fed into stake optimization.
 if upper>1000:return {'held':'upper tail beyond 1000x; no asserted lower bound','display':'高配当域・推定範囲外'}
 return {'conditionalPayoutEstimate':round(max(1,central),1),'lowerScenario':max(1,math.floor(lower*10)/10),'upperScenario':max(1,math.ceil(upper*10)/10),'actualOdds':False,'intervalIsGuarantee':False,'conditionalOnHit':True}

def build_catalog(records):
 models={};diagnostics={};ledger=[]
 for engine in sorted({r['engine'] for r in records}):
  models[engine]={};diagnostics[engine]={}
  for kind in ['win','place','wide','quinella','trio','exacta','trifecta']:
   rows=samples(records,engine,kind)
   if len({r['raceId'] for r in rows})<30:continue
   model=fit(rows)
   if kind in ('exacta','trifecta'):model['ordered']=True
   cal,pred=calibrate(rows);models[engine][kind]={'model':model,'calibration':cal};diagnostics[engine][kind]={'trainRaces':model['races'],'trainSamples':model['samples'],**cal};ledger +=[{'engine':engine,'type':kind,**r} for r in pred]
 cat={'schemaVersion':1,'method':'conditional-on-hit-payout-regression','marketOddsModel':False,'features':['intercept','selectedMeanCenteredScore/2','selectedMinCenteredScore/2','selectedScoreRange/2','log(field/12)','missingFraction'],'ridge':1,'dataThrough':max(r['date'] for r in records),'models':models,'assumptions':['Only winning settled payouts observed; not all-combination market quotes','Historical snapshots not certified preoff','Payout uncertainty and outcome probability errors remain','1000x upper-tail censoring is a provisional display limit, not a learned cutoff'],'dbReads':0,'dbWrites':0}
 return cat,diagnostics,ledger

if __name__=='__main__':
 import argparse,gzip
 a=argparse.ArgumentParser();a.add_argument('--out',required=True);args=a.parse_args();R=Path(__file__).resolve().parents[1];P=R/args.out;P.mkdir(exist_ok=True,parents=True);collect=runpy.run_path(str(R/'scripts/update-ticket-calibration.py'))['collect'];records,meta=collect(R);cat,diagnostics,ledger=build_catalog(records);cat['sourceSha256']=hashlib.sha256(json.dumps(meta['sources'],sort_keys=True).encode()).hexdigest();(P/'source-provenance.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
 (P/'conditional-payout-model.json').write_text(json.dumps(cat,ensure_ascii=False,indent=2)+'\n');(P/'diagnostics.json').write_text(json.dumps(diagnostics,indent=2)+'\n');(P/'payout-validation-ledger.json.gz').write_bytes(gzip.compress(json.dumps(ledger,ensure_ascii=False).encode(),mtime=0));print(json.dumps(diagnostics,indent=2))
