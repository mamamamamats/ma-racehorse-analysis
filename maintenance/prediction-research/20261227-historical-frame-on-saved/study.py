"""Historical-only frame weights applied to saved (never recomputed) forecast scores."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='2'
import json,pathlib,hashlib,math,itertools,gzip
import numpy as np,pandas as pd
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];load=lambda p:json.loads(pathlib.Path(p).read_text());plan=load(P/'plan.json')
def save(n,x):(P/n).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def field_bin(x):return '2-7' if x<=7 else '8-11' if x<=11 else '12-15' if x<=15 else '16-18'
h=pd.read_csv(R/'maintenance/prediction-research/20261227-jra-history-source/normalized-runners.csv.gz',dtype={'race_id':str});h=h[h.starter].copy().reset_index(drop=True);t=pd.DataFrame(load(P/'saved-runners.json'))
assert h.date.max()<'2026-01-01' and t.date.min()>'20251231';assert h.bracket.between(1,8).all();assert not h.duplicated(['race_id','horse_number']).any()
h['uniform_top3']=np.minimum(3,h.field_size)/h.field_size;t['field_bin']=t.field_size.map(field_bin);h['plackett_luce_top3_final_odds']=np.nan
# Exact Plackett–Luce top-three inclusion probabilities, conditional on inverse-odds strengths.
# Do not use the 2026 targets' odds, popularity or finish in this calculation.
for rid,g in h.groupby('race_id',sort=False):
 if g.odds.isna().any() or (g.odds<=0).any():continue
 n=len(g)
 if n<=3:q=np.ones(n)
 else:
  p=(1/g.odds.to_numpy(dtype=float));p/=p.sum();den=1-p[:,None]-p[None,:];np.fill_diagonal(den,1)
  A=(p[:,None]*p[None,:]/(1-p[:,None]))/den;np.fill_diagonal(A,0)
  second=p*((p/(1-p)).sum()-p/(1-p));third=p*(A.sum()-A.sum(axis=0)-A.sum(axis=1));q=p+second+third
 assert np.max(q)<=1+1e-9 and np.min(q)>=-1e-9 and abs(q.sum()-min(3,n))<1e-7
 h.loc[g.index,'plackett_luce_top3_final_odds']=q
print('historical expectations ready',len(h),flush=True)
# Save a compact auditable expectations ledger; public original rows are hash-linked in provenance.
h[['race_id','horse_number','uniform_top3','plackett_luce_top3_final_odds']].to_csv(P/'historical-expectations.csv.gz',index=False,compression={'method':'gzip','mtime':0})
cache={};tables=[]
def weights(start,expected):
 key=(start,expected)
 if key in cache:return cache[key]
 train=h[h.year>=start].copy()
 if expected!='uniform_top3':
  valid=train.groupby('race_id')[expected].transform(lambda x:x.notna().all());train=train[valid]
 ret=[]
 for level,keys in enumerate(plan['hierarchy']):
  g=train.groupby(keys+['bracket'],observed=True,dropna=False).agg(starts=('top3','size'),races=('race_id','nunique'),actual=('top3','sum'),expected=(expected,'sum')).reset_index()
  condition=g.groupby(keys,observed=True,dropna=False).agg(condition_starts=('starts','sum'),condition_actual=('actual','sum'),condition_expected=('expected','sum')).reset_index();g=g.merge(condition,on=keys,validate='many_to_one')
  g['residual']=(g.actual-g.expected)/(g.starts+plan['shrinkRunnerEquivalent'])-(g.condition_actual-g.condition_expected)/(g.condition_starts+plan['shrinkRunnerEquivalent']);g['eligible']=(g.starts>=plan['minFrameStarts'])&(g.races>=plan['minFrameRaces']);g['level']=level;g['trainStartYear']=start;g['expectation']=expected;tables.append(g)
  ret.append({tuple(row[k] for k in keys)+ (int(row['bracket']),):row for row in g.to_dict('records')})
 cache[key]=ret;return ret
provenance=[];pick_ledgers=[];metric_rows=[];differences=[]
def pick(data,col):return data.sort_values(['race_id',col,'saved_rank','num'],ascending=[True,False,True,True]).groupby('race_id',sort=True).head(1).copy()
def metric(data):
 n=len(data);ret={'races':n,'wins':int(data.win.sum()),'top3':int(data.top3.sum()),'winPct':float(data.win.mean()*100) if n else None,'top3Pct':float(data.top3.mean()*100) if n else None}
 for kind in ['win','place']:
  valid=data[data[kind+'_payout'].notna()];ret[kind+'PayoutRaces']=len(valid);ret[kind+'ROI']=float(valid[kind+'_payout'].sum()/len(valid)) if len(valid) else None
 return ret
for method in [{'name':'baseline'}]+plan['methods']:
 name=method['name'];bonus=np.zeros(len(t));used={};proven=[]
 if name!='baseline':
  learned=weights(method['startYear'],method['expectation'])
  for i,row in enumerate(t.to_dict('records')):
   record=None;chosen=None
   for level,keys in enumerate(plan['hierarchy']):
    key=tuple(row[k] for k in keys)+(int(row['bracket']),);r=learned[level].get(key)
    if r is not None and r['eligible']:record=r;chosen=level;break
   raw=0 if record is None else method['strength']*plan['coefficient']*record['residual'];bonus[i]=np.clip(raw,-plan['capPoints'],plan['capPoints'])
   proven.append({'method':name,'raceId':row['race_id'],'num':row['num'],'bracket':row['bracket'],'originalScore':row['score'],'bonus':float(bonus[i]),'trialScore':float(row['score']+bonus[i]),'level':chosen,'condition':None if record is None else {k:row[k] for k in plan['hierarchy'][chosen]},'frameStarts':None if record is None else record['starts'],'frameRaces':None if record is None else record['races'],'frameTop3':None if record is None else record['actual'],'frameExpectedTop3':None if record is None else record['expected'],'residual':None if record is None else record['residual'],'trainYears':[method['startYear'],2025]})
  provenance+=proven
 t[name]=t.score+bonus
 periods={'all_saved':t,'previous_weekend':t[t.date.isin(plan['secondaryPeriods']['previousWeekend'])],'latest_weekend':t[t.date.isin(plan['secondaryPeriods']['latestAvailableWeekend'])],'prior_day_saved':t[t.timing=='prior-day']}
 for period,data in periods.items():
  selection=pick(data,name);base=pick(data,'baseline') if name!='baseline' else selection
  assert set(selection.race_id)==set(base.race_id)
  if name=='baseline':assert selection.saved_top.all()
  a=base.set_index('race_id');b=selection.set_index('race_id');pair=pd.DataFrame({'date':a.date,'base_num':a.num,'trial_num':b.num,'winDelta':b.win-a.win,'top3Delta':b.top3-a.top3,'winPayoutDelta':b.win_payout-a.win_payout,'placePayoutDelta':b.place_payout-a.place_payout});changed=pair.base_num!=pair.trial_num
  result={'period':period,'method':name,**metric(selection),'changedFavorites':int(changed.sum()),'gainedTop3':int((pair.top3Delta==1).sum()),'lostTop3':int((pair.top3Delta==-1).sum()),'top3DifferencePP':float(pair.top3Delta.mean()*100) if len(pair) else None,'testDates':int(pair.date.nunique())}
  if pair.date.nunique()>=3:
   days=pair.groupby('date').agg(n=('top3Delta','size'),delta=('top3Delta','sum'));rng=np.random.default_rng(17);idx=rng.integers(0,len(days),(4000,len(days)));v=days.delta.to_numpy()[idx].sum(axis=1)/days.n.to_numpy()[idx].sum(axis=1)*100;result['dateBootstrap95PP']=[float(x) for x in np.quantile(v,[.025,.975])]
  metric_rows.append(result)
  for r in selection.to_dict('records'):pick_ledgers.append({'period':period,'method':name,**{k:r[k] for k in ['race_id','prediction_id','date','race_name','race_number','venue','surface','distance','going','num','name','bracket','score','finish','win','top3','win_payout','place_payout','timing']},'trial_score':r[name],'bonus':r[name]-r['score']})
  if period=='all_saved' and name!='baseline':
   by=selection.set_index('race_id')
   for rid in pair.index[changed]:
    before=a.loc[rid].to_dict();after=by.loc[rid].to_dict();differences.append({'method':name,'raceId':rid,'date':before['date'],'venue':before['venue'],'raceNumber':before['race_number'],'raceName':before['race_name'],'before':{k:before[k] for k in ['num','name','bracket','score','finish','win','top3']},'after':{k:after[k] for k in ['num','name','bracket','score','finish','win','top3']},'bonusBefore':float(before[name]-before['score']),'bonusAfter':float(after[name]-after['score']),'top3Delta':int(after['top3']-before['top3'])})
pd.concat(tables,ignore_index=True).to_csv(P/'historical-frame-weights.csv.gz',index=False,compression={'method':'gzip','mtime':0});t.to_csv(P/'all-scored-trials.csv.gz',index=False,compression={'method':'gzip','mtime':0})
# Pandas generates NaN for nonfinishers; normalize JSON without changing numeric outcomes.
def clean(x):
 if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
 if isinstance(x,list):return [clean(v) for v in x]
 return None if isinstance(x,(float,np.floating)) and not math.isfinite(x) else int(x) if isinstance(x,np.integer) else bool(x) if isinstance(x,np.bool_) else x
save('metrics.json',clean(metric_rows));save('pick-ledger.json',clean(pick_ledgers));save('changed-favorites.json',clean(differences));
with gzip.GzipFile(str(P/'bonus-provenance.json.gz'),'wb',mtime=0) as out:out.write((json.dumps(clean(provenance),ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())
save('run-summary.json',{'historicalRaces':int(h.race_id.nunique()),'historicalStarts':len(h),'marketExpectedKnownStarts':int(h.plackett_luce_top3_final_odds.notna().sum()),'historicalLatestDate':h.date.max(),'savedEarliestDate':str(t.date.min()),'savedRaces':int(t.race_id.nunique()),'savedScoredRunners':len(t),'coverageByVenue':t.groupby('venue').race_id.nunique().to_dict(),'methods':len(plan['methods']),'primary':plan['primary'],'planSha256':hashlib.sha256((P/'plan.json').read_bytes()).hexdigest(),'dbReads':0,'dbWrites':0,'productionChanges':0,'adopted':False})
print(json.dumps(clean([r for r in metric_rows if r['period'] in ['all_saved','latest_weekend']]),ensure_ascii=False,indent=2))
