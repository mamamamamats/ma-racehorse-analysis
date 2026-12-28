"""Research-only race bootstrap EV gates and correlated fractional Kelly. No IO or odds fetching."""
import itertools,math,runpy,pathlib
import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp
F=runpy.run_path(str(pathlib.Path(__file__).with_name('fit-race-competition.py')))

def bootstrap_coefficients(records,engine,repetitions=200,seed=20261228,block='race'):
 if block not in ['race','date']:raise ValueError('Use race or date resampling')
 cases=[]
 for r in records:
  if r['engine']!=engine:continue
  hs=r.get('runners',[]);top=sorted((i for i,h in enumerate(hs) if h['finish']<=3),key=lambda i:hs[i]['finish'])
  if len(hs)!=r['fieldSize'] or len(top)!=3 or [hs[i]['finish'] for i in top]!=[1,2,3]:continue
  cases.append((r,F['design'](hs),top))
 if len(cases)<30:raise ValueError('At least 30 eligible races required')
 maxn=max(len(x[1]) for x in cases);X=np.zeros((len(cases)*3,maxn,3));mask=np.zeros((len(cases)*3,maxn),dtype=bool);Y=np.zeros((len(cases)*3,3));units=[]
 for i,(r,x,top) in enumerate(cases):
  alive=list(range(len(x)))
  for k,winner in enumerate(top):
   j=3*i+k;X[j,:len(alive)]=x[alive];mask[j,:len(alive)]=True;Y[j]=x[winner];alive.remove(winner)
  units.append(r['raceId'] if block=='race' else r['date'])
 labels=sorted(set(units));
 if len(labels)<2:raise ValueError('Not enough independent resampling units')
 mapping={v:i for i,v in enumerate(labels)};group=np.array([mapping[v] for v in units]);rng=np.random.default_rng(seed);samples=[]
 for _ in range(repetitions):
  counts=rng.multinomial(len(labels),np.full(len(labels),1/len(labels)));cw=counts[group];sw=np.repeat(cw,3).astype(float);sw/=sw.sum()
  def objective(beta):
   z=X@beta;z=np.where(mask,z,-np.inf);denom=logsumexp(z,axis=1);p=np.exp(z-denom[:,None]);loss=float(sw@(denom-Y@beta)+.005*np.dot(beta,beta));gradient=np.sum(sw[:,None]*(np.einsum('ij,ijk->ik',p,X)-Y),axis=0)+.01*beta;return loss,gradient
  fit=minimize(objective,[.5,0,0],jac=True,method='L-BFGS-B',bounds=[(0,10),(0,5),(-5,5)])
  if not fit.success:raise RuntimeError('Bootstrap fitting failed: '+fit.message)
  samples.append(fit.x.tolist())
 return {'coefficients':samples,'races':len(cases),'resamplingUnits':len(labels),'block':block,'seed':seed,'repetitions':repetitions,'parameterUncertaintyOnly':True}

def scenarios(runners,coefficients):
 n=len(runners);orders=np.array(list(itertools.permutations(range(n),3)),dtype=int);X=F['design'](runners);betas=np.atleast_2d(np.asarray(coefficients,dtype=float));z=betas@X.T;w=np.exp(np.maximum(z-z.max(axis=1,keepdims=True),-40));allw=w.sum(axis=1)
 p=np.empty((len(betas),len(orders)))
 for i in range(n):
  remaining_i=[j for j in range(n) if j!=i];second=w[:,remaining_i].sum(axis=1)
  for j in remaining_i:
   remaining=[k for k in remaining_i if k!=j];ix=np.flatnonzero((orders[:,0]==i)&(orders[:,1]==j));third=w[:,remaining].sum(axis=1);p[:,ix]=(w[:,i]/allw*w[:,j]/second)[:,None]*w[:,orders[ix,2]]/third[:,None]
 if not np.allclose(p.sum(axis=1),1,atol=1e-10):raise RuntimeError('Scenario probabilities do not sum to one')
 return orders,p

def ticket_matrix(orders,runners,tickets):
 nums=np.array([r['num'] for r in runners]);finishes=nums[orders];field=len(runners);columns=[]
 for t in tickets:
  ns=t['numbers'];kind=t['type'];a=np.isin(finishes,ns)
  if len(set(ns))!=len(ns) or any(n not in nums for n in ns):raise ValueError('Invalid horse numbers')
  if kind=='win' and len(ns)==1:hit=finishes[:,0]==ns[0]
  elif kind=='place' and len(ns)==1:hit=a[:,:3 if field>=8 else 2].any(axis=1)
  elif kind=='quinella' and len(ns)==2:hit=a[:,:2].sum(axis=1)==2
  elif kind=='wide' and len(ns)==2:hit=a.sum(axis=1)==2
  elif kind=='trio' and len(ns)==3:hit=a.sum(axis=1)==3
  else:raise ValueError('Unsupported ticket')
  columns.append(hit.astype(float))
 return np.column_stack(columns) if columns else np.empty((len(orders),0))

def gate(probabilities,odds,minimum_positive_fraction=.9,target=1.0):
 p=np.asarray(probabilities,dtype=float)
 if p.ndim!=1 or not len(p) or np.any(~np.isfinite(p)) or np.any((p<0)|(p>1)) or not 0<minimum_positive_fraction<1:raise ValueError('Invalid probability ensemble')
 if not math.isfinite(odds) or odds<1:raise ValueError('Actual odds at least one required')
 low=float(np.quantile(p,1-minimum_positive_fraction));positive=float(np.mean(p*odds>target));mean=float(p.mean())
 return {'meanProbability':mean,'lowerProbability':low,'meanExpectedReturnPercent':100*mean*odds,'lowerExpectedReturnPercent':100*low*odds,'positiveFitFraction':positive,'accepted':low*odds>target and positive>=minimum_positive_fraction,'meanRequiredOdds':(math.floor(target/mean*10+1e-8)+1)/10 if mean>0 else None,'conservativeRequiredOdds':(math.floor(target/low*10+1e-8)+1)/10 if low>0 else None,'notPosteriorProfitProbability':True}

def allocate_joint(hit_matrix,state_probabilities,odds,bankroll,race_cap=1000,fraction=.25,unit=100):
 H=np.asarray(hit_matrix,dtype=float);q=np.asarray(state_probabilities,dtype=float);prices=np.asarray(odds,dtype=float)
 if not all(isinstance(v,(int,float,np.number)) and not isinstance(v,bool) and math.isfinite(float(v)) for v in [bankroll,race_cap,fraction,unit]) or bankroll<=0 or race_cap<=0 or not 0<fraction<=1 or unit<=0 or q.ndim!=1 or not np.isclose(q.sum(),1) or H.shape!=(len(q),len(prices)) or np.any(~np.isfinite(prices)) or np.any(prices<1) or np.any(~np.isfinite(q)) or np.any(q<0) or np.any(~np.isfinite(H)) or np.any((H<0)|(H>1)):raise ValueError('Invalid bankroll, odds, or scenario inputs')
 if not len(prices):return {'stakes':[],'spent':0,'status':'no eligible quoted tickets'}
 R=H*prices-1;cap=min(.95,race_cap/(bankroll*fraction))
 def objective(x):
  wealth=1+R@x
  if np.any(wealth<=0):return 1e20,np.zeros(len(x))
  return -float(q@np.log(wealth)),-(q/wealth)@R
 fit=minimize(objective,np.zeros(len(prices)),jac=True,method='SLSQP',bounds=[(0,cap)]*len(prices),constraints=[{'type':'ineq','fun':lambda x:cap-x.sum(),'jac':lambda x:-np.ones(len(x))}],options={'ftol':1e-12,'maxiter':300})
 if not fit.success:raise RuntimeError('Joint Kelly optimization failed: '+fit.message)
 full=fit.x*bankroll;stakes=np.floor(np.maximum(0,full*fraction)/unit+1e-9)*unit;spent=float(stakes.sum());paid=H@(prices*stakes)
 if spent>race_cap+1e-6:raise RuntimeError('Race budget exceeded')
 return {'stakes':stakes.tolist(),'fullKellyStakes':full.tolist(),'spent':spent,'unspentRaceBudget':race_cap-spent,'fraction':fraction,'expectedReturnPercent':float(q@paid/spent*100) if spent else None,'profitFraction':float(q@(paid>spent+1e-7)) if spent else None,'lossFraction':float(q@(paid<spent-1e-7)) if spent else None,'allMissFraction':float(q@(paid==0)) if spent else None,'expectedLogWealthChange':float(q@np.log(1+(paid-spent)/bankroll)),'status':'research trial only' if spent else 'below minimum unit or no positive allocation'}

def plan(runners,bootstrap_betas,tickets,bankroll,race_cap=1000,fraction=.25):
 if not tickets:return {'held':'Actual odds required; no purchase allocation','stakes':[]}
 keys=[(t['type'],tuple(sorted(t['numbers']))) for t in tickets]
 if len(set(keys))!=len(keys):raise ValueError('Duplicate quoted ticket')
 if any(any(h['num'] in t['numbers'] and h.get('score') is None for h in runners) for t in tickets):raise ValueError('Cannot recommend an individually unscored runner')
 orders,P=scenarios(runners,bootstrap_betas);H=ticket_matrix(orders,runners,tickets);probs=P@H;gates=[gate(probs[:,i],t['odds']) for i,t in enumerate(tickets)];indices=[i for i,g in enumerate(gates) if g['accepted']]
 if not indices:return {'held':'No quoted tickets pass the conservative EV gate','gates':gates,'stakes':[]}
 allocation=allocate_joint(H[:,indices],P.mean(axis=0),[tickets[i]['odds'] for i in indices],bankroll,race_cap,fraction)
 return {'gates':gates,'allocation':allocation,'selectedInputIndices':indices,'onlyQuotedTicketsCompared':True,'jointScenariosUsed':True,'riskMethod':'90% resample EV gate + quarter joint Kelly + round down to 100 yen','bankrollIsNotRaceBudget':True,'productionProfitValidated':False}
