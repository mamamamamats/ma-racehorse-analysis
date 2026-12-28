"""Reproducible weekly offline study; consumes only the frozen public-source feature dataset."""
import os
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[key]='2'
from pathlib import Path
import json,calendar,hashlib,datetime,gzip
import numpy as np,pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler,OneHotEncoder
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score,brier_score_loss,log_loss
from scipy.stats import binomtest
from threadpoolctl import threadpool_limits
O=Path(__file__).parent;plan=json.loads((O/'plan.json').read_text());raw=json.loads((O/'dataset.json').read_text() if (O/'dataset.json').exists() else gzip.decompress((O/'dataset.json.gz').read_bytes()));df=pd.DataFrame(raw['rows']);df['date']=df['date'].astype(str)
factors=['overall','venue_factor','distance_factor','going_factor','form','lap'];base=factors+['bonus'];counts=['overall_count','venue_count','distance_count','going_count','form_count','lap_count'];cats=['venue','surface','going','grade']
def month_add(day,n):
 y=day.year+(day.month-1+n)//12;m=(day.month-1+n)%12+1
 return datetime.date(y,m,min(day.day,calendar.monthrange(y,m)[1]))
for k in base:df[k+'_dirt']=df[k]*(df.surface=='ダート').astype(float)
for k,n in [('layoff3',3),('layoff6',6)]:
 df[k]=[None if not isinstance(prev,str) else int(datetime.datetime.strptime(date,'%Y%m%d').date()>=month_add(datetime.datetime.strptime(prev,'%Y%m%d').date(),n)) for prev,date in zip(df.previous_date,df.date)]
new_groups={'layoff':['gap_days','layoff3','layoff6'],'style_pace':['style_pos','style_known','makuri_rate','pace_slow_share','pace_high_share','pace_reference_count','style_slow','style_high','style_frontlap','style_backlap'],'course_change':['changed_venue','changed_surface','distance_change']}
full=base+counts+['distance','field','race_level_bonus','lap_reference_count']+[k+'_dirt' for k in base]
configs={'previous_spec_lr':(base,[]),'full_counts_lr':(full,cats),'extended_lr':(full+sum(new_groups.values(),[]),cats+['style','predicted_pattern'])}
for key in factors:configs['without_'+key]=([k for k in base if k!=key],[])
for group,keys in new_groups.items():configs['extended_without_'+group]=([k for k in configs['extended_lr'][0] if k not in keys],cats+([] if group=='style_pace' else ['style','predicted_pattern']))
for c in set(sum([v[1] for v in configs.values()],[])):df[c]=df[c].fillna('unknown').astype(str)
def make(name):
 nums,ct=configs[name];pre=ColumnTransformer([('numeric',Pipeline([('imputer',SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)),('scaler',StandardScaler())]),nums),('category',OneHotEncoder(handle_unknown='ignore',sparse_output=False),ct)]);return Pipeline([('pre',pre),('model',LogisticRegression(C=.1,max_iter=3000,random_state=17))])
def top(frame,values):return frame.assign(_prediction=np.asarray(values)).sort_values(['race_id','_prediction','num'],ascending=[True,False,True]).groupby('race_id',sort=True).head(1)
def wilson(k,n):
 if not n:return None
 z=1.959963984540054;p=k/n;den=1+z*z/n;mid=(p+z*z/(2*n))/den;half=z*np.sqrt((p*(1-p)+z*z/(4*n))/n)/den;return [max(0,float(mid-half)),min(1,float(mid+half))]
def metric(frame,values,probability=False):
 t=top(frame,values);n=len(t);r={'races':n,'wins':int(t.win.sum()),'places':int(t.y.sum()),'winRate':float(t.win.mean()) if n else None,'placeRate':float(t.y.mean()) if n else None,'winRateWilson95':wilson(t.win.sum(),n),'placeRateWilson95':wilson(t.y.sum(),n),'dates':sorted(t.date.unique().tolist())}
 for p in ['win','place']:
  known=t[p+'_payout'].notna();nr=int(known.sum());paid=float(t.loc[known,p+'_payout'].sum());r[p+'ROI']={'races':nr,'stakeJPY':nr*100,'returnJPY':paid,'percent':paid/nr if nr else None}
 if probability and len(frame) and frame.y.nunique()==2:
  r.update(auc=float(roc_auc_score(frame.y,values)),logLoss=float(log_loss(frame.y,np.clip(values,1e-9,1-1e-9))),brier=float(brier_score_loss(frame.y,values)))
 return r
def paired(frame,a,b):
 x=top(frame,a).set_index('race_id');y=top(frame,b).set_index('race_id');assert set(x.index)==set(y.index);y=y.loc[x.index];delta=(y.y-x.y).astype(float);gain=int(((y.y==1)&(x.y==0)).sum());loss=int(((y.y==0)&(x.y==1)).sum());ds=sorted(x.date.unique());ci=None
 if len(ds)>=3:
  rng=np.random.default_rng(17);groups=[delta[x.date==d].to_numpy() for d in ds];boots=[float(np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]).mean()) for _ in range(2000)];ci=np.quantile(boots,[.025,.975]).tolist()
 return {'sameRaces':len(x),'gain':gain,'loss':loss,'placeRateDifferencePP':float(delta.mean()*100),'dateBlockBootstrap95PP':[v*100 for v in ci] if ci else None,'independentDates':len(ds),'pairedBinomialP':float(binomtest(gain,gain+loss,.5).pvalue) if gain+loss else 1.0}
trials=plan['weightTrials'];mapping={'overall':'overall','venue':'venue_factor','distance':'distance_factor','condition':'going_factor','form':'form','lap':'lap'};weight_columns=[]
for trial in trials:
 w=trial['weights'];num=np.zeros(len(df));den=np.zeros(len(df));bonus=np.zeros(len(df))
 for key,col in mapping.items():
  valid=df[col].notna();num+=df[col].fillna(0).to_numpy()*w[key];den+=valid.to_numpy()*w[key]
 for key,col,count in [('venue','venue_factor','venue_count'),('distance','distance_factor','distance_count'),('condition','going_factor','going_count')]:
  eligible=(df[count]>=3)&(df[col]>=3);unique=eligible.groupby(df.race_id).transform('sum')==1
  bonus+=np.where(eligible,(1.2+np.clip((df[col].fillna(0)-3)*.55,0,1.5)+np.where(unique,1.5,0))*w[key]/6,0)
 name='weight_'+trial['id'];df[name]=num/den+trial['bonusScale']*bonus+df.race_level_bonus;weight_columns.append(name)
assert float(np.max(np.abs(df.weight_standard-df.score)))<1e-8,'fixed standard formula drift'

def select_weight(train):
 dates=sorted(train.date.unique());cut=max(1,int(len(dates)*.7));learn=train[train.date.isin(dates[:cut])];val=train[train.date.isin(dates[cut:])]
 if learn.race_id.nunique()<20 or val.race_id.nunique()<10:return 'weight_standard'
 scores={k:metric(val,val[k]) for k in weight_columns};return sorted(weight_columns,key=lambda k:(-scores[k]['places'],-scores[k]['wins'],k!='weight_standard',k))[0]

def model_state(model,name,train):
 pre=model.named_steps['pre'];numeric=pre.named_transformers_['numeric'];imp=numeric.named_steps['imputer'];sc=numeric.named_steps['scaler'];ct=pre.named_transformers_['category'];nums,categories=configs[name]
 state={'schemaVersion':1,'model':'standardized-logistic','specification':name,'target':'top3','numeric':nums,'categorical':categories,'imputerStatistics':imp.statistics_.tolist(),'missingIndicatorFeatures':imp.indicator_.features_.tolist(),'scalerMean':sc.mean_.tolist(),'scalerScale':sc.scale_.tolist(),'categories':[a.tolist() for a in ct.categories_] if categories else [],'coefficient':model.named_steps['model'].coef_[0].tolist(),'intercept':float(model.named_steps['model'].intercept_[0]),'transformedFeatures':pre.get_feature_names_out().tolist(),'trainRaceIds':sorted(train.race_id.unique().tolist()),'trainThrough':max(train.date),'C':.1};return state

def predict_state(state,frame):
 x=frame[state['numeric']].to_numpy(dtype=float);missing=np.isnan(x);x=np.where(missing,np.asarray(state['imputerStatistics']),x);x=np.column_stack([x,missing[:,state['missingIndicatorFeatures']].astype(float)]);x=(x-np.asarray(state['scalerMean']))/np.asarray(state['scalerScale']);columns=[x]
 for key,values in zip(state['categorical'],state['categories']):columns.append(np.column_stack([(frame[key].to_numpy()==v).astype(float) for v in values]))
 x=np.column_stack(columns);z=x@np.asarray(state['coefficient'])+state['intercept'];return 1/(1+np.exp(-np.clip(z,-700,700)))

old_states=json.loads((O.parent/'20261221/fitted-models-for-next-week.json').read_text())['models']
frozen_weekend={}
frozen_predictions=None
for name,state in old_states.items():
 assert state['trainThrough']<'20261226'
 frame=df[(df.date>='20261226')&(df.date<='20261227')]
 values=predict_state(state,frame) if len(frame) else []
 frozen_weekend[name]=metric(frame,values,True) if len(frame) else None
 if frozen_predictions is None:frozen_predictions=frame[['race_id','date','num','name','finish','win','y','win_payout','place_payout']].copy()
 frozen_predictions[name]=values
frozen_predictions.to_csv(O/'previous-frozen-weekend-predictions.csv',index=False)
(O/'previous-frozen-weekend.json').write_text(json.dumps({'source':'../20261221/fitted-models-for-next-week.json','models':frozen_weekend,'trainThrough':{n:s['trainThrough'] for n,s in old_states.items()},'refit':False},ensure_ascii=False,indent=2)+'\n')
methods=list(configs);pieces=[];folds=[];coefs=[];frozen={};week='20261226'
with threadpool_limits(limits=2):
 for d in sorted(df.date.unique()):
  train=df[df.date<d];test=df[df.date==d]
  if train.race_id.nunique()<36 or train.date.nunique()<3:continue
  assert max(train.date)<min(test.date);pred=test.copy();fold={'testDate':d,'trainRaces':int(train.race_id.nunique()),'testRaces':int(test.race_id.nunique()),'trainDates':sorted(train.date.unique().tolist()),'selectedWeight':select_weight(train)}
  pred['weight_train_selected']=pred[fold['selectedWeight']]
  for name in methods:
   model=make(name);model.fit(train,train.y);pred[name]=model.predict_proba(test)[:,1]
   if name=='previous_spec_lr':coefs.append({'testDate':d,'trainRaces':fold['trainRaces'],'coefficients':dict(zip(model.named_steps['pre'].get_feature_names_out(),model.named_steps['model'].coef_[0].tolist()))})
   if d>=week and max(train.date)<week and name in ['previous_spec_lr','full_counts_lr','extended_lr']:
    state=model_state(model,name,train);assert np.max(np.abs(predict_state(state,test)-pred[name].to_numpy()))<1e-9;frozen[name]=state
  pieces.append(pred);folds.append(fold)
held=pd.concat(pieces,ignore_index=True) if pieces else df.iloc[:0].copy();all_methods=['score','previous_spec_lr','full_counts_lr','extended_lr','extended_without_layoff','extended_without_style_pace','extended_without_course_change','weight_train_selected']+weight_columns
periods={'outOfTimeCumulative':held,'weekend':held[(held.date>='20261226')&(held.date<='20261227')],'beforeWeekend':held[held.date<'20261226']};results={}
for period,frame in periods.items():
 results[period]={name:metric(frame,frame[name],name in methods) for name in all_methods};results[period]['paired']={name:paired(frame,frame.score,frame[name]) for name in ['previous_spec_lr','full_counts_lr','extended_lr','weight_train_selected']} if len(frame) else {}
contributions={}
for key in factors:
 a=metric(held,held.previous_spec_lr);b=metric(held,held['without_'+key]);contributions[key]={'referencePlaces':a['places'],'withoutPlaces':b['places'],'placeRateLossWhenRemovedPP':(a['placeRate']-b['placeRate'])*100,'definition':'drop only this direct factor column, refit same LR; derived aptitude bonus kept, so not a causal total factor effect','standardizedCoefficientMean':float(np.mean([f['coefficients'].get('numeric__'+key,0) for f in coefs])),'latestCoefficient':coefs[-1]['coefficients'].get('numeric__'+key) if coefs else None}
new_effects={g:paired(held,held['extended_without_'+g],held.extended_lr) for g in new_groups};week_effects={g:paired(periods['weekend'],periods['weekend']['extended_without_'+g],periods['weekend'].extended_lr) for g in new_groups} if len(periods['weekend']) else {}
subgroups=[]
held['distance_band']=pd.cut(held.distance,[-np.inf,1400,1800,2200,np.inf],labels=['<=1400','1401-1800','1801-2200','>=2201']).astype(str);df['distance_band']=pd.cut(df.distance,[-np.inf,1400,1800,2200,np.inf],labels=['<=1400','1401-1800','1801-2200','>=2201']).astype(str)
for keys in [['surface'],['surface','distance_band'],['surface','venue','distance']]:
 for label,group in held.groupby(keys,dropna=False):
  label=label if isinstance(label,tuple) else (label,);train=df[df.date<min(group.date)];mask=np.ones(len(train),dtype=bool)
  for key,value in zip(keys,label):mask&=train[key].to_numpy()==value
  ntrain=int(train.loc[mask,'race_id'].nunique());n=int(group.race_id.nunique());subgroups.append({'groupBy':keys,'condition':[str(v) for v in label],'testRaces':n,'initialTrainRaces':ntrain,'enoughForRecommendation':n>=20 and ntrain>=40,'baseline':metric(group,group.score),'previousSpec':metric(group,group.previous_spec_lr),'extended':metric(group,group.extended_lr)})
base_top=top(held,held.score);sample_effects=[]
for key,bins,labels in [('overall_count',[-np.inf,2,5,np.inf],['1-2','3-5','6+']),('lap_count',[-np.inf,0,2,np.inf],['0','1-2','3+'])]:
 tags=pd.cut(base_top[key],bins,labels=labels)
 for tag in labels:
  t=base_top[tags==tag];sample_effects.append({'factor':key,'countBin':tag,'races':len(t),'wins':int(t.win.sum()),'places':int(t.y.sum()),'placeRate':float(t.y.mean()) if len(t) else None,'definition':'association among baseline-selected horses, not causal effect of collecting more data'})
saved=json.loads((O/'saved-snapshots.json').read_text());saved_metrics={}
for scope in ['all','weekend']:
 rows=[r for r in saved if r['complete'] and r['place'] is not None and (scope=='all' or '20261226'<=r['date']<='20261227')]
 saved_metrics[scope]={}
 for timing in ['all','prior-day','same-day-preoff-unverified','later-day-retrospective']:
  a=[r for r in rows if timing=='all' or r['timing']==timing];n=len(a);v={'races':n,'wins':sum(r['win'] for r in a),'places':sum(r['place'] for r in a),'winRate':sum(r['win'] for r in a)/n if n else None,'placeRate':sum(r['place'] for r in a)/n if n else None}
  for k in ['win','place']:
   pay=[r[k+'_payout'] for r in a if r[k+'_payout'] is not None];v[k+'ROI']={'races':len(pay),'percent':sum(pay)/len(pay) if pay else None}
  saved_metrics[scope][timing]=v
latest_week=results['weekend'];common_before=results['beforeWeekend'];cumulative=results['outOfTimeCumulative'];changes={name:{'priorPopulationRaces':common_before[name]['races'],'addedWeekendRaces':latest_week[name]['races'],'cumulativeRaces':cumulative[name]['races'],'placeRateChangeFromAddingWeekendPP':(cumulative[name]['placeRate']-common_before[name]['placeRate'])*100 if common_before[name]['races'] else None,'interpretation':'addition effect on a changed population, not paired improvement or true week-on-week change'} for name in ['score','previous_spec_lr','full_counts_lr','extended_lr']}
missing={k:{'known':int(df[k].notna().sum()),'total':len(df),'coverage':float(df[k].notna().mean())} for k in ['gap_days','style_pos','pace_slow_share','changed_venue','distance_change']}
output={'schemaVersion':1,'target':'top3 model, top1 selected horse win and place measured separately','datasetRaces':int(df.race_id.nunique()),'horseRows':len(df),'minimumTrainRaces':36,'testRaces':int(held.race_id.nunique()),'trainingOnlyRaces':int(df.race_id.nunique()-held.race_id.nunique()),'folds':folds,'metrics':results,'factorContributions':contributions,'coefficientsByFold':coefs,'newFactorLeaveGroupOut':new_effects,'weekendNewFactorLeaveGroupOut':week_effects,'newFactorCoverage':missing,'subgroups':subgroups,'sampleCountAssociation':sample_effects,'savedSnapshotMetrics':saved_metrics,'additionEffect':changes,'actualWeekOnWeekComparison':'see comparison.json: paired prior race population and added population separated','actualPreviousFittedModelComparison':frozen_weekend,'previousModelReason':'Previous20261221 frozen estimators evaluated separately without refitting. Rolling fits use refreshed retrospective grades.157/121 counts remain historical references only.','frozenModelSerializationParity':True,'dbReads':0,'dbWrites':0,'productionChanges':0}
def clean(value):
 if isinstance(value,dict):return {k:clean(v) for k,v in value.items()}
 if isinstance(value,list):return [clean(v) for v in value]
 if isinstance(value,(np.integer,)):return int(value)
 if isinstance(value,(np.floating,float)):return float(value) if np.isfinite(value) else None
 return value
(O/'results.json').write_text(json.dumps(clean(output),ensure_ascii=False,indent=2)+'\n');(O/'fitted-models-before-weekend.json').write_text(json.dumps(clean({'schemaVersion':1,'trainedBefore':'20261226','models':frozen}),ensure_ascii=False,indent=2)+'\n')
columns=['race_id','date','num','name','finish','win','y','score','win_payout','place_payout']+all_methods[1:];held[columns].to_csv(O/'out-of-time-predictions.csv',index=False)
(O/'race-ledger.json').write_text(json.dumps({'schemaVersion':1,'firstWeeklyRun':False,'races':raw['targets'],'newWeekendRaceIds':[r['raceId'] for r in raw['targets'] if '20261226'<=r['date']<='20261227']},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'races':output['datasetRaces'],'testRaces':output['testRaces'],'weekend':{k:{z:v[z] for z in ['races','wins','places','placeRate']} for k,v in latest_week.items() if k in ['score','previous_spec_lr','full_counts_lr','extended_lr']},'cumulative':{k:{z:v[z] for z in ['races','wins','places','placeRate']} for k,v in cumulative.items() if k in ['score','previous_spec_lr','full_counts_lr','extended_lr']},'gapCoverage':missing['gap_days']},ensure_ascii=False))

# Freeze a final estimator for the next unseen weekend; never deploy it.
next_models={}
with threadpool_limits(limits=2):
 for name in ['previous_spec_lr','full_counts_lr','extended_lr']:
  model=make(name);model.fit(df,df.y);state=model_state(model,name,df);assert np.max(np.abs(predict_state(state,df)-model.predict_proba(df)[:,1]))<1e-9;next_models[name]=state
(O/'fitted-models-for-next-week.json').write_text(json.dumps(clean({'schemaVersion':1,'trainedAtResearchRun':'20261228','trainedThrough':max(df.date),'models':next_models}),ensure_ascii=False,indent=2)+'\n')
