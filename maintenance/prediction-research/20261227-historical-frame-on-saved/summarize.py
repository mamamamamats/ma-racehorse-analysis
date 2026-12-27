"""Report current-engine, venue and tie-margin strata without fitting any new weights."""
import json,pathlib,math,gzip
import numpy as np,pandas as pd
P=pathlib.Path(__file__).resolve().parent;load=lambda n:json.loads((P/n).read_text());d=pd.read_csv(P/'all-scored-trials.csv.gz',dtype={'race_id':str,'date':str});plan=load('plan.json');methods=['baseline']+[m['name'] for m in plan['methods']]
def pick(g,m):return g.sort_values(['race_id',m,'saved_rank','num'],ascending=[True,False,True,True]).groupby('race_id',sort=True).head(1).set_index('race_id')
def summary(g,m,label):
 a=pick(g,'baseline');b=pick(g,m);pair=b.top3-a.top3;ret={'period':label,'method':m,'races':len(a),'wins':int(b.win.sum()),'top3':int(b.top3.sum()),'top3Pct':float(b.top3.mean()*100),'winROI':float(b.win_payout.mean()),'placeROI':float(b.place_payout.mean()),'changedFavorites':int((a.num!=b.num).sum()),'gainedTop3':int((pair==1).sum()),'lostTop3':int((pair==-1).sum())}
 days=pd.DataFrame({'date':a.date,'delta':pair}).groupby('date').agg(n=('delta','size'),delta=('delta','sum'))
 if len(days)>=3:
  idx=np.random.default_rng(17).integers(0,len(days),(4000,len(days)));v=days.delta.to_numpy()[idx].sum(axis=1)/days.n.to_numpy()[idx].sum(axis=1)*100;ret['dateBootstrap95PP']=[float(x) for x in np.quantile(v,[.025,.975])]
 return ret
metrics=[]
for label,g in [('current_engine_v3',d[d.engine_version=='shared-six-race-level-v3']),('older_engine_v2',d[d.engine_version=='shared-six-v2'])]+[(v,g) for v,g in d.groupby('venue')]:
 for method in methods:metrics.append(summary(g,method,label))
changes=load('changed-favorites.json');group={rid:g.sort_values(['score','saved_rank','num'],ascending=[False,True,True]) for rid,g in d.groupby('race_id')};by_race=d.groupby('race_id').first();ties=[]
for x in changes:
 g=group[x['raceId']];x['currentEngine']=by_race.loc[x['raceId'],'engine_version'];x['originalScoreDifference']=x['before']['score']-x['after']['score'];x['exactScoreTie']=abs(x['originalScoreDifference'])<1e-12;x['top2OriginalScoreMargin']=float(g.score.iloc[0]-g.score.iloc[1]) if len(g)>1 else None;ties.append(x)
proven=pd.DataFrame(json.loads(gzip.decompress((P/'bonus-provenance.json.gz').read_bytes())));coverage=[]
for method,g in proven.groupby('method'):
 coverage.append({'method':method,'runners':len(g),'supported':int(g.level.notna().sum()),'zeroForInsufficientSupport':int(g.level.isna().sum()),'meanAbsBonus':float(g.bonus.abs().mean()),'maxAbsBonus':float(g.bonus.abs().max()),'levels':{str(int(k)):int(v) for k,v in g.level.dropna().value_counts().sort_index().items()}})
(P/'stratified-metrics.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2)+'\n');(P/'changed-favorites-with-margins.json').write_text(json.dumps(ties,ensure_ascii=False,indent=2)+'\n');(P/'weight-coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')
print(json.dumps([x for x in metrics if x['period']=='current_engine_v3'],ensure_ascii=False,indent=2));print('WEIGHT COVERAGE',json.dumps(coverage,ensure_ascii=False));print('CURRENT MARKET CHANGES',json.dumps([x for x in ties if x['method']=='10y_market_standard' and x['currentEngine']=='shared-six-race-level-v3'],ensure_ascii=False))
