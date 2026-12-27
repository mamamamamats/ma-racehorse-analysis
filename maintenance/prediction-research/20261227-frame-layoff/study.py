"""Offline exploratory comparison: modest penalties, gate position and true layoffs."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='2'
import json,gzip,pathlib,hashlib,datetime,calendar,collections,runpy,subprocess,math
import numpy as np,pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler,OneHotEncoder
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss,brier_score_loss
from threadpoolctl import threadpool_limits
P=pathlib.Path;O=P(__file__).parent;ROOT=O.resolve().parents[2];load=lambda p:json.loads(P(p).read_text());save=lambda n,x:(O/n).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n');plan=load(O/'plan.json');source=ROOT/plan['input'];assert hashlib.sha256(source.read_bytes()).hexdigest()==plan['sha256'];dataset=json.loads(gzip.decompress(source.read_bytes()));df=pd.DataFrame(dataset['rows']);df['date']=df.date.astype(str)
# Derive declared field size from public cards, retaining cancelled gate numbers.
z=__import__('zipfile').ZipFile(ROOT/'keiba-data.json.zip');master=json.loads(z.read(z.namelist()[0]));declared={}
for day in master['raceDays']:
 for venue in day.get('venues',[]):
  for race in venue.get('races',[]):
   rid=race.get('raceId') or f"race_{day['id']}_{__import__('urllib.parse',fromlist=['quote']).quote(venue['name'],safe='')}_{race['r']}";nums=[int(h['num']) for h in race.get('horses',[])];
   if nums:declared[rid]=max(nums)
assert all(r in declared for r in df.race_id)
df['declared_field']=df.race_id.map(declared);assert ((df.num>=1)&(df.num<=df.declared_field)).all();df['post_fraction']=(df.num-1)/(df.declared_field-1);df['post_band']=pd.cut(df.post_fraction,[-.01,1/3,2/3,1.01],labels=['inner','middle','outer']).astype(str)
df['post_dirt']=df.post_fraction*(df.surface=='ダート');df['post_sprint']=df.post_fraction*(df.distance<=1400);df['post_long']=df.post_fraction*(df.distance>=2000)
# Only actual previous starts validated in the source pipeline supply a layoff.
def month_add(day,n):
 y=day.year+(day.month-1+n)//12;m=(day.month-1+n)%12+1;return datetime.date(y,m,min(day.day,calendar.monthrange(y,m)[1]))
for name,n in [('layoff3',3),('layoff6',6)]:
 df[name]=[np.nan if not isinstance(prev,str) else int(datetime.datetime.strptime(date,'%Y%m%d').date()>=month_add(datetime.datetime.strptime(prev,'%Y%m%d').date(),n)) for prev,date in zip(df.previous_date,df.date)]
df['log_gap']=np.log1p(df.gap_days);assert (df.gap_days.dropna()>0).all();assert df.loc[df.gap_days.notna(),'previous_date'].lt(df.loc[df.gap_days.notna(),'date']).all()
df['layoff_band']=np.where(df.gap_days.isna(),'unknown',np.where(df.layoff6==1,'6+months',np.where(df.layoff3==1,'3-6months',np.where(df.gap_days<28,'under28days','28days-under3months'))))
factors=['overall','venue_factor','distance_factor','going_factor','form','lap'];nums=factors+['bonus','race_level_bonus','overall_count','venue_count','distance_count','going_count','form_count','lap_count','distance','field'];cats=['venue','surface','going','grade'];post=['post_fraction','post_dirt','post_sprint','post_long'];rest=['log_gap','layoff3','layoff6'];configs={'context_counts_baseline':nums,'plus_post_position':nums+post,'plus_layoff':nums+rest,'plus_both':nums+post+rest}
for c in cats:df[c]=df[c].fillna('unknown').astype(str)
def make(name):
 pre=ColumnTransformer([('numeric',Pipeline([('imputer',SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)),('scaler',StandardScaler())]),configs[name]),('category',OneHotEncoder(handle_unknown='ignore',sparse_output=False),cats)])
 return Pipeline([('pre',pre),('model',LogisticRegression(C=.1,max_iter=3000,random_state=17))])
def pick(frame,col):return frame.sort_values(['race_id',col,'num'],ascending=[True,False,True]).groupby('race_id',sort=True).head(1)
def metrics(t):
 n=len(t);k=int(t.y.sum());z=1.96;p=k/n if n else 0;mid=(p+z*z/(2*n))/(1+z*z/n) if n else 0;half=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)/(1+z*z/n) if n else 0
 ret={'observations':n,'races':int(t.race_id.nunique()),'wins':int(t.win.sum()),'places':k,'placePct':100*k/n if n else None,'placeWilson95':[100*(mid-half),100*(mid+half)] if n else None}
 for kind in ['win','place']:
  xs=t[t[kind+'_payout'].notna()];ret[kind+'PayoutRaces']=len(xs);ret[kind+'ROI']=float(xs[kind+'_payout'].sum()/len(xs)) if len(xs) else None
 return ret

def penalty(frame,countcol):
 cnt=frame[countcol];count_penalty=np.where(cnt==1,.25,np.where(cnt==2,.10,0));missing=.05*frame[factors].isna().sum(axis=1)
 frame['penalty_count']=frame.score-count_penalty;frame['penalty_missing']=frame.score-missing;frame['penalty_both']=frame.score-count_penalty-missing
 return frame
penalty(df,'overall_count');pieces=[];folds=[];frozen=None;coefs=[]
with threadpool_limits(limits=2):
 for day in sorted(df.date.unique()):
  train=df[df.date<day];test=df[df.date==day]
  if train.race_id.nunique()<36 or train.date.nunique()<3:continue
  assert train.date.max()<day;pred=test.copy();folds.append({'testDate':day,'trainThrough':train.date.max(),'trainRaces':int(train.race_id.nunique()),'testRaces':int(test.race_id.nunique()),'trainGapKnown':int(train.gap_days.notna().sum()),'testGapKnown':int(test.gap_days.notna().sum())})
  for name in configs:
   model=make(name);model.fit(train,train.y);pred[name]=model.predict_proba(test)[:,1]
   if name=='plus_both':coefs.append({'testDate':day,'terms':{k:float(v) for k,v in zip(model.named_steps['pre'].get_feature_names_out(),model.named_steps['model'].coef_[0]) if any(x in k for x in post+rest)}})
  pieces.append(pred)
 # Additional weekend evaluation freezes training before Dec19 for both Dec19 and Dec20.
 train=df[df.date<'20261219'];week=df[df.date.isin(['20261219','20261220'])].copy()
 for name in configs:
  model=make(name);model.fit(train,train.y);week[name]=model.predict_proba(week)[:,1]
 frozen=week
held=pd.concat(pieces,ignore_index=True);methods=['score','penalty_count','penalty_missing','penalty_both']+list(configs);periods={'all_oot':held,'before_latest_weekend':held[held.date<'20261219'],'latest_weekend_rolling':held[held.date>='20261219'],'latest_weekend_frozen':frozen};results={};pickledger=[]
for period,frame in periods.items():
 results[period]={}
 for method in methods:
  top=pick(frame,method);results[period][method]=metrics(top)
  for _,r in top.iterrows():pickledger.append({'period':period,'method':method,'raceId':r.race_id,'date':r.date,'num':int(r.num),'name':r['name'],'finish':None if pd.isna(r.finish) else int(r.finish),'win':int(r.win),'place':int(r.y),'postFraction':float(r.post_fraction),'gapDays':None if pd.isna(r.gap_days) else float(r.gap_days),'overallCount':int(r.overall_count)})
  if method in configs:results[period][method].update(rowLogLoss=float(log_loss(frame.y,frame[method],labels=[0,1])),rowBrier=float(brier_score_loss(frame.y,frame[method])))
 # Paired differences against the same fitting pipeline, not against a different model family.
 base=pick(frame,'context_counts_baseline').set_index('race_id');paired={}
 for name in ['plus_post_position','plus_layoff','plus_both']:
  t=pick(frame,name).set_index('race_id');assert set(t.index)==set(base.index);joined=pd.DataFrame({'date':base.date,'base':base.y,'new':t.y});delta=joined['new']-joined['base'];days=joined.groupby('date').agg(n=('base','size'),delta=('new','sum'));days['delta']=(joined.assign(delta=delta).groupby('date').delta.sum());ci=None
  if len(days)>=3:
   rng=np.random.default_rng(17);samples=rng.integers(0,len(days),(2000,len(days)));v=days.delta.to_numpy()[samples].sum(axis=1)/days.n.to_numpy()[samples].sum(axis=1)*100;ci=[float(x) for x in np.quantile(v,[.025,.975])]
  paired[name]={'gainedPlace':int((delta==1).sum()),'lostPlace':int((delta==-1).sum()),'placeDifferencePP':float(delta.mean()*100),'dayBootstrap95PP':ci,'testDates':len(days)}
 results[period]['paired']=paired
# Descriptive rates over scored horses and baseline selections. These do not measure causal frame/rest effects.
associations={}
for kind,col,values in [('post','post_band',['inner','middle','outer']),('layoff','layoff_band',['under28days','28days-under3months','3-6months','6+months','unknown'])]:
 associations[kind]={}
 for val in values:
  f=held[held[col]==val];tops=pick(held,'score');tops=tops[tops[col]==val];associations[kind][val]={'allScored':metrics(f),'standardTop':metrics(tops),'distinctRacesWithMembers':int(f.race_id.nunique())}
# Preserve score scale and selection policy for the stored-forecast replication.
saved=pd.DataFrame(load(ROOT/'maintenance/prediction-research/20261227-small-sample/snapshot-horse-ledger.json'));saved['date']=saved.date.astype(str);saved['race_id']=saved.raceId;saved['y']=saved.place;saved['win_payout']=saved.winPayout;saved['place_payout']=saved.placePayout
savedResults={};savedPicks=[]
for label,dates in [('previous',['20261212','20261213']),('latest',['20261219','20261220'])]:
 f=saved[saved.date.isin(dates)].copy();cnt=f.savedReviewTotal;count_penalty=np.where(cnt==1,.25,np.where(cnt==2,.10,0));missing=.05*f.factors.map(lambda x:sum(x.get(k) is None for k in ['overall','venue','distance','condition','form','lap']));f['penalty_count']=f.score-count_penalty;f['penalty_missing']=f.score-missing;f['penalty_both']=f.score-count_penalty-missing;savedResults[label]={}
 for method in ['score','penalty_count','penalty_missing','penalty_both']:
  t=pick(f,method);savedResults[label][method]=metrics(t)
  for _,x in t.iterrows():savedPicks.append({'period':label,'method':method,'raceId':x.raceId,'num':int(x.num),'name':x['name'],'finish':None if pd.isna(x.finish) else int(x.finish),'place':int(x.place),'savedReviewTotal':int(x.savedReviewTotal),'originalScore':float(x.score),'trialScore':float(x[method])})
# Audit official app frame values from already stored result responses; never fetch new external pages.
T=runpy.run_path(str(ROOT/'maintenance/historical-review-links/daily-maintenance/20261220-sportsnavi-start/extract-history.py'))['Tables'];audit={};issues=[];parsed={}
for file in (ROOT/'maintenance/historical-review-links/daily-maintenance').glob('*/reused-result-checks.json'):
 records=load(file)
 if not isinstance(records,list):continue
 for c in records:
  card=c.get('appCard',{});row=c.get('resultRow');rawfile=c.get('reusedResultFile');sha=c.get('rawSha256');name=c.get('horseName');date=card.get('date');venue=card.get('venue');rn=card.get('r')
  if not all([row,rawfile,sha,name,date,venue,rn]):continue
  try:
   raw=gzip.decompress((ROOT/rawfile).read_bytes());assert hashlib.sha256(raw).hexdigest()==sha
   if rawfile not in parsed:p=T();p.feed(raw.decode('utf8',errors='strict'));parsed[rawfile]=p.tables
   assert any(row==rr for table in parsed[rawfile] for rr in table);num=int(row[2]['text']);frame=int(row[1]['text']);horse=next(h for h in card['horses'] if h['name']==name);assert num==horse['num'] and 1<=frame<=8
  except (AssertionError,KeyError,ValueError,StopIteration,FileNotFoundError):continue
  key=(date,venue,rn,num);value={'date':date,'venue':venue,'raceNumber':rn,'num':num,'name':name,'appFrame':horse['frame'],'resultFrame':frame,'matches':horse['frame']==frame,'source':'sportsnavi','sourceFile':rawfile,'sha256':sha}
  if key in audit:assert audit[key]['resultFrame']==frame,'Saved source frame conflict'
  audit[key]=value
frameaudit=list(audit.values());save('frame-source-audit.json',frameaudit)
# Coverage in actual compared fields matters more than total imputed row count.
cov=held.groupby('race_id').agg(known=('gap_days',lambda s:int(s.notna().sum())),field=('gap_days','size'),date=('date','first'));coverage={'allRows':len(df),'allRaces':int(df.race_id.nunique()),'outOfTimeRows':len(held),'outOfTimeRaces':int(held.race_id.nunique()),'truePreviousStartKnownRows':int(df.gap_days.notna().sum()),'outOfTimePreviousStartKnownRows':int(held.gap_days.notna().sum()),'latestWeekendPreviousStartKnownRows':int(frozen.gap_days.notna().sum()),'ootRacesAtLeast80pctGapKnown':int((cov.known/cov.field>=.8).sum()),'frameAuditedPairs':len(frameaudit),'frameDiscrepancies':sum(not x['matches'] for x in frameaudit),'frameFeatureUsed':'declared-field-normalized horse number, not unverified stored frame','currentWeekResultsAdded':0,'latestResultDates':['20261219','20261220']}
save('results.json',{'metrics':results,'associations':associations,'savedForecastPenalties':savedResults,'coverage':coverage});save('folds.json',folds);save('coefficients.json',coefs);save('pick-ledger.json',pickledger);save('saved-penalty-picks.json',savedPicks);held[['race_id','date','num','name','finish','y','score','post_fraction','post_band','gap_days','layoff3','layoff6']+list(configs)].to_csv(O/'out-of-time.csv',index=False);save('gap-coverage-by-race.json',cov.reset_index().to_dict(orient='records'))
# Freeze fitted estimators before any Dec26-27 result becomes available.
next_models={}
with threadpool_limits(limits=2):
 for name in configs:
  model=make(name);model.fit(df,df.y);pre=model.named_steps['pre'];numeric=pre.named_transformers_['numeric'];imputer=numeric.named_steps['imputer'];scaler=numeric.named_steps['scaler'];onehot=pre.named_transformers_['category'];state={'numeric':configs[name],'categorical':cats,'imputerStatistics':imputer.statistics_.tolist(),'missingIndicatorFeatures':imputer.indicator_.features_.tolist(),'scalerMean':scaler.mean_.tolist(),'scalerScale':scaler.scale_.tolist(),'categories':[a.tolist() for a in onehot.categories_],'coefficient':model.named_steps['model'].coef_[0].tolist(),'intercept':float(model.named_steps['model'].intercept_[0]),'C':.1,'trainedThrough':max(df.date),'trainRaceIds':sorted(df.race_id.unique())}
  x=df[state['numeric']].to_numpy(dtype=float);missing=np.isnan(x);x=np.where(missing,np.asarray(state['imputerStatistics']),x);x=np.column_stack([x,missing[:,state['missingIndicatorFeatures']].astype(float)]);x=(x-np.asarray(state['scalerMean']))/np.asarray(state['scalerScale']);parts=[x]
  for key,vals in zip(cats,state['categories']):parts.append(np.column_stack([(df[key].to_numpy()==val).astype(float) for val in vals]))
  predicted=1/(1+np.exp(-np.clip(np.column_stack(parts)@np.asarray(state['coefficient'])+state['intercept'],-700,700)));assert np.max(np.abs(predicted-model.predict_proba(df)[:,1]))<1e-9;next_models[name]=state
save('models-frozen-for-next-results.json',{'trainedThrough':max(df.date),'inputSha256':plan['sha256'],'useOnlyForFutureUnseenLabels':True,'productionAdopted':False,'models':next_models})
print(json.dumps({'coverage':coverage,'savedForecastPenalties':savedResults,'all_oot':results['all_oot'],'latest_weekend_frozen':results['latest_weekend_frozen']},ensure_ascii=False,indent=2))
