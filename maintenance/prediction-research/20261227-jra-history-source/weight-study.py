"""Exploratory market-adjusted frame multipliers; never changes application scores."""
import pathlib,json
import numpy as np,pandas as pd
P=pathlib.Path(__file__).resolve().parent
d=pd.read_csv(P/'normalized-runners.csv.gz',dtype={'race_id':str});d=d[d.starter].copy()
# Only complete market observations within each race. Final odds are diagnostic, not pre-off forecasts.
bad=d.groupby('race_id').odds.transform(lambda x:x.isna().any() or (x<=1).any())
d=d[~bad].copy();d['p0']=1/d.odds;d['p0']/=d.groupby('race_id').p0.transform('sum')
K=['venue','surface','distance','course_era']
def fit(t):
 g=t.groupby(K+['bracket'],observed=True).agg(starts=('win','size'),races=('race_id','nunique'),wins=('win','sum'),expected_wins=('p0','sum')).reset_index()
 # 60 runner-equivalents of shrinkage; cap at ±10% log-probability, not score points.
 base=t.groupby(K,observed=True).agg(n=('win','size'),w=('win','sum'),e=('p0','sum')).reset_index();base['center']=(base.w-base.e)/(base.n+60)
 g=g.merge(base[K+['center']],on=K);g['delta']=(g.wins-g.expected_wins)/(g.starts+60)-g.center
 g['log_multiplier']=np.clip(g.delta,-.10,.10);g.loc[(g.starts<200)|(g.races<20),'log_multiplier']=0
 g['multiplier']=np.exp(g.log_multiplier);return g
out=[]
for label,trainmax,testmin in [('2016-2020_to_2021-2025',2020,2021),('2021-2023_to_2024-2025',2023,2024)]:
 train=d[(d.year<=trainmax)&(d.year>= (2016 if trainmax==2020 else 2021))];test=d[d.year>=testmin].copy();g=fit(train);g.to_csv(P/(label+'-frozen-weights.csv'),index=False)
 t=test.merge(g[K+['bracket','multiplier']],how='left',on=K+['bracket']);t['multiplier']=t.multiplier.fillna(1);t['p1']=t.p0*t.multiplier;t.p1/=t.groupby('race_id').p1.transform('sum')
 wins=t[t.win];races=[]
 for rid,r in t.groupby('race_id',sort=False):
  a=r.sort_values(['p0','horse_number'],ascending=[False,True]).iloc[0];b=r.sort_values(['p1','horse_number'],ascending=[False,True]).iloc[0]
  races.append({'race_id':rid,'baseline_win':int(a.win),'adjusted_win':int(b.win),'baseline_top3':int(a.top3),'adjusted_top3':int(b.top3),'changed':int(a.horse_number!=b.horse_number)})
 r=pd.DataFrame(races);r.to_csv(P/(label+'-race-comparison.csv'),index=False)
 # Equal-weight race average; dead-heated winners share the race outcome mass.
 loss=wins.assign(loss0=-np.log(wins.p0),loss1=-np.log(wins.p1)).groupby('race_id')[['loss0','loss1']].mean()
 out.append({'split':label,'trainRaces':int(train.race_id.nunique()),'testRaces':len(r),'marketCompleteOnly':True,'baselineWinnerLogLoss':float(loss.loss0.mean()),'adjustedWinnerLogLoss':float(loss.loss1.mean()),'baselineWins':int(r.baseline_win.sum()),'adjustedWins':int(r.adjusted_win.sum()),'baselineTop3':int(r.baseline_top3.sum()),'adjustedTop3':int(r.adjusted_top3.sum()),'changedPicks':int(r.changed.sum()),'interpretation':'exploratory final-market diagnostic; not application score validation'})
fit(d).to_csv(P/'exploratory-full-period-weights.csv',index=False)
(P/'weight-test-summary.json').write_text(json.dumps({'tests':out,'adopted':False,'dbReads':0,'dbWrites':0,'scope':'final-odds diagnostic, no prediction logic changes'},ensure_ascii=False,indent=2)+'\n');print(json.dumps(out,indent=2))
