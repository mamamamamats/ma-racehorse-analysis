"""Whole-sample logistic probability / break-even-odds research. No production EV approval."""
import os
os.environ['OPENBLAS_NUM_THREADS']='2';os.environ['OMP_NUM_THREADS']='2'
import pathlib,json,gzip,itertools,hashlib,math,subprocess
import numpy as np,pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler,OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss,log_loss,roc_auc_score
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];D=pd.read_csv(R/'maintenance/prediction-research/20261227-combined-all-results/all-horse-trials.csv.gz');odds=json.loads((P/'saved-win-odds.json').read_text());oddsmap={(o['race_id'],o['num']):o for o in odds};manifest=json.loads((R/'prediction-data/manifest.json').read_text());results={}
for f in manifest['files']:
 if f['collection']=='raceResults':
  for r in json.loads((R/'prediction-data'/f['path']).read_text())['documents']:results[r['raceId']]=r['result']
def clean(x):
 if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
 if isinstance(x,list):return [clean(v) for v in x]
 if isinstance(x,(np.integer,np.bool_)):return x.item()
 if isinstance(x,(float,np.floating)) and not math.isfinite(x):return None
 return x
def save(n,x):
 raw=(json.dumps(clean(x),ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
 if n.endswith('.gz'):
  with gzip.GzipFile(str(P/n),'wb',mtime=0) as f:f.write(raw)
 else:(P/n).write_bytes(raw)
nums=['topScore','gap12','gap23','fieldSize','coverage','scoreGapInteraction','gapSquared'];cats=['engine'];variants=['saved_actual','common_baseline','Lunknown50_Fhistorical10_raw_Rnone'];types={'win1':('win',[0]),'place1':('place',[0]),'wide12':('wide',[0,1]),'wide13':('wide',[0,2]),'quinella12':('quinella',[0,1]),'quinella13':('quinella',[0,2]),'exacta12':('exacta',[0,1]),'exacta13':('exacta',[0,2])};spec={'models':variants,'features':nums,'categoricalFeatures':cats,'estimator':'L2 logistic regression C=0.1, standardized numerical features and engine one-hot. No hyperparameter selection or outcome-based point-gap threshold grid.','targets':types,'minPositiveEventsForFit':5,'bootstrapReplicatesPrimary':150,'scope':'All298 eligible races, no train/test split as requested. Binary win label from full outcomes; other targets from confirmed official payouts. Same-data fit metrics only.','odds':'Saved Sportsnavi historical odds only, final/post-race, never reconstructed for losing horses. Public JSON lacks odds. Odds are NOT fitted as features due to only3 favorite observations.','productionGate':'Research-only, no automatic purchase recommendation. Need pre-race combination odds, reliable probabilities and uncertainty margin.','dbReads':0,'dbWrites':0};save('plan.json',spec)
rows=[]
for variant in variants:
 for rid,g in D.groupby('race_id',sort=True):
  col='score' if variant=='saved_actual' else variant;gg=g.sort_values([col,'score_rank','num'],ascending=[False,True,True])
  if variant=='saved_actual':gg=pd.concat([gg[gg.original_top==True],gg[gg.original_top!=True]])
  arr=gg.to_dict('records');a,b,c=arr[:3];row={'variant':variant,'race_id':rid,'date':str(a['date']),'engine':a['engine_version'],'topScore':a[col],'gap12':a[col]-b[col],'gap23':b[col]-c[col],'fieldSize':a['field_size'],'coverage':len(arr)/a['field_size'],'topNum':int(a['num']),'topName':a['name'],'topFinish':a['finish'],'winOdds':oddsmap.get((rid,int(a['num'])),{}).get('winOdds'),'oddsSource':oddsmap.get((rid,int(a['num'])),{}).get('file'),'anchorDiffersFromScoreTop':bool(a[col]<b[col]),'scoreGapInteraction':a[col]*(a[col]-b[col]),'gapSquared':(a[col]-b[col])**2}
  res=results[rid]
  for target,(typ,pos) in types.items():
   numbers=[int(arr[k]['num']) for k in pos];tab=res.get('payouts',{}).get('types',{}).get(typ);row[target+'Numbers']=numbers
   if tab and tab.get('confirmed') and not tab.get('refundAll') and not tab.get('specialPayout'):
    key=lambda n:tuple(n) if typ=='exacta' else tuple(sorted(n));amt=next((x['yen'] for x in tab['payouts'] if key(x['numbers'])==key(numbers)),0);row[target+'Yen']=amt;row[target+'Label']=int(amt>0)
   else:row[target+'Yen']=None;row[target+'Label']=int(a['win']) if target=='win1' else None
  rows.append(row)
X=pd.DataFrame(rows);save('feature-and-outcome-ledger.json.gz',rows);exports={};fitted=[];predictions=[];empirical=[];bootexports={};grid=[];rng=np.random.default_rng(271)
def model():return Pipeline([('pre',ColumnTransformer([('numeric',StandardScaler(),nums),('engine',OneHotEncoder(handle_unknown='ignore',sparse_output=False),cats)])),('fit',LogisticRegression(C=.1,max_iter=2000,random_state=271))])
def export(m):
 pre=m.named_steps['pre'];sc=pre.named_transformers_['numeric'];cat=pre.named_transformers_['engine'];return {'numericFeatures':nums,'means':sc.mean_.tolist(),'scales':sc.scale_.tolist(),'engineCategories':cat.categories_[0].tolist(),'coefficients':m.named_steps['fit'].coef_[0].tolist(),'intercept':float(m.named_steps['fit'].intercept_[0])}
for variant in variants:
 data=X[X.variant==variant].copy();primary=variant=='saved_actual'
 med=data[data.engine=='shared-six-race-level-v3'][['gap23','fieldSize','coverage']].median().to_dict();scene=[]
 for score,gap in itertools.product([4,5,6,7,8],np.arange(0,3.001,.05)):
  scene.append(dict(topScore=score,gap12=float(gap),gap23=float(med['gap23']),fieldSize=float(med['fieldSize']),coverage=float(med['coverage']),scoreGapInteraction=float(score*gap),gapSquared=float(gap*gap),engine='shared-six-race-level-v3'))
 scenarios=pd.DataFrame(scene)
 for target in types:
  valid=data[data[target+'Label'].notna()].copy();y=valid[target+'Label'].astype(int);n=len(valid);positives=int(y.sum());name=variant+'|'+target
  if positives<5 or n-positives<5:fitted.append(dict(variant=variant,target=target,status='insufficient-events',races=n,positiveEvents=positives));continue
  m=model();m.fit(valid,y);p=m.predict_proba(valid)[:,1];exports[name]=export(m);fit=dict(variant=variant,target=target,status='all-sample-fit-only',races=n,positiveEvents=positives,baseRate=float(y.mean()),brier=float(brier_score_loss(y,p)),constantBrier=float(brier_score_loss(y,np.full(n,y.mean()))),logLoss=float(log_loss(y,p)),auc=float(roc_auc_score(y,p)),split=False);fitted.append(fit)
  # Coefficients in original point units for main terms; nonlinear terms kept separate.
  fit['pointUnitCoefficients']={k:float(v) for k,v in zip(nums,m.named_steps['fit'].coef_[0][:len(nums)]/m.named_steps['pre'].named_transformers_['numeric'].scale_)}
  draws=[];sceneDraws=[];bs=[]
  if primary:
   for rep in range(150):
    ii=rng.integers(n,size=n);yy=y.iloc[ii]
    if yy.nunique()<2:continue
    mm=model();mm.fit(valid.iloc[ii],yy);bs.append(export(mm));draws.append(mm.predict_proba(valid)[:,1]);sceneDraws.append(mm.predict_proba(scenarios)[:,1])
   bootexports[name]=bs
  lo=np.quantile(draws,.1,axis=0) if draws else p;hi=np.quantile(draws,.9,axis=0) if draws else p
  for j,(_,r) in enumerate(valid.iterrows()):
   q={'variant':variant,'target':target,'race_id':r.race_id,'date':r.date,'engine':r.engine,'numbers':r[target+'Numbers'],'observedHit':int(y.iloc[j]),'actualPayoutYen':r[target+'Yen'],'predictedProbability':float(p[j]),'bootstrapP10':float(lo[j]) if primary else None,'bootstrapP90':float(hi[j]) if primary else None,'breakEvenOdds':float(1/p[j]),'bootstrapConservativeOdds':float(1/lo[j]) if primary else None,'topScore':r.topScore,'gap12':r.gap12,'gap23':r.gap23,'storedWinOdds':r.winOdds if target=='win1' else None,'oddsTiming':'historical-post-race' if target=='win1' and pd.notna(r.winOdds) else None,'purchaseRecommendation':False};predictions.append(q)
  if primary:
   pp=m.predict_proba(scenarios)[:,1];ll=np.quantile(sceneDraws,.1,axis=0);hh=np.quantile(sceneDraws,.9,axis=0)
   for j,s in enumerate(scene):grid.append({'variant':variant,'target':target,**s,'probability':float(pp[j]),'bootstrapP10':float(ll[j]),'bootstrapP90':float(hh[j]),'breakEvenOdds':float(1/pp[j]),'bootstrapConservativeOdds':float(1/ll[j]),'researchOnly':True})
 # Empirical point/odds tables for observed favorite odds, never fill unknowns with zero.
 for engine in ['all','shared-six-race-level-v3']:
  sub=data[data.winOdds.notna()];sub=sub if engine=='all' else sub[sub.engine==engine]
  for low,high in [(1,3),(3,5),(5,10),(10,20),(20,float('inf'))]:
   q=sub[(sub.winOdds>=low)&(sub.winOdds<high)];paid=q[q.win1Yen.notna()];empirical.append(dict(variant=variant,engine=engine,oddsMin=low,oddsMax=high if math.isfinite(high) else None,races=len(q),wins=int(q.win1Label.sum()),settledRaces=len(paid),returnYen=int(paid.win1Yen.sum()),ROI=float(paid.win1Yen.sum()/len(paid)) if len(paid) else None,status='insufficient-selected-historical-odds'))
save('fitted-models.json',fitted);save('model-parameters.json',exports);save('bootstrap-models.json.gz',bootexports);save('probability-ledger.json.gz',predictions);save('break-even-grid.json.gz',grid);save('observed-favorite-odds-bands.json',empirical)
# Score-only win probability => research break-even surface; no rigid point-gap boundary imposed.
boundaries=[]
for score in [4,5,6,7,8]:
 for price in [2,3,5,10]:
  sel=[x for x in grid if x['target']=='win1' and x['topScore']==score];valid=[x['gap12'] for x in sel if x['probability']*price>1];safe=[x['gap12'] for x in sel if x['bootstrapP10']*price>1];boundaries.append(dict(topScore=score,hypotheticalWinOdds=price,referenceEngine='shared-six-race-level-v3',meanModelQualifyingGaps=valid,bootstrapP10QualifyingGaps=safe,otherInputs=med,purchaseRecommendation=False,reason='Hypothetical odds; same-data fitted probabilities and selected boundary not independently validated'))
save('learned-gap-odds-boundaries.json',boundaries)
# Research ranking policy: choose type(s) by learned probabilities and actual user-input odds,
# never use post-race winning payouts as if they were pre-race losing-combination odds.
save('decision-gate.json',{'mode':'research-what-if-only','purchaseRecommendations':[],'combinationOddsCoverage':{'winFavorite':3,'place':0,'wide':0,'quinella':0,'exacta':0},'refuseMissingOdds':True,'neverFallbackFromUnattractiveWinToProfitablePair':True,'pointGapThreshold':'Implicit continuous logistic surface; no arbitrary fixed threshold','condition':'For each individual hypothetical ticket: predictedProbability * suppliedDecimalOdds > 1. Pair/multi-ticket amounts decided separately; sum expected returns divided by total stake.','probabilitiesUnvalidated':True,'noTrainTestSplit':True,'dbReads':0,'dbWrites':0})
primary=data if False else X[X.variant=='saved_actual'];summary={'races':int(X.race_id.nunique()),'variants':len(variants),'targets':len(types),'fittedModels':len(exports),'winFitRaces':298,'otherPayoutConfirmedRaces':252,'allHorseHistoricalOdds':len(odds),'primaryFavoriteHistoricalOdds':int(primary.winOdds.notna().sum()),'primaryFavoriteOddsWins':int(primary[primary.winOdds.notna()].win1Label.sum()),'oddsFeaturesFitted':False,'oddsFeatureHoldReason':'Only3 favorite odds observations, all losses; cannot learn odds-band advantage or logistic odds coefficient reliably.','trainTestSplit':False,'productionRecommendations':0,'dbReads':0,'dbWrites':0};save('summary.json',summary)
# Functional checks: serialized scorer exactly reproduces sklearn probabilities.
maxerr=0
for name,z in exports.items():
 variant,target=name.split('|');data=X[(X.variant==variant)&X[target+'Label'].notna()];a=(data[nums].to_numpy()-np.array(z['means']))/np.array(z['scales']);cat=np.array([[float(e==k) for k in z['engineCategories']] for e in data.engine]);p=1/(1+np.exp(-(np.c_[a,cat]@np.array(z['coefficients'])+z['intercept'])));expected=np.array([q['predictedProbability'] for q in predictions if q['variant']==variant and q['target']==target]);maxerr=max(maxerr,float(np.max(abs(p-expected))));assert np.allclose(p,expected,atol=1e-10)
assert len({(o['race_id'],o['num']) for o in odds})==len(odds);assert all(q['purchaseRecommendation']==False for q in predictions);save('validation.json',{'passed':True,'serializedScorerMaxAbsoluteError':maxerr,'scorersChecked':len(exports),'outcomeNotIncludedInFeatures':True,'noOddsImputation':True,'primaryFavoriteOddsOnly3':True,'dbReads':0,'dbWrites':0});print(json.dumps(summary,ensure_ascii=False));print('WIN',next(x for x in fitted if x['variant']=='saved_actual' and x['target']=='win1'));print('SCENES',[(q['topScore'],q['gap12'],round(q['probability'],3),round(q['breakEvenOdds'],2),round(q['bootstrapConservativeOdds'],2)) for q in grid if q['target']=='win1' and q['gap12'] in [0,.5,1,2]])

# Diagnostic only: independent binary models may violate event containment.
from collections import defaultdict
group=defaultdict(dict)
for q in predictions:group[(q['variant'],q['race_id'])][q['target']]=q['predictedProbability']
violations=[]
for (variant,rid),pr in group.items():
 for a,b in [('win1','place1'),('wide12','place1'),('wide13','place1'),('quinella12','wide12'),('quinella13','wide13'),('exacta12','quinella12'),('exacta13','quinella13'),('exacta12','win1'),('exacta13','win1')]:
  if a in pr and b in pr and pr[a]>pr[b]:violations.append({'variant':variant,'race_id':rid,'subset':a,'superset':b,'subsetProbability':pr[a],'supersetProbability':pr[b]})
save('probability-coherence.json',{'checkedRaceVariants':len(group),'violations':violations,'action':'All remain research-only; any such input must be held. No silently imposed probability corrections.'})
