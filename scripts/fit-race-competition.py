"""Regularized Plackett–Luce fit from saved scores only; includes missing-score runners."""
import math
import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp

def design(runners):
 known=[h['score'] for h in runners if isinstance(h.get('score'),(int,float)) and math.isfinite(h['score'])]
 mean=sum(known)/len(known);square=sum(s*s for s in known)/len(known)
 return np.array([[(h['score']-mean)/2,(h['score']**2-square)/8,0] if h.get('score') is not None else [0,0,1] for h in runners],dtype=float)

def fit_models(records):
 models={}
 for engine in sorted({r['engine'] for r in records}):
  cases=[];excluded=[]
  for r in records:
   if r['engine']!=engine:continue
   runners=r.get('runners',[]);top=sorted((i for i,h in enumerate(runners) if h['finish']<=3),key=lambda i:runners[i]['finish'])
   if len(runners)!=r['fieldSize'] or len(top)!=3 or [runners[i]['finish'] for i in top]!=[1,2,3]:excluded.append({'raceId':r['raceId'],'reason':'incomplete field or top-three tie'});continue
   if not any(h.get('score') is not None for h in runners):continue
   cases.append((r,design(runners),top))
  if len(cases)<30:models[engine]={'status':'insufficient','races':len(cases),'excluded':excluded};continue
  stages=[]
  for r,X,top in cases:
   alive=list(range(len(X)))
   for winner in top:
    stages.append((X[alive],alive.index(winner)));alive.remove(winner)
  ridge=.01
  def objective(beta):
   loss=0.;grad=np.zeros(3)
   for X,y in stages:
    z=X@beta;normal=logsumexp(z);p=np.exp(z-normal);loss+=normal-z[y];grad+=p@X-X[y]
   return loss/len(stages)+ridge*np.dot(beta,beta)/2,grad/len(stages)+ridge*beta
  result=minimize(objective,[.5,0,0],jac=True,method='L-BFGS-B',bounds=[(0,10),(0,5),(-5,5)])
  if not result.success:raise RuntimeError('Competition fit failed: '+result.message)
  beta=result.x;loss=0.;uniform=0.;brier=0.;wins=0;unknown_winners=0;cohort_counts={'full_scores':0,'partial_scores':0}
  for r,X,top in cases:
   z=X@beta;p=np.exp(z-logsumexp(z));winner=top[0];loss-=math.log(p[winner]);uniform+=math.log(len(p));brier+=float(sum((p[i]-int(i==winner))**2 for i in range(len(p))));wins+=int(int(np.argmax(p))==winner);unknown_winners+=int(r['runners'][winner].get('score') is None);cohort_counts['partial_scores' if any(h.get('score') is None for h in r['runners']) else 'full_scores']+=1
  models[engine]={'status':'fitted','method':'plackett-luce-top3-v1','coefficients':beta.tolist(),'features':['centered_score_div2','centered_score_square_div8','missing_score_indicator'],'ridge':ridge,'races':len(cases),'stages':len(stages),'dataThrough':max(r['date'] for r,_,_ in cases),'fitRaceIds':[r['raceId'] for r,_,_ in cases],'cohorts':cohort_counts,'unknownScoreWinners':unknown_winners,'excluded':excluded,'evaluation':{'kind':'same-data exploratory fit, not prospective validation','winLogLoss':loss/len(cases),'uniformWinLogLoss':uniform/len(cases),'multiclassBrier':brier/len(cases),'topProbabilityWins':wins},'oddsUsed':False,'marksUsed':False,'productionEVValidated':False}
 return models
