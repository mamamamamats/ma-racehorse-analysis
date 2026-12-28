"""Whole-sample ticket/threshold exploration; no refitting scoring, DB, or live recommendation."""
import os
os.environ['OPENBLAS_NUM_THREADS']='2'
import pathlib,json,gzip,itertools,math
import numpy as np,pandas as pd
P=pathlib.Path(__file__).resolve().parent;plan=json.loads((P/'plan.json').read_text());load=lambda n:json.loads(gzip.decompress((P/n).read_bytes()));d=pd.DataFrame(load('ticket-ledger.json.gz'));r=pd.DataFrame(load('race-rankings.json.gz'));a=pd.DataFrame(load('actual-saved-formations.json.gz'))
def clean(x):
 if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
 if isinstance(x,list):return [clean(v) for v in x]
 if isinstance(x,(np.integer,np.bool_)):return x.item()
 if isinstance(x,(float,np.floating)) and not math.isfinite(x):return None
 return x
def save(n,x):
 raw=(json.dumps(clean(x),ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
 if n in ['metrics.json','threshold-grid.json','score-gap-bands.json']:
  with gzip.GzipFile(str(P/(n+'.gz')),'wb',mtime=0) as f:f.write(raw)
 else:(P/n).write_bytes(raw)
def agg(g):
 k=g[g.known==True];net=k.net.sum();paid=k.payout.sum();largest=k.payout.max() if len(k) else 0;ix=k.payout.idxmax() if len(k) else None;wo=k.drop(ix) if ix is not None else k;profit=paid-net
 return dict(eligibleRaces=len(g),settledRaces=len(k),missingRaces=len(g)-len(k),tickets=int(k.tickets.sum()),gross=int(k.gross.sum()),refund=int(k.refund.sum()),net=int(net),returnYen=int(paid),profit=int(profit),ROI=100*paid/net if net else None,hitRaces=int(k.hitRace.sum()),hitRate=100*k.hitRace.mean() if len(k) else None,largestReturnYen=int(largest),returnShareLargest=100*largest/paid if paid else None,ROIWithoutBestReturn=100*wo.payout.sum()/wo.net.sum() if wo.net.sum() else None,profitWithoutBestRace=int(profit-(k.payout-k.net).max()) if len(k) else None)
periods={'all':d,'v3':d[d.currentV3==True],'latest_weekend':d[d.date.isin(['20261226','20261227'])],'exact_replay':d[d.strictReplay==True],'coverage80':d[d.topCoverage>=.8]};metrics=[]
for period,g in periods.items():
 for (model,strategy),gg in g.groupby(['model','strategy'],sort=False):metrics.append(dict(period=period,model=model,strategy=strategy,**agg(gg)))
save('metrics.json',metrics)
# Same-race change in returned yen. Includes per-bet refunds in profit deltas.
changes=[]
for strategy,g in d.groupby('strategy',sort=False):
 b=g[g.model=='common_baseline'].set_index('race_id')
 for model,gg in g.groupby('model',sort=False):
  if model=='common_baseline':continue
  t=gg.set_index('race_id');ix=b.index.intersection(t.index);bb=b.loc[ix];tt=t.loc[ix];known=(bb.known==True)&(tt.known==True);bb=bb[known];tt=tt[known];delta=(tt.payout-tt.net)-(bb.payout-bb.net);resc=(bb.payout==0)&(tt.payout>0);lost=(bb.payout>0)&(tt.payout==0)
  changes.append(dict(model=model,strategy=strategy,races=len(tt),rescued=int(resc.sum()),lost=int(lost.sum()),changedTicketRaces=int(sum(x!=y for x,y in zip(bb.bets,tt.bets))),profitDeltaYen=int(delta.sum()),largestPositiveDelta=int(delta.max()) if len(delta) else 0,profitDeltaWithoutLargestGain=int(delta.sum()-max(0,delta.max())) if len(delta) else None))
save('changes-vs-baseline.json',changes)
# Fixed 4x4 bins, separated by engine; no outcome enters bin labels.
d['scoreBand']=pd.cut(d.topScore,[-np.inf,5,6,7,np.inf],right=False,labels=['<5','5-6','6-7','>=7']).astype(str);d['gapBand']=pd.cut(d.gap12,[-np.inf,.5,1,2,np.inf],right=False,labels=['<0.5','0.5-1','1-2','>=2']).astype(str)
bands=[]
for model in plan['focusModels']:
 for (engine,sb,gb,strategy),g in d[d.model==model].groupby(['engine','scoreBand','gapBand','strategy'],sort=False):bands.append(dict(model=model,engine=engine,scoreBand=sb,gapBand=gb,strategy=strategy,**agg(g)))
save('score-gap-bands.json',bands)
# Publish all declared score/gap thresholds rather than just profitable selections.
thresholds=[]
for model in plan['focusModels']:
 for period in ['all','v3','coverage80']:
  g=periods[period];g=g[g.model==model]
  for score,gap,gap23 in itertools.product(plan['thresholdGrid']['minTopScore'],plan['thresholdGrid']['minGap12'],plan['thresholdGrid']['minGap23']):
   sub=g[(g.topScore>=score)&(g.gap12>=gap)&(g.gap23>=gap23)]
   for strategy,gg in sub.groupby('strategy',sort=False):thresholds.append(dict(model=model,period=period,minTopScore=score,minGap12=gap,minGap23=gap23,**agg(gg),strategy=strategy))
save('threshold-grid.json',thresholds)
# Summaries display both sample support and removal of a single large return.
leaders={}
for period in ['all','v3','coverage80']:
 for model in plan['focusModels']:
  gg=[x for x in thresholds if x['period']==period and x['model']==model and x['settledRaces']>=30 and x['strategy'] in ['win_top1','wide_12','wide_1to23','quinella_12','quinella_1to23','trio_two_axis_12to345','trio_formation_1_23_2345']];leaders[period+'|'+model]=sorted(gg,key=lambda x:(-x['ROI'],-x['settledRaces'],x['minTopScore'],x['minGap12'],x['minGap23']))[:20]
save('exploratory-threshold-leaders.json',leaders)
# Fixed illustrative decision tree, declared independently of ROI; tie-free interval boundaries.
# Research prototype only: no production code or auto-purchase.
def choose(row):
 if row.topCoverage<.8:return 'skip_incomplete_scores'
 if row.topScore<5:return 'skip_low_top_score'
 if row.topScore>=6 and row.gap12>=1:return 'win_top1'
 if row.gap12<.5 and row.gap23>=1:return 'quinella_12'
 if row.gap12>=.5:return 'wide_1to23'
 if row.gap23<.5 and row.gap34>=1:return 'trio_123'
 return 'skip_no_clear_structure'
policies=[];choices=[]
for model in plan['focusModels']:
 ranks=r[r.model==model].copy();ranks['choice']=ranks.apply(choose,axis=1);mapping=ranks.set_index('race_id').choice.to_dict();sub=d[(d.model==model)&(d.apply(lambda x:mapping.get(x.race_id)==x.strategy,axis=1))]
 for period,mask in [('all',lambda x:np.ones(len(x),dtype=bool)),('v3',lambda x:x.currentV3==True),('latest_weekend',lambda x:x.date.isin(['20261226','20261227']))]:
  rr=ranks[mask(ranks)];gg=sub[mask(sub)];policies.append(dict(model=model,period=period,allRaces=len(rr),decisions=rr.choice.value_counts().to_dict(),**agg(gg)))
 for row in ranks.to_dict('records'):choices.append(row)
save('illustrative-policy.json',{'description':'Score coverage>=80%; score<5 skip; score>=6 and gap12>=1 win; gap12<.5 and gap23>=1 quinella12; gap12>=.5 wide1to23; gap23<.5 and gap34>=1 trio123; else skip. NOT ROI optimized or live ready.','metrics':policies})
with gzip.GzipFile(str(P/'illustrative-policy-choices.json.gz'),'wb',mtime=0) as f:f.write(json.dumps(clean(choices),ensure_ascii=False,allow_nan=False).encode())
actual=[]
for period,gg in [('all',a),('v3',a[a.engine=='shared-six-race-level-v3']),('latest_weekend',a[a.date.isin(['20261226','20261227'])])]:
 for strategy,g in gg.groupby('id'):
  net=g.net.sum();ret=g.payout.sum();actual.append(dict(period=period,strategy=strategy,races=int(g.races.sum()),missing=int(g.missing.sum()),insufficient=int(g.insufficient.sum()),tickets=int(g.tickets.sum()),gross=int(g.gross.sum()),refund=int(g.refund.sum()),net=int(net),returnYen=int(ret),ROI=100*ret/net if net else None,hitRaces=int(g.hitRaces.sum())))
save('actual-saved-formation-metrics.json',actual)
# Race bootstrap for prespecified all/v3 focus tables only; no confidence claims for postselected maximum.
ci=[];rng=np.random.default_rng(41)
for model in plan['focusModels']:
 for period in ['all','v3']:
  for strategy,g in periods[period][periods[period].model==model].groupby('strategy',sort=False):
   k=g[g.known==True];n=len(k)
   if not n:continue
   idx=rng.integers(n,size=(2000,n));net=k.net.to_numpy()[idx].sum(axis=1);paid=k.payout.to_numpy()[idx].sum(axis=1);v=100*paid[net>0]/net[net>0];ci.append(dict(model=model,period=period,strategy=strategy,bootstrapRaces=n,exploratoryPercentile95=[float(np.quantile(v,.025)),float(np.quantile(v,.975))],notSelectionAdjusted=True,doesNotCorrectSameSampleModelFit=True))
save('bootstrap-intervals.json',ci)
summary=dict(races=int(r.race_id.nunique()),models=int(r.model.nunique()),strategyCount=int(d.strategy.nunique()),confirmedPayoutRaces=int(d[d.known==True].race_id.nunique()),unknownPayoutRaces=int(d[d.known==False].race_id.nunique()),ledgerRows=len(d),fixedBandCells=len(bands),thresholdTrials=len(thresholds),thresholdTrialsWith30Races=sum(x['settledRaces']>=30 for x in thresholds),trainTestSplit=False,scoreRefit=False,prototypeOnly=True,dbReads=0,dbWrites=0,productionChanges=0);save('summary.json',summary);print(json.dumps(summary,indent=2))
for period in ['all','v3']:
 print(period)
 for model in plan['focusModels']:
  print(model,[(x['strategy'],x['settledRaces'],round(x['ROI'],2)) for x in metrics if x['period']==period and x['model']==model])
print('policy',policies)
