"""All-data exploratory compound analysis, no train/test split or production writes."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='2'
import pathlib,json,itertools,hashlib,math,gzip
import numpy as np,pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler,OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];plan=json.loads((P/'plan.json').read_text());d=pd.DataFrame(json.loads(gzip.decompress((P/'rows-with-rest.json.gz').read_bytes())));d['date']=d.date.astype(str)
def clean(x):
 if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
 if isinstance(x,list):return [clean(v) for v in x]
 if isinstance(x,np.integer):return int(x)
 if isinstance(x,np.bool_):return bool(x)
 if isinstance(x,(float,np.floating)) and not math.isfinite(x):return None
 return x
def save(n,x):(P/n).write_text(json.dumps(clean(x),ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def pick(g,col):return g.sort_values(['race_id',col,'score_rank','num'],ascending=[True,False,True,True]).groupby('race_id').head(1).set_index('race_id')
d['field_bin']=pd.cut(d.field_size,[0,7,11,15,18],labels=['2-7','8-11','12-15','16-18']).astype(str);d['distance_band']=pd.cut(d.distance,[0,1400,1900,10000],labels=['sprint','mile-middle','long']).astype(str);d['course_era']=np.where(d.venue=='京都','京都改修後','対象期間内');classes={'un':'未勝利','new':'新馬','1s':'1勝クラス','2s':'2勝クラス','3s':'3勝クラス','op':'オープン','g1':'G1','g2':'G2','g3':'G3','l':'オープン'};d['race_class']=d.grade.map(lambda x:classes.get(str(x).lower(),str(x)))
# All 10 tracks' historical frame table is frozen independently of these forecasts.
source=R/'maintenance/prediction-research/20261227-historical-frame-on-saved/historical-frame-weights.csv.gz';fp=json.loads((source.parent/'plan.json').read_text());w=pd.read_csv(source,low_memory=False);frame_evidence=[]
for rule,expect in [('historical10_raw','uniform_top3'),('historical10_market','plackett_luce_top3_final_odds')]:
 sub=w[(w.trainStartYear==2016)&(w.expectation==expect)&w.eligible];maps=[]
 for lev,keys in enumerate(fp['hierarchy']):maps.append({tuple(r[k] for k in keys)+(int(r['bracket']),):r for r in sub[sub.level==lev].to_dict('records')})
 delta=[]
 for row in d.to_dict('records'):
  chosen=None;record=None
  for lev,keys in enumerate(fp['hierarchy']):
   r=maps[lev].get(tuple(row[k] for k in keys)+(int(row['frame']),))
   if r is not None:chosen=lev;record=r;break
  bonus=0 if record is None else float(np.clip(fp['coefficient']*record['residual'],-fp['capPoints'],fp['capPoints']));delta.append(bonus);frame_evidence.append({'race_id':row['race_id'],'num':row['num'],'rule':rule,'bonus':bonus,'level':chosen,'starts':None if record is None else record['starts'],'races':None if record is None else record['races']})
 d[rule]=delta
# Learn genuine-rest partial effects from every observed outcome, as requested.
d['score_sd']=d.groupby('race_id').score.transform('std').fillna(0).clip(.5,3);d['score_z']=(d.score-d.groupby('race_id').score.transform('mean'))/d.score_sd;d['score_coverage']=d.groupby('race_id').num.transform('size')/d.field_size;d['rest_known_numeric']=d.rest_known.astype(float);d['rest_band']=np.where(~d.rest_known,'unknown',np.where(d.gap_days<28,'under28',np.where(d.gap_days<90,'28to89_reference',np.where(d.gap_days<180,'90to179','180plus'))))
bandSupport=[];rest_terms=[]
for band in ['under28','90to179','180plus']:
 g=d[d.rest_band==band];eligible=len(g)>=20 and g.name.nunique()>=20 and g.race_id.nunique()>=5;name='rest_'+band;d[name]=((d.rest_band==band)&eligible).astype(float);rest_terms.append(name);bandSupport.append({'band':band,'horses':len(g),'races':int(g.race_id.nunique()),'distinctHorses':int(g.name.nunique()),'eligible':eligible})
nums=['score_z','field_size','score_coverage','rest_known_numeric']+rest_terms;cats=['engine_version','venue','surface','distance_band','grade']
for k in cats:d[k]=d[k].fillna('unknown').astype(str)
rest_models={}
for name,label in [('all_fit_win','win'),('all_fit_place','place')]:
 valid=d if label=='win' else d[d.place_payout.notna()];y=valid.win if label=='win' else (valid.place_payout>0).astype(int)
 pre=ColumnTransformer([('numeric',StandardScaler(),nums),('categories',OneHotEncoder(handle_unknown='ignore',sparse_output=False),cats)]);model=Pipeline([('pre',pre),('fit',LogisticRegression(C=.1,max_iter=3000,random_state=17))])
 with threadpool_limits(limits=2):model.fit(valid,y)
 scale=model.named_steps['pre'].named_transformers_['numeric'].scale_;coef=model.named_steps['fit'].coef_[0][:len(nums)]/scale;raw=dict(zip(nums,coef));scorebeta=raw['score_z'];linear=sum(d[t].to_numpy()*raw[t] for t in rest_terms);bonus=np.clip(linear/scorebeta*d.score_sd.to_numpy(),-.3,.3) if scorebeta>.05 else np.zeros(len(d));bonus=np.where(d.rest_known,bonus,0);d[name]=bonus
 rest_models[name]={'target':label,'fitRows':len(valid),'fitRaces':int(valid.race_id.nunique()),'split':'none; same entire dataset used for fitting and evaluation','rawLogitCoefficients':{k:float(v) for k,v in raw.items()},'C':.1,'scoreCoefficientPositive':bool(scorebeta>.05),'bandSupport':bandSupport,'meanAbsBonusKnown':float(np.abs(bonus[d.rest_known]).mean()),'maxAbsBonus':float(np.abs(bonus).max()),'referenceBand':'28to89_reference','unknownRestAdjustedRows':int((~d.rest_known&(np.abs(bonus)>0)).sum())}
save('rest-fitted-models.json',rest_models);
with gzip.GzipFile(str(P/'frame-bonus-evidence.json.gz'),'wb',mtime=0) as f:f.write((json.dumps(clean(frame_evidence),ensure_ascii=False,indent=2)+'\n').encode())

for key in ['unknown50','unknown100']:
 d[key+'_level_point']=np.where(d.is_level_engine&(d[key+'_runs']>0),d[key+'_bonus']/.75,np.nan)
 d[key+'_status']=np.where(~d.is_level_engine,'not_in_original_engine',np.where(d[key+'_runs']>0,'known','unknown'))
# Baseline is the exact same current-input level replay for all comparisons.
d['common_baseline']=d.score-d.saved_level_bonus+d.baseline_bonus;d['saved_original']=d.score;rules=[]
for l,f,r in itertools.product(plan['levelRules'],plan['frameRules'],plan['restRules']):
 col='L'+l+'_F'+f+'_R'+r;level={'baseline5':'baseline_bonus','unknown50':'unknown50_bonus','unknown100':'unknown100_bonus'}[l];d[col]=d.score-d.saved_level_bonus+d[level]+(0 if f=='none' else d[f])+(0 if r=='none' else d[r]);rules.append({'name':col,'level':l,'frame':f,'rest':r})
restcov=d.groupby('race_id').rest_known.sum()/d.groupby('race_id').field_size.first();eligible80=set(restcov[restcov>=.8].index);periods={'all_available':d,'current_v3':d[d.is_level_engine],'exact_saved_level_match':d[d.strict_race_match],'latest_weekend':d[d.date.isin(['20261226','20261227'])],'rest80pct_known':d[d.race_id.isin(eligible80)],'matching_going_only':d[d.snapshot_going_matches]};metrics=[];picks=[];changes=[]
for period,g in periods.items():
 if g.empty:continue
 base=pick(g,'common_baseline')
 for variant in [{'name':'saved_original','level':'saved','frame':'none','rest':'none'},{'name':'common_baseline','level':'baseline5','frame':'none','rest':'none'}]+rules:
  name=variant['name'];top=pick(g,name);a=base;out={'period':period,**variant,'races':len(top),'changedFavorites':int((top.num!=base.num).sum()),'finishWins':int(top.win.sum()),'top3':int(top.top3.sum())}
  for kind in ['win','place']:
   key=kind+'_payout';known=top[key].notna()&base[key].notna();aa=base[known];bb=top[known];delta=bb[key]-aa[key];stake=len(bb)*100;paid_hits=bb[key]>0;rescue=(aa[key]==0)&paid_hits;lost=(aa[key]>0)&(bb[key]==0);positive=delta[delta>0]
   out[kind+'Races']=len(bb);out[kind+'Hits']=int(paid_hits.sum());out[kind+'ROI']=float(bb[key].sum()/len(bb)) if len(bb) else None;out[kind+'ReturnYen']=float(bb[key].sum());out[kind+'DeltaYen']=float(delta.sum());out[kind+'Rescued']=int(rescue.sum());out[kind+'Lost']=int(lost.sum());out[kind+'LargestGain']=float(positive.max()) if len(positive) else 0;out[kind+'DeltaWithoutLargestGain']=float(delta.sum()-(positive.max() if len(positive) else 0))
  metrics.append(out)
  for rid,row in top.iterrows():
   old=base.loc[rid];pick_record={'period':period,'model':name,'race_id':rid,'num':int(row['num']),'trial_score':float(row[name])};picks.append(pick_record)
   if row.num!=old.num:changes.append({'period':period,'model':name,'race_id':rid,'date':row.date,'venue':row.venue,'race_number':row.race_number,'race_name':row.race_name,'before':{k:old[k] for k in ['num','name','finish','win_payout','place_payout']},'after':{k:row[k] for k in ['num','name','finish','win_payout','place_payout']},'winDelta':None if pd.isna(row.win_payout) else float(row.win_payout-old.win_payout),'placeDelta':None if pd.isna(row.place_payout) else float(row.place_payout-old.place_payout)})
save('metrics.json',metrics)
# Compress evidence, retaining every combination and all unchanged picks, not only the best.
for name,data in [('pick-ledger.json.gz',picks),('changed-favorites.json.gz',changes)]:
 with __import__('gzip').GzipFile(str(P/name),'wb',mtime=0) as f:f.write((json.dumps(clean(data),ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())
d.to_csv(P/'all-horse-trials.csv.gz',index=False,compression={'method':'gzip','mtime':0});save('model-rules.json',rules)
knownByDate=d.groupby('date').agg(rows=('num','size'),known=('rest_known','sum'),races=('race_id','nunique')).reset_index();knownByDate.to_csv(P/'rest-coverage-by-date.csv',index=False)
summary={'allRows':len(d),'allRaces':int(d.race_id.nunique()),'winPayoutKnownRaces':int(d[d.win_payout.notna()].race_id.nunique()),'placePayoutKnownRaces':int(d[d.place_payout.notna()].race_id.nunique()),'currentV3Races':int(d[d.is_level_engine].race_id.nunique()),'knownRestRows':int(d.rest_known.sum()),'knownRestCurrentV3':int(d[d.is_level_engine].rest_known.sum()),'knownRestLatestWeekend':int(d[d.date>='20261226'].rest_known.sum()),'rest80pctKnownRaces':len(eligible80),'allInputDates':[d.date.min(),d.date.max()],'engines':d.groupby('engine_version').race_id.nunique().to_dict(),'combinationCount':len(rules),'trainTestSplit':False,'fitEvaluationSameData':True,'baselineOriginalFavoriteDifferences':int((pick(d,'saved_original').num!=pick(d,'common_baseline').num).sum()),'dbReads':0,'dbWrites':0,'productionChanges':0};save('summary.json',summary)
# Deterministic fixed-model ranking for display; selection bias is explicit.
ranked=[x for x in metrics if x['period']=='all_available' and x['name'] not in ['saved_original','common_baseline']];save('all-sample-leaderboard.json',{'win':sorted(ranked,key=lambda x:(-x['winROI'],-x['placeROI'],x['name'])),'place':sorted(ranked,key=lambda x:(-x['placeROI'],-x['winROI'],x['name']))});print(json.dumps(summary,ensure_ascii=False,indent=2));print(json.dumps(sorted(ranked,key=lambda x:-x['placeROI'])[:4],ensure_ascii=False,indent=2))
