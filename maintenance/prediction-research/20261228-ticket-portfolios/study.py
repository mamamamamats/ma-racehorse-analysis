"""Frozen-score, whole-sample exploratory ticket portfolios; never live EV claims."""
import pathlib,json,gzip,itertools,hashlib,subprocess
import numpy as np,pandas as pd
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];S=P.parent/'20261228-ticket-selection';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
strategies=['win_top1','place_top1','wide_12','wide_1to23','quinella_12','quinella_1to23'];cost=np.array([1,1,1,2,1,2]);models=['common_baseline','Lunknown50_Fhistorical10_raw_Rnone','Lbaseline5_Fhistorical10_market_Rnone'];plan={'sourceStudy':str(S.relative_to(R)),'models':models,'components':strategies,'stakeUnits':10,'yenPerUnit':100,'allocation':'Nonnegative integer per-ticket units, exact total1000 yen; at most one pattern per ticket type. All valid allocations retained, no train/test split.','conditions':['all','gap12>=1','topScore>=6 & gap12>=1','gap12<0.5 & gap23>=1','coverage>=0.8 & gap12>=1'],'productionRecommendationGate':'No pre-race combination odds or validated joint-probability estimates: all results research-only regardless of realized ROI. No production recommendation until evidence supports prospective EV>100%.','dbReads':0,'dbWrites':0}
def save(n,x):
 raw=(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
 if n.endswith('.gz'):
  with gzip.GzipFile(str(P/n),'wb',mtime=0) as f:f.write(raw)
 else:(P/n).write_bytes(raw)
save('plan.json',plan)
raw=json.loads(gzip.decompress((S/'ticket-ledger.json.gz').read_bytes()));d=pd.DataFrame([x for x in raw if x['model'] in models and x['strategy'] in strategies]);del raw
alloc=set()
for wi,qi in itertools.product([2,3],[4,5]):
 for a,b,c,e in itertools.product(range(11),repeat=4):
  v=[a,b,0,0,0,0];v[wi]=c;v[qi]=e
  if np.dot(v,cost)==10:alloc.add(tuple(v))
A=np.array(sorted(alloc),dtype=int);assert (A@cost==10).all();save('allocations.json',{'components':strategies,'perTicketHundredYenUnits':A.tolist(),'count':len(A),'mixedCount':int(((A>0).sum(axis=1)>=2).sum())})
summary=[];details=[];example=[];cohorts=[];candidate_ledgers=[];rng=np.random.default_rng(2828)
examples={'単勝200＋複勝800':(2,8,0,0,0,0),'単勝200＋ワイド2点各400':(2,0,0,4,0,0),'単勝200＋複勝200＋ワイド2点各300':(2,2,0,3,0,0),'ワイド2点各300＋馬連1点400':(0,0,0,3,4,0)}
for model in models:
 g=d[d.model==model];ref=g[g.strategy=='win_top1'].set_index('race_id');known=g.pivot(index='race_id',columns='strategy',values='known').reindex(index=ref.index,columns=strategies);assert known.notna().all().all();assert (known==known.iloc[:,0].to_numpy()[:,None]).all().all();ref=ref[known.iloc[:,0]==True];ids=ref.index
 pay=g.pivot(index='race_id',columns='strategy',values='payout').reindex(index=ids,columns=strategies).to_numpy(float);refund=g.pivot(index='race_id',columns='strategy',values='refund').reindex(index=ids,columns=strategies).to_numpy(float);assert np.isfinite(pay).all()
 periods={'all':np.ones(len(ref),dtype=bool),'v3':ref.currentV3.to_numpy(bool),'v2':(ref.engine=='shared-six-v2').to_numpy(),'latest_weekend':ref.date.isin(['20261226','20261227']).to_numpy()}
 conds={'all':np.ones(len(ref),dtype=bool),'gap12>=1':(ref.gap12>=1).to_numpy(),'topScore>=6 & gap12>=1':((ref.topScore>=6)&(ref.gap12>=1)).to_numpy(),'gap12<0.5 & gap23>=1':((ref.gap12<.5)&(ref.gap23>=1)).to_numpy(),'coverage>=0.8 & gap12>=1':((ref.topCoverage>=.8)&(ref.gap12>=1)).to_numpy()}
 for period,pm in periods.items():
  for condition,cm in conds.items():
   mask=pm&cm;n=int(mask.sum())
   if not n:continue
   paid=pay[mask]@A.T;net=1000-refund[mask]@A.T;stake=net.sum(axis=0);ret=paid.sum(axis=0);roi=100*ret/stake;profit=paid-net;best=np.argmax(paid,axis=0);wo=100*(ret-paid[best,np.arange(len(A))])/(stake-net[best,np.arange(len(A))]) if n>1 else np.full(len(A),np.nan);hit=(paid>0).sum(axis=0)
   for j,v in enumerate(A):
    out=dict(model=model,period=period,condition=condition,allocationId=int(j),races=n,mixed=bool((v>0).sum()>=2),activeTypes=int((v>0).sum()),netYen=int(stake[j]),returnYen=int(ret[j]),profitYen=int(ret[j]-stake[j]),ROI=float(roi[j]),hitRaces=int(hit[j]),hitRate=float(100*hit[j]/n),lossRaces=int((profit[:,j]<0).sum()),zeroReturnRaces=int((paid[:,j]==0).sum()),ROIWithoutLargestReturn=float(wo[j]) if n>1 else None,largestReturnShare=float(paid[:,j].max()/ret[j]) if ret[j]>0 else None,profitSdYen=float(profit[:,j].std()),status='historical-only-not-prospective-EV')
    details.append(out)
    for name,e in examples.items():
     if tuple(v)==e:example.append({'name':name,**out})
   mixed=[x for x in details[-len(A):] if x['mixed']];ordered=sorted(mixed,key=lambda x:(-x['ROI'],x['profitSdYen'],x['allocationId']));qual=[x for x in mixed if x['ROI']>100 and x['races']>=30];cohorts.append(dict(model=model,period=period,condition=condition,races=n,mixedTrials=len(mixed),historicalAbove100=len(qual),largestReturnDependentAbove100=sum(x['ROIWithoutLargestReturn'] is not None and x['ROIWithoutLargestReturn']<=100 for x in qual)))
   summary.extend(ordered[:5]);
   if period=='v3' and condition=='gap12>=1':
    for name,e in examples.items():
     j=next(j for j,a in enumerate(A) if tuple(a)==e);vals=paid[:,j];nets=net[:,j];ix=rng.integers(n,size=(3000,n));ci=100*vals[ix].sum(axis=1)/nets[ix].sum(axis=1);rec=next(x for x in example if x['model']==model and x['period']==period and x['condition']==condition and x['name']==name);rec['exploratoryBootstrap95']=[float(np.quantile(ci,.025)),float(np.quantile(ci,.975))]
     for k,rid in enumerate(ids[mask]):candidate_ledgers.append(dict(model=model,name=name,race_id=rid,date=ref.loc[rid,'date'],netYen=int(nets[k]),returnYen=int(vals[k]),allocationUnits=list(e)))
save('all-trials.json.gz',details);save('top-historical-portfolios.json',summary);save('illustrative-portfolios.json',example);save('cohorts.json',cohorts);save('illustrative-race-ledger.json.gz',candidate_ledgers)
save('summary.json',dict(sourceRaces=int(d.race_id.nunique()),confirmedRaces=int(d[d.known==True].race_id.nunique()),missingPayoutRaces=int(d[d.known==False].race_id.nunique()),allocations=len(A),mixedAllocations=int(((A>0).sum(axis=1)>=2).sum()),totalTrials=len(details),historicalAbove100With30Races=sum(x['mixed'] and x['races']>=30 and x['ROI']>100 for x in details),prospectiveEVQualifiedPortfolios=0,reason='Pre-race odds and validated joint probabilities unavailable; realized ROI is not prospective EV.',split=False,dbReads=0,dbWrites=0,productionChanges=0))
save('provenance.json',dict(mainCommit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip(),frozenFiles={str(f.relative_to(R)):sha(f) for f in [S/'ticket-ledger.json.gz',S/'provenance.json',S/'plan.json']},newExternalFetches=0))
# Independent arithmetic check on example ledger and every allocation's fixed gross budget.
for x in candidate_ledgers:
 v=np.array(x['allocationUnits']);part=g if x['model']==model else d[d.model==x['model']];one=part[part.race_id==x['race_id']].set_index('strategy');assert x['returnYen']==sum(int(one.loc[s,'payout'])*int(v[i]) for i,s in enumerate(strategies));assert x['netYen']==1000-sum(int(one.loc[s,'refund'])*int(v[i]) for i,s in enumerate(strategies))
assert (A[:,2]*A[:,3]==0).all() and (A[:,4]*A[:,5]==0).all();save('validation.json',dict(passed=True,allocationBudget1000Verified=True,exampleRaceSettlementsChecked=len(candidate_ledgers),sameRaceConfirmedTypeCoverage=True,missingPayoutNotLoss=True,previousResearchUnchanged=not bool(subprocess.check_output(['git','diff','--name-only','HEAD','--',str(S.relative_to(R))],cwd=R,text=True).strip()),dbReads=0,dbWrites=0))
print(json.dumps(json.loads((P/'summary.json').read_text()),ensure_ascii=False));print([(x['model'],x['name'],x['races'],round(x['ROI'],2),round(x['ROIWithoutLargestReturn'],2)) for x in example if x['period']=='v3' and x['condition']=='gap12>=1'])

# Derived shortlist never confers purchase approval.
good=[x for x in details if x['mixed'] and x['races']>=30 and x['ROI']>100]
save('research-candidates.json.gz',{'status':'research-only-not-purchase-recommendations','candidates':good})
save('decision-gate.json',{'historicalCandidateThreshold':{'ROIAbove':100,'minimumSettledRaces':30,'minimumCountIsResearchDisplayOnly':True},'historicalCandidateTrials':len(good),'purchaseRecommendedPortfolios':[],'status':'insufficient-prospective-EV-evidence','missing':['pre-race combination odds with timestamp','validated win/place/joint probability estimates','agreed uncertainty and odds-movement margin'],'productionChanges':0,'dbReads':0,'dbWrites':0})
