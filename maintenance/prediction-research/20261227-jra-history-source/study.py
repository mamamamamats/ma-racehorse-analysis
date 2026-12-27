"""Offline descriptive frame study. Public SQLite/ZIP inputs only; no DB service."""
import argparse, csv, gzip, hashlib, io, json, pathlib, sqlite3, zipfile
import numpy as np
import pandas as pd
P=pathlib.Path(__file__).resolve().parent
VENUES=['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉']
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def dump(name,d): (P/name).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
def bracket(n,h):
 if n<=8:return h
 if n<=16:
  singles=16-n
  return h if h<=singles else singles+(h-singles+1)//2
 doubles=24-n
 return (h+1)//2 if h<=doubles*2 else doubles+(h-doubles*2+2)//3

def valid(df):
 reasons={}; ok=[]
 for rid,g in df.groupby('race_id',sort=False):
  n=len(g); reasons0=[]
  if n<2 or n>18 or sorted(g.horse_number)!=list(range(1,n+1)):reasons0.append('incomplete_horse_numbers')
  elif any(bracket(n,int(h))!=int(b) for h,b in zip(g.horse_number,g.bracket)):reasons0.append('frame_layout_mismatch')
  if g.venue.nunique()!=1 or g.surface.nunique()!=1 or g.distance.nunique()!=1:reasons0.append('inconsistent_race_condition')
  if not (g.finish_pos==1).any():reasons0.append('no_winner')
  if g.duplicated(['horse_number']).any():reasons0.append('duplicate_runner')
  if g['date'].nunique()!=1 or not g.venue.isin(VENUES).all():reasons0.append('invalid_date_or_venue')
  if reasons0:reasons[str(rid)]=reasons0
  else:ok.append(rid)
 return df[df.race_id.isin(ok)].copy(),reasons

a=argparse.ArgumentParser();a.add_argument('--sqlite',required=True);a.add_argument('--old-zip',required=True);args=a.parse_args()
assert sha(args.sqlite)=='2c388401d2be9af182f98d393fb1040b5d875e3fcff7fcc33a2dee2a0d303752'
c=sqlite3.connect('file:'+str(pathlib.Path(args.sqlite).resolve())+'?mode=ro',uri=True)
d=pd.read_sql_query("select r.race_id,r.race_date as date,r.venue,r.surface,r.distance,r.going,r.race_class,r.field_size_declared,u.horse_number,u.bracket,u.finish_pos,u.result_status,u.odds,u.popularity from races_r r join runners_r u using(race_id) where r.race_type='flat' and r.race_date between '20160101' and '20251231'",c)
d['source']='charischerw_v1'; d['date']=pd.to_datetime(d.date,format='%Y%m%d').dt.strftime('%Y-%m-%d');d['surface']=d.surface.map({'Turf':'芝','Dirt':'ダート'});d['status']=d.result_status.map({'finished':'finished','中止':'dnf','失格':'dq','取消':'scratch','除外':'excluded'})
assert d.status.notna().all();assert (d.groupby('race_id').size()==d.groupby('race_id').field_size_declared.first()).all()
d=d.drop(columns=['result_status','field_size_declared'])
print('recent',len(d),flush=True)
cols={'レースID':'race_id','レース日付':'date','競馬場名':'venue','芝・ダート区分':'surface','距離(m)':'distance','馬場状態1':'going','競争条件':'race_class','馬番':'horse_number','枠番':'bracket','着順':'finish_pos','着順注記':'note','単勝':'odds','人気':'popularity','障害区分':'jump'}
chunks=[]
with zipfile.ZipFile(args.old_zip) as z:
 with z.open('19860105-20210731_race_result.csv') as f:
  for g in pd.read_csv(f,usecols=list(cols),dtype=str,chunksize=100000):
   g=g.rename(columns=cols);g=g[(g.date>='2016-01-01')&(g.date<='2021-07-31')&g.jump.isna()&g.surface.isin(['芝','ダート'])].copy();chunks.append(g)
o=pd.concat(chunks,ignore_index=True);o['source']='takamotoki_v1'
for k in ['distance','horse_number','bracket','finish_pos','odds','popularity']:o[k]=pd.to_numeric(o[k],errors='coerce')
o['status']=np.where(o.finish_pos.notna(),'finished',o.note.map({'中':'dnf','失':'dq','取':'scratch','除':'excluded'}))
unknown=o[o.status.isna()];dump('old-unknown-status.json',unknown.fillna('').to_dict('records'));o=o[o.status.notna()].drop(columns=['note','jump']);print('old',len(o),flush=True)
# Canonical Japanese going labels; raw records retained in the downloaded inputs.
for frame in [d,o]:
 frame['going']=frame.going.replace({'稍':'稍重','不':'不良'})
 frame['race_class']=frame.race_class.fillna('不明').map(lambda x: next((label for terms,label in [(['未勝利'],'未勝利'),(['新馬'],'新馬'),(['1勝','500万'],'1勝クラス'),(['2勝','1000万'],'2勝クラス'),(['3勝','1600万'],'3勝クラス'),(['G1','GⅠ'],'G1'),(['G2','GⅡ'],'G2'),(['G3','GⅢ'],'G3'),(['オープン','OP','オープン特別'],'オープン')] if any(term in str(x) for term in terms)),str(x)))
recent_valid,recent_holds=valid(d);old_valid,old_holds=valid(o)
# Compare actual supplied frame/position/conditions on shared runner keys; never average conflicting outcomes.
shared=recent_valid.merge(old_valid,on=['race_id','horse_number'],suffixes=('_recent','_old'))
conflict=pd.Series(False,index=shared.index);counts={}
for k in ['date','venue','surface','distance','going','bracket','finish_pos','status']:
 eq=shared[k+'_recent'].fillna('').astype(str)==shared[k+'_old'].fillna('').astype(str)
 # finish numbers may have int/float representations
 if k in ['distance','bracket','finish_pos']:eq=shared[k+'_recent'].eq(shared[k+'_old'])|(shared[k+'_recent'].isna()&shared[k+'_old'].isna())
 counts[k]=int((~eq).sum());conflict|=~eq
conflict_ids=set(shared.loc[conflict,'race_id']);dump('source-conflicts.json',shared.loc[conflict].fillna('').to_dict('records'))
# Entire conflicting races are held, even when only one runner differs.
recent_valid=recent_valid[~recent_valid.race_id.isin(conflict_ids)]
add=old_valid[~old_valid.race_id.isin(set(d.race_id)|conflict_ids)]
merged=pd.concat([recent_valid,add],ignore_index=True).sort_values(['date','race_id','horse_number'])
merged['year']=merged.date.str[:4].astype(int)
merged['starter']=~merged.status.isin(['scratch','excluded']);merged['win']=merged.finish_pos.eq(1);merged['top2']=merged.finish_pos.le(2);merged['top3']=merged.finish_pos.le(3)
merged['field_size']=merged.groupby('race_id').starter.transform('sum')
merged['field_bin']=pd.cut(merged.field_size,[0,7,11,15,18],labels=['2-7','8-11','12-15','16-18']).astype(str)
# Inner/outer course not present reliably; don't fabricate that field. Course eras kept separate.
merged['course_era']=np.select([(merged.venue=='京都')&(merged.date<'2023-04-22'),(merged.venue=='京都')&(merged.date>='2023-04-22')],['京都改修前','京都改修後'],default='対象期間内')
merged.to_csv(P/'normalized-runners.csv.gz',index=False,compression={'method':'gzip','mtime':0})
coverage=merged.groupby(['year','venue'],observed=True).agg(races=('race_id','nunique'),rows=('race_id','size'),starts=('starter','sum')).reset_index();coverage.to_csv(P/'year-venue-coverage.csv',index=False)
records=[]
for label,start in [('10y',2016),('5y',2021)]:
 t=merged[(merged.year>=start)&merged.starter].copy()
 for level,keys in [('course_distance',['venue','surface','distance','course_era']),('going_field',['venue','surface','distance','going','field_bin','course_era']),('class',['venue','surface','distance','race_class','course_era'])]:
  g=t.groupby(keys+['bracket'],dropna=False,observed=True).agg(starts=('win','size'),wins=('win','sum'),top2=('top2','sum'),top3=('top3','sum'),races=('race_id','nunique')).reset_index()
  for k in ['wins','top2','top3']:g[k+'_pct']=g[k]/g.starts*100
  # Wilson interval, descriptive runner-level only; race-cluster bootstrap needed before adoption.
  n=g.starts;p=g.top3/n;z=1.96;mid=(p+z*z/(2*n))/(1+z*z/n);err=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
  g['top3_low_pct']=(mid-err)*100;g['top3_high_pct']=(mid+err)*100;g['period']=label;g['level']=level;records.append(g)
 pd.concat(records[-3:],ignore_index=True).to_csv(P/(label+'-frame-stats.csv'),index=False)
# Coverage is observed, not independently certified census. No production weights derived from raw rates.
summary={'targetPeriods':{'10y':['2016-01-01','2025-12-31'],'5y':['2021-01-01','2025-12-31']},'coverageClaim':'observed collection; not a verified JRA census','recentInputRaces':int(d.race_id.nunique()),'recentInputRows':len(d),'oldInputRaces':int(o.race_id.nunique()),'oldInputRows':len(o),'recentHeldRaces':len(recent_holds),'oldHeldRaces':len(old_holds),'sharedRunnerComparisons':len(shared),'conflictingRows':int(conflict.sum()),'conflictingRaces':len(conflict_ids),'conflictingFields':counts,'oldOnlyAddedRaces':int(add.race_id.nunique()),'oldOnlyAddedRows':len(add),'finalRaces':int(merged.race_id.nunique()),'finalRows':len(merged),'starts':int(merged.starter.sum()),'nonstarters':int((~merged.starter).sum()),'statuses':merged.status.value_counts().to_dict(),'fiveYearRaces':int(merged[merged.year>=2021].race_id.nunique()),'fiveYearStarts':int(merged[(merged.year>=2021)&merged.starter].shape[0]),'venues':coverage.groupby('venue').agg(races=('races','sum'),starts=('starts','sum')).reset_index().to_dict('records'),'inputHashes':{'recentSqlite':sha(args.sqlite),'oldZip':sha(args.old_zip)},'normalizedSha256':sha(P/'normalized-runners.csv.gz'),'dbReads':0,'dbWrites':0,'productionChanges':0,'weightsApplied':False}
dump('summary.json',summary);dump('quality-holds.json',{'recent':recent_holds,'old':old_holds});print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
