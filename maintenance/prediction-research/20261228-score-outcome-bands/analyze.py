"""Offline descriptive calibration of immutable saved scores; no score recalculation or DB."""
from pathlib import Path
import json,hashlib,math,subprocess
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent;R=P.parents[2];src=R/'maintenance/prediction-research/20261227-combined-all-results/all-horse-trials.csv.gz'
d=pd.read_csv(src,dtype={'date':str});assert not d.duplicated(['race_id','num']).any()
assert d.score.notna().all() and len(d)==3637 and d.race_id.nunique()==298
assert (d.win==(d.finish==1)).all() and (d.top3==d.finish.between(1,3)).all()
# Verify archived input prediction/result bytes against the still-current public manifest.
prov=json.loads((src.parent/'provenance.json').read_text());checked=[]
for x in prov['inputs']:
 if x['path'].startswith(('prediction-data/predictions/','prediction-data/raceResults/')):
  assert hashlib.sha256((R/x['path']).read_bytes()).hexdigest()==x['sha256'];checked.append(x)
# Recompute ranks from the saved scores, preserving ties; no marks select the sample.
d['rank']=d.groupby('race_id').score.rank(method='min',ascending=False).astype(int)
d['gap_from_leader']=d.groupby('race_id').score.transform('max')-d.score
d['gap_to_next']=np.nan;d['leader_gap']=np.nan
for _,g in d.groupby('race_id'):
 s=g.sort_values(['score','num'],ascending=[False,True]);values=s.score.to_numpy()
 if len(values)>1:
  d.loc[g.index,'leader_gap']=values[0]-values[1]
  # Leave tied horses' gap to next at zero, and omit the bottom singleton.
  for idx,row in g.iterrows():
   other=g[g.num!=row.num];below=other[other.score<=row.score]
   if len(below):d.loc[idx,'gap_to_next']=row.score-below.score.max()
d['zero_score_flag']=np.where(d.score==0,'0点','0点以外')
d['leader_gap_coarse']=pd.cut(d.leader_gap,[-1e-9,.5,1,2,np.inf],right=False,labels=['0–<0.5','0.5–<1','1–<2','2+']).astype(str)
d['score_band']=pd.cut(d.score,[-np.inf,2,3,4,5,6,7,8,9,np.inf],right=False,labels=['<2','2–<3','3–<4','4–<5','5–<6','6–<7','7–<8','8–<9','9+']).astype(str)
d['score_half_band']=pd.cut(d.score,[-np.inf,*np.arange(0,12.5,.5),np.inf],right=False).astype(str)
gap_edges=[-np.inf,1e-9,.25,.5,1,1.5,2,3,np.inf];gap_labels=['同点首位','0–<0.25','0.25–<0.5','0.5–<1','1–<1.5','1.5–<2','2–<3','3+']
d['behind_band']=pd.cut(d.gap_from_leader,gap_edges,right=False,labels=gap_labels).astype(str)
d['leader_gap_band']=pd.cut(d.leader_gap,[-1e-9,.25,.5,1,1.5,2,3,np.inf],right=False,labels=['0–<0.25','0.25–<0.5','0.5–<1','1–<1.5','1.5–<2','2–<3','3+']).astype(str)
d['rank_band']=pd.cut(d['rank'],[0,1,2,3,5,99],labels=['1','2','3','4–5','6+']).astype(str)
def wilson(k,n):
 if not n:return [None,None]
 z=1.959963984540054;p=k/n;a=1+z*z/n;c=(p+z*z/(2*n))/a;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/a;return [max(0,c-h),min(1,c+h)]
def stats(g):
 n=len(g);w=int(g.win.sum());p=int(g.top3.sum());wr=w/n;pr=p/n
 o={'horses':n,'races':int(g.race_id.nunique()),'wins':w,'top3':p,'win_pct':100*wr,'top3_pct':100*pr,'win_wilson95':wilson(w,n),'top3_wilson95':wilson(p,n),'win_break_even_odds':1/wr if wr else None,'top3_reference_inverse':1/pr if pr else None,'sample_status':'少数・採用保留' if n<50 or g.race_id.nunique()<30 else '参考集計'}
 for col,key in [('win_payout','win'),('place_payout','place')]:
  paid=g[g[col].notna()];o[key+'_settled_horses']=len(paid);o[key+'_roi_pct']=float(paid[col].sum()/len(paid)) if len(paid) else None
 # A race is one sampling unit; keep all horses within the race together.
 cg=g.groupby('race_id').agg(n=('num','size'),w=('win','sum'),p=('top3','sum')).to_numpy()
 if len(cg)>1:
  rng=np.random.default_rng(20261228);counts=rng.multinomial(len(cg),np.full(len(cg),1/len(cg)),size=500);tot=counts@cg
  o['win_race_bootstrap95']=np.quantile(tot[:,1]/tot[:,0],[.025,.975]).tolist();o['top3_race_bootstrap95']=np.quantile(tot[:,2]/tot[:,0],[.025,.975]).tolist()
 else:o['win_race_bootstrap95']=None;o['top3_race_bootstrap95']=None
 return o
out=[]
scopes={'current_v3':d[d.engine_version=='shared-six-race-level-v3'],'old_v2':d[d.engine_version=='shared-six-v2'],'old_v1':d[d.engine_version=='custom-ai-v1'],'all_mixed_reference':d}
for scope,s in scopes.items():
 views=[('zero_score',['zero_score_flag'],s),('leader_gap_coarse',['leader_gap_coarse'],s[s['rank']==1]),('score_all',['score_band'],s),('score_half_all',['score_half_band'],s),('behind_all',['behind_band'],s),('rank_all',['rank_band'],s),('leader_gap',['leader_gap_band'],s[s['rank']==1]),('leader_score',['score_band'],s[s['rank']==1]),('score_x_behind',['score_band','behind_band'],s),('score_x_rank',['score_band','rank_band'],s),('leader_score_x_gap',['score_band','leader_gap_band'],s[s['rank']==1]),('second_behind',['behind_band'],s[s['rank']==2])]
 for view,cols,sub in views:
  for keys,g in sub.groupby(cols,observed=True,sort=True):
   if not isinstance(keys,tuple):keys=(keys,)
   out.append({'scope':scope,'view':view,**dict(zip(cols,keys)),**stats(g)})
(P/'bands.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n');pd.DataFrame(out).to_csv(P/'bands.csv',index=False)
# Keep a compact immutable ledger so every count can be reproduced.
cols=['race_id','prediction_id','date','venue','race_name','race_number','num','name','engine_version','created_at','score','rank','gap_from_leader','gap_to_next','leader_gap','finish','status','win','top3','win_payout','place_payout','zero_score_flag','leader_gap_coarse','field_size','score_coverage','score_band','behind_band','leader_gap_band']
d[cols].to_csv(P/'horse-ledger.csv.gz',index=False,compression={'method':'gzip','mtime':0})
summary={'source':str(src.relative_to(R)),'sourceSha256':hashlib.sha256(src.read_bytes()).hexdigest(),'sourceInputsVerified':checked,'gitCommit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip(),'dateRange':[d.date.min(),d.date.max()],'races':int(d.race_id.nunique()),'horses':len(d),'scopes':{k:stats(s) for k,s in scopes.items()},'dnfRetainedAsLosses':int(d.finish.isna().sum()),'leadersTiedRaces':int(d[d['rank']==1].groupby('race_id').size().gt(1).sum()),'notPreOffVerified':True,'trainTestSplit':False,'dbReads':0,'dbWrites':0,'productionChanges':0}
(P/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
# Reasonable audit rather than tests that mirror every aggregation.
for scope,s in scopes.items():
 a=[x for x in out if x['scope']==scope and x['view']=='score_all'];assert sum(x['horses'] for x in a)==len(s);assert sum(x['wins'] for x in a)==int(s.win.sum());assert sum(x['top3'] for x in a)==int(s.top3.sum())
print(json.dumps(summary['scopes'],ensure_ascii=False,indent=2))
