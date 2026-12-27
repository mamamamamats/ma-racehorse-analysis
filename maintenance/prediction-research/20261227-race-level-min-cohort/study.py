"""Only cohort-size eligibility changes. No DB, production writes or frame correction."""
import pathlib,json,gzip,math,collections
import numpy as np,pandas as pd
P=pathlib.Path(__file__).resolve().parent;load=lambda n:json.loads((P/n).read_text());plan=load('plan.json');d=pd.DataFrame(load('rows.json'));targets=pd.DataFrame(load('targets.json'));d['field_bin']=pd.cut(d.groupby('race_id').num.transform('size'),[0,7,11,15,18],labels=['2-7','8-11','12-15','16-18'])
def clean(x):
 if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
 if isinstance(x,list):return [clean(v) for v in x]
 if isinstance(x,np.integer):return int(x)
 if isinstance(x,np.bool_):return bool(x)
 if isinstance(x,(float,np.floating)) and not math.isfinite(x):return None
 return x
def save(n,x):(P/n).write_text(json.dumps(clean(x),ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def pick(g,col):return g.sort_values(['race_id',col,'score_rank','num'],ascending=[True,False,True,True]).groupby('race_id').head(1).set_index('race_id')
def metrics(t):
 ret={'races':len(t),'wins':int(t.win.sum()),'top3':int(t.top3.sum()),'winPct':float(t.win.mean()*100),'top3Pct':float(t.top3.mean()*100)}
 for kind in ['win','place']:
  a=t[t[kind+'_payout'].notna()];ret[kind+'PayoutRaces']=len(a);ret[kind+'ROI']=float(a[kind+'_payout'].mean()) if len(a) else None
 return ret
periods={'strict_saved':d[d.strict_race_match],'strict_latest_weekend':d[d.strict_race_match&d.date.isin(['20261226','20261227'])],'strict_older_weekends':d[d.strict_race_match&~d.date.isin(['20261226','20261227'])],'all_level_replay':d,'latest_level_replay':d[d.date.isin(['20261226','20261227'])]};out=[];picks=[];changes=[]
for variant in plan['variants']:
 name=variant['name'];d[name]=d.score-d.saved_level_bonus+d[name+'_bonus']
# Periods must reference the complete dataframe after all score columns are added.
periods={'strict_saved':d[d.strict_race_match],'strict_latest_weekend':d[d.strict_race_match&d.date.isin(['20261226','20261227'])],'strict_older_weekends':d[d.strict_race_match&~d.date.isin(['20261226','20261227'])],'all_level_replay':d,'latest_level_replay':d[d.date.isin(['20261226','20261227'])]}
for period,g in periods.items():
 baseline=pick(g,'baseline')
 if period.startswith('strict'):assert baseline.original_top.all()
 for v in plan['variants']:
  name=v['name'];t=pick(g,name);pair=pd.DataFrame({'date':baseline.date,'base_num':baseline.num,'trial_num':t.num,'delta':t.top3-baseline.top3,'win_delta':t.win-baseline.win});changed=pair.base_num!=pair.trial_num
  r={'period':period,'method':name,**metrics(t),'changedFavorites':int(changed.sum()),'gainedTop3':int((pair.delta==1).sum()),'lostTop3':int((pair.delta==-1).sum()),'winDelta':int(pair.win_delta.sum()),'top3Delta':int(pair.delta.sum()),'targetDates':int(pair.date.nunique())}
  if pair.date.nunique()>=3:
   a=pair.groupby('date').agg(n=('delta','size'),delta=('delta','sum'));ix=np.random.default_rng(17).integers(0,len(a),(4000,len(a)));z=a.delta.to_numpy()[ix].sum(axis=1)/a.n.to_numpy()[ix].sum(axis=1)*100;r['dayBootstrap95PP']=[float(x) for x in np.quantile(z,[.025,.975])]
  out.append(r)
  for rid,h in t.iterrows():picks.append({'period':period,'method':name,'race_id':rid,**{k:h[k] for k in ['date','venue','race_name','race_number','num','name','score','saved_level_bonus','baseline_bonus','finish','win','top3','win_payout','place_payout']},'trial_bonus':h[name+'_bonus'],'trial_score':h[name]})
  for rid in pair.index[changed]:
   a=baseline.loc[rid];b=t.loc[rid];changes.append({'period':period,'method':name,'race_id':rid,'date':a.date,'venue':a.venue,'race_name':a.race_name,'race_number':a.race_number,'before':{k:a[k] for k in ['num','name','score','saved_level_bonus','baseline_bonus','finish','win','top3']},'after':{k:b[k] for k in ['num','name','score','saved_level_bonus','baseline_bonus','finish','win','top3']},'before_bonus':a[name+'_bonus'],'after_bonus':b[name+'_bonus'],'top3_delta':int(b.top3-a.top3)})
bonus=[]
for name,g in [('all_eligible',d),('strict_saved',d[d.strict_race_match]),('latest_weekend',d[d.date.isin(['20261226','20261227'])])]:
 for v in plan['variants']:
  x=v['name'];bonus.append({'period':name,'method':x,'horses':len(g),'positiveBonusHorses':int((g[x+'_bonus']>0).sum()),'zeroedFromPositive':int(((g.baseline_bonus>0)&(g[x+'_bonus']==0)).sum()),'bonusIncreasedHorses':int((g[x+'_bonus']>g.baseline_bonus+1e-9).sum()),'meanBonus':float(g[x+'_bonus'].mean()),'maxBonus':float(g[x+'_bonus'].max()),'meanScoredPastRuns':float(g[x+'_runs'].mean())})
ledger=json.loads(gzip.decompress((P/'run-evidence.json.gz').read_bytes()));f=pd.DataFrame(ledger);f['band']=pd.cut(f.referenceCount,[0,4,9,19,49,99,100000],labels=['under5','5-9','10-19','20-49','50-99','100+']);support=f.groupby('band',observed=True).agg(runs=('referenceCount','size'),positiveRuns=('points',lambda s:int((s>0).sum())),meanPoints=('points','mean'),meanConditionN=('referenceCount','mean')).reset_index();support.to_csv(P/'reference-count-bands.csv',index=False)
# Illustrative small-cohort S grades: retained evidence only, no new grade proposal.
small=f[(f.referenceCount<50)&(f.sourceGrade=='S')].drop_duplicates(['sourceRaceIdentity','referenceCount']).sort_values(['referenceCount','sourceRaceIdentity']);save('small-cohort-S-examples.json',small.head(50).to_dict('records'))
retrospectiveDrift=pick(d,'baseline').num.ne(pick(d,'score').num);save('cohort-summary.json',{'eligibleSavedRaces':int(d.race_id.nunique()),'strictReproducedRaces':int(d[d.strict_race_match].race_id.nunique()),'strictLatestRaces':int(d[d.strict_race_match&d.date.isin(['20261226','20261227'])].race_id.nunique()),'heldFromStrict':int(d[~d.strict_race_match].race_id.nunique()),'savedVsLevelReplayFavoriteChanges':int(retrospectiveDrift.sum()),'scoredHorseRuns':len(f),'sourceRankingMaximumLatestDate':'strictly before target date','dbReads':0,'dbWrites':0,'productionChanges':0})
save('metrics.json',out);save('pick-ledger.json',picks);save('changed-favorites.json',changes);save('bonus-coverage.json',bonus);d.to_csv(P/'horse-trials.csv.gz',index=False,compression={'method':'gzip','mtime':0});print(json.dumps(clean([x for x in out if x['period'] in ['strict_saved','strict_latest_weekend']]),ensure_ascii=False,indent=2))
