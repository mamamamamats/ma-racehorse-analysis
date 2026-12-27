"""Condition-specific frame rates and capped, training-only frame bonuses. No DB."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='2'
import json,gzip,pathlib,hashlib,collections,zipfile,urllib.parse,math
import numpy as np,pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler,OneHotEncoder
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits
P=pathlib.Path;O=P(__file__).parent;ROOT=O.resolve().parents[2];load=lambda p:json.loads(P(p).read_text());save=lambda n,x:(O/n).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n');plan=load(O/'plan.json');source=ROOT/plan['input'];assert hashlib.sha256(source.read_bytes()).hexdigest()==plan['inputSha256'];df=pd.DataFrame(json.loads(gzip.decompress(source.read_bytes()))['rows']);df.date=df.date.astype(str)
z=zipfile.ZipFile(ROOT/'keiba-data.json.zip');m=json.loads(z.read(z.namelist()[0]));cards={r.get('raceId') or f"race_{d['id']}_{urllib.parse.quote(v['name'],safe='')}_{r['r']}":r for d in m['raceDays'] for v in d['venues'] for r in v['races']}
def layout(n):
 assert 1<=n<=18
 if n<=8:return list(range(1,n+1))
 sizes=([1]*(16-n)+[2]*(n-8)) if n<=16 else ([2]*(24-n)+[3]*(n-16));return [f for f,s in enumerate(sizes,1) for _ in range(s)]
fieldmap={}
for rid in df.race_id.unique():
 nums=[int(x['num']) for x in cards[rid]['horses']];assert len(nums)==len(set(nums)) and set(nums)==set(range(1,max(nums)+1));fieldmap[rid]=max(nums)
df['declared_field']=df.race_id.map(fieldmap);df['derived_frame']=[layout(int(n))[int(num)-1] for n,num in zip(df.declared_field,df.num)];assert (df.frame==df.derived_frame).all();df.frame=df.derived_frame.astype(int);df['band']=np.where(df.distance<=1400,'<=1400',np.where(df.distance>=2000,'>=2000','1500-1900'))
tiers={'venue_surface_exact_distance':['venue','surface','distance'],'venue_surface_distance_band':['venue','surface','band'],'surface_distance_band':['surface','band'],'surface':['surface']}
factors=['overall','venue_factor','distance_factor','going_factor','form','lap'];df['missing_penalty']=.05*df[factors].isna().sum(axis=1);df['score_missing']=df.score-df.missing_penalty
for c in ['venue','surface','going','grade']:df[c]=df[c].fillna('unknown').astype(str)
calibration_source=O/plan['calibrationExpansion']['pool'];assert hashlib.sha256(calibration_source.read_bytes()).hexdigest()==plan['calibrationExpansion']['poolSha256'];calibration=pd.DataFrame(json.loads(gzip.decompress(calibration_source.read_bytes()))['rows']);calibration.date=calibration.date.astype(str);calibration['band']=np.where(calibration.distance<=1400,'<=1400',np.where(calibration.distance>=2000,'>=2000','1500-1900'));
for c in ['venue','surface','going','grade']:calibration[c]=calibration[c].fillna('unknown').astype(str)
numcols=plan['expectedPlaceModel']['numeric'];cats=plan['expectedPlaceModel']['categorical']
def expected_model():return Pipeline([('pre',ColumnTransformer([('numeric',Pipeline([('impute',SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)),('scale',StandardScaler())]),numcols),('categorical',OneHotEncoder(handle_unknown='ignore',sparse_output=False),cats)])),('model',LogisticRegression(C=.1,max_iter=3000,random_state=17))])
def ckey(row,cols):return tuple(int(row[k]) if k=='distance' else str(row[k]) for k in cols)
def build_tables(train):
 model=expected_model();model.fit(train,train.y);train=train.copy();train['expected']=model.predict_proba(train)[:,1];tables={};records=[]
 for tier,cols in tiers.items():
  for key,group in train.groupby(cols,sort=True):
   key=key if isinstance(key,tuple) else (key,);key=tuple(int(v) if col=='distance' else str(v) for col,v in zip(cols,key));condition=dict(zip(cols,key));n=len(group);nr=int(group.race_id.nunique());actual=int(group.y.sum());expected=float(group.expected.sum());condition_residual=(actual-expected)/(n+plan['residualPriorHorses'])
   for frame in range(1,9):
    sub=group[group.frame==frame];nn=len(sub);p=int(sub.y.sum());exp=float(sub.expected.sum());supported=nr>=plan['minimumConditionRaces'] and nn>=plan['minimumHorsesPerFrame'];delta=(p-exp)/(nn+plan['residualPriorHorses'])-condition_residual;bonus=float(np.clip(plan['pointScale']*delta,-plan['maxAbsoluteBonus'],plan['maxAbsoluteBonus'])) if supported else 0
    x={'tier':tier,'condition':condition,'conditionRaces':nr,'conditionHorses':n,'frame':frame,'horses':nn,'wins':int(sub.win.sum()),'places':p,'placeRate':p/nn if nn else None,'expectedPlaces':exp,'expectedPlaceRate':exp/nn if nn else None,'smoothedResidual':delta,'supported':supported,'bonusPoints':bonus,'winPayoutHorses':int(sub.win_payout.notna().sum()),'winROI':float(sub.win_payout.sum()/sub.win_payout.notna().sum()) if sub.win_payout.notna().sum() else None,'placePayoutHorses':int(sub.place_payout.notna().sum()),'placeROI':float(sub.place_payout.sum()/sub.place_payout.notna().sum()) if sub.place_payout.notna().sum() else None};tables[(tier,key,frame)]=x;records.append(x)
 return tables,records

def apply_table(frame,tables):
 bonuses=[];basis=[]
 for _,row in frame.iterrows():
  chosen=None
  for tier,cols in tiers.items():
   cell=tables.get((tier,ckey(row,cols),int(row.frame)))
   if cell and cell['supported']:chosen=cell;break
  bonuses.append(chosen['bonusPoints'] if chosen else 0);basis.append(chosen)
 frame=frame.copy();frame['frame_bonus']=bonuses;frame['bonus_basis']=basis;frame['score_frame']=frame.score+frame.frame_bonus;frame['score_frame_missing']=frame.score-frame.missing_penalty+frame.frame_bonus;return frame

def picks(frame,key):return frame.sort_values(['race_id',key,'num'],ascending=[True,False,True]).groupby('race_id').head(1)
def metrics(t):
 n=len(t);return {'races':int(t.race_id.nunique()),'observations':n,'wins':int(t.win.sum()),'places':int(t.y.sum()),'placePct':100*float(t.y.mean()) if n else None,'winROI':float(t.win_payout.sum()/t.win_payout.notna().sum()) if t.win_payout.notna().sum() else None,'placeROI':float(t.place_payout.sum()/t.place_payout.notna().sum()) if t.place_payout.notna().sum() else None,'winPayoutCoverage':int(t.win_payout.notna().sum()),'placePayoutCoverage':int(t.place_payout.notna().sum())}
folds=[];parts=[];trace=[]
with threadpool_limits(limits=2):
 for day in sorted(df.date.unique()):
  train=df[df.date<day];test=df[df.date==day]
  if train.race_id.nunique()<36 or train.date.nunique()<3:continue
  calib_train=calibration[calibration.date<day];tables,_=build_tables(calib_train);pred=apply_table(test,tables);parts.append(pred);folds.append({'testDate':day,'trainThrough':max(calib_train.date),'trainScoredThrough':max(train.date),'trainRaces':int(train.race_id.nunique()),'calibrationTrainRaces':int(calib_train.race_id.nunique()),'trainDates':sorted(train.date.unique()),'testRaces':int(test.race_id.nunique()),'nonzeroBonusHorses':int((pred.frame_bonus!=0).sum()),'supportedCells':sum(v['supported'] for v in tables.values())})
  for _,row in pred.iterrows():
   trace.append({'testDate':day,'trainThrough':max(calib_train.date),'trainScoredThrough':max(train.date),'raceId':row.race_id,'num':int(row.num),'name':row['name'],'frame':int(row.frame),'bonusPoints':float(row.frame_bonus),'basis':row.bonus_basis})
 tables,records=build_tables(calibration);save('final-frame-weights.json',{'trainedThrough':max(calibration.date),'calibrationRaces':int(calibration.race_id.nunique()),'calibrationRows':len(calibration),'inputSha256':plan['inputSha256'],'productionAdopted':False,'priorHorses':60,'maximumAbsoluteBonus':.3,'cells':records});pd.json_normalize(records).to_csv(O/'conditional-frame-stats.csv',index=False)
 frozen_train=calibration[calibration.date<'20261219'];frozen_tables,_=build_tables(frozen_train);week=apply_table(df[df.date.isin(['20261219','20261220'])],frozen_tables);save('frozen-weekend-training.json',{'trainThrough':max(frozen_train.date),'trainRaceIds':sorted(frozen_train.race_id.unique()),'testRaceIds':sorted(week.race_id.unique())})
held=pd.concat(parts,ignore_index=True);methods=['score','score_missing','score_frame','score_frame_missing'];periods={'cumulative_oot':held,'before_latest_weekend':held[held.date<'20261219'],'latest_weekend_rolling':held[held.date>='20261219'],'latest_weekend_frozen':week};result={};ledger=[]
for period,frame in periods.items():
 result[period]={}
 for method in methods:
  t=picks(frame,method);result[period][method]=metrics(t)
  for _,x in t.iterrows():ledger.append({'period':period,'method':method,'raceId':x.race_id,'date':x.date,'num':int(x.num),'name':x['name'],'finish':None if pd.isna(x.finish) else int(x.finish),'win':int(x.win),'place':int(x.y),'frame':int(x.frame),'baseScore':float(x.score),'score':float(x[method]),'frameBonus':float(x.frame_bonus),'basis':x.bonus_basis})
 base=picks(frame,'score').set_index('race_id');paired={}
 for method in methods[1:]:
  other=picks(frame,method).set_index('race_id');assert set(other.index)==set(base.index);diff=other.y-base.y;groups=pd.DataFrame({'date':base.date,'delta':diff}).groupby('date').agg(n=('delta','size'),delta=('delta','sum'));ci=None
  if len(groups)>=3:
   idx=np.random.default_rng(17).integers(0,len(groups),(2000,len(groups)));p=groups.delta.to_numpy()[idx].sum(axis=1)/groups.n.to_numpy()[idx].sum(axis=1)*100;ci=[float(x) for x in np.quantile(p,[.025,.975])]
  paired[method]={'changedPicks':int((other.num!=base.num).sum()),'gainedPlace':int((diff==1).sum()),'lostPlace':int((diff==-1).sum()),'placeDifferencePP':float(diff.mean()*100),'dayBootstrap95PP':ci}
 result[period]['paired']=paired
# User-facing rates at inner/middle/outer frame groups, without replacing per-frame cells.
condition_summary=[]
for tier,cols in tiers.items():
 for key,g in calibration.groupby(cols,sort=True):
  key=key if isinstance(key,tuple) else (key,);cond={c:int(v) if c=='distance' else str(v) for c,v in zip(cols,key)};groups={}
  for name,mask in [('inner_1_2',g.frame<=2),('middle_3_6',g.frame.between(3,6)),('outer_7_8',g.frame>=7)]:
   x=g[mask];groups[name]={'horses':len(x),'wins':int(x.win.sum()),'places':int(x.y.sum()),'placeRate':float(x.y.mean()) if len(x) else None}
  cells=[x for x in records if x['tier']==tier and x['condition']==cond];condition_summary.append({'tier':tier,'condition':cond,'races':int(g.race_id.nunique()),'groups':groups,'bonusesByFrame':[x['bonusPoints'] for x in sorted(cells,key=lambda x:x['frame'])],'supportedFrames':[x['frame'] for x in cells if x['supported']]})
save('condition-summary.json',condition_summary);save('results.json',result);save('folds.json',folds);save('bonus-provenance.json',trace);save('pick-ledger.json',ledger);save('frame-field-map.json',[{'raceId':k,'declaredField':v,'frames':layout(v)} for k,v in fieldmap.items()]);print(json.dumps({'cells':len(records),'supportedCells':sum(x['supported'] for x in records),'cumulative':result['cumulative_oot'],'latestFrozen':result['latest_weekend_frozen']},ensure_ascii=False,indent=2))
