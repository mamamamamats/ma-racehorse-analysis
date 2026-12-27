"""Verify all-data coverage, immutable source scores, unknown handling and model algebra."""
import pathlib,json,gzip,hashlib,datetime,math
import numpy as np,pandas as pd
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];load=lambda n:json.loads((P/n).read_text());prov=load('provenance.json');summary=load('summary.json');plan=load('plan.json');d=pd.read_csv(P/'all-horse-trials.csv.gz',dtype={'date':str,'race_id':str});source=json.loads(gzip.decompress((P/'rows-with-rest.json.gz').read_bytes()));targets=load('targets.json');held=load('held.json')
for f in prov['inputs']+load('sportsnavi-gap-inputs.json')+load('analysis-inputs.json'):assert hashlib.sha256((R/f['path']).read_bytes()).hexdigest()==f['sha256'],f['path']
assert prov['sourcePredictionDocuments']==414 and prov['canonicalPredictions']==344
assert len(targets)+len(held)==prov['canonicalPredictions'];assert len(source)==len(d)==summary['allRows']==3637 and d.race_id.nunique()==summary['allRaces']==298
assert not d.duplicated(['race_id','num']).any();assert len(load('model-rules.json'))==plan['combinations']==27
assert not summary['trainTestSplit'] and summary['fitEvaluationSameData']
for a in source:
 if a['rest_known']:
  gap=(datetime.datetime.strptime(a['date'],'%Y%m%d')-datetime.datetime.strptime(a['previous_date'],'%Y%m%d')).days;assert gap>0 and gap==a['gap_days'];assert a['rest_proof'].get('known',True)
known=int(d.rest_known.sum());assert known==load('rest-coverage.json')['knownRows']==933
assert int(d[d.is_level_engine].rest_known.sum())==1 and int(d[d.date>='20261226'].rest_known.sum())==0
for key in ['all_fit_win','all_fit_place']:
 assert d.loc[~d.rest_known,key].eq(0).all();assert d[key].abs().le(.3+1e-10).all();model=load('rest-fitted-models.json')[key];assert model['fitRows']==(len(d) if key=='all_fit_win' else int(d.place_payout.notna().sum()));assert model['unknownRestAdjustedRows']==0
 beta=model['rawLogitCoefficients'];raw=sum(d[t]*beta[t] for t in ['rest_under28','rest_90to179','rest_180plus']);expected=np.clip(raw/beta['score_z']*d.score_sd,-.3,.3);expected=np.where(d.rest_known,expected,0);assert np.allclose(expected,d[key],atol=1e-10)
for key in ['unknown50','unknown100']:
 unknown=d.is_level_engine&d[key+'_runs'].eq(0);assert d.loc[unknown,key+'_level_point'].isna().all();assert d.loc[unknown,key+'_status'].eq('unknown').all()
assert np.allclose(d.common_baseline,d.score-d.saved_level_bonus+d.baseline_bonus)
for v in load('model-rules.json'):
 level={'baseline5':'baseline_bonus','unknown50':'unknown50_bonus','unknown100':'unknown100_bonus'}[v['level']];expected=d.score-d.saved_level_bonus+d[level]
 if v['frame']!='none':expected=expected+d[v['frame']]
 if v['rest']!='none':expected=expected+d[v['rest']]
 assert np.allclose(expected,d[v['name']],atol=1e-10)
for k in ['historical10_raw','historical10_market']:assert d[k].abs().le(.3+1e-10).all()
frame=json.loads(gzip.decompress((P/'frame-bonus-evidence.json.gz').read_bytes()));assert len(frame)==2*len(d)
for f in frame:
 if f['level'] is None:assert f['bonus']==0
 else:assert f['starts']>=200 and f['races']>=20
metrics=load('metrics.json');main=[x for x in metrics if x['period']=='all_available'];assert len(main)==29
for x in main:assert x['races']==298 and x['winRaces']==x['placeRaces']==252
# Recalculate every main strategy's payouts and rescue/loss count on identical race IDs.
def pick(col):return d.sort_values(['race_id',col,'score_rank','num'],ascending=[True,False,True,True]).groupby('race_id').head(1).set_index('race_id')
base=pick('common_baseline')
for x in main:
 top=pick(x['name']);assert set(top.index)==set(base.index);assert int((top.num!=base.num).sum())==x['changedFavorites']
 for kind in ['win','place']:
  k=kind+'_payout';mask=top[k].notna()&base[k].notna();a=base[mask];b=top[mask];delta=b[k]-a[k];assert len(b)==252;assert abs(b[k].mean()-x[kind+'ROI'])<1e-9;assert abs(delta.sum()-x[kind+'DeltaYen'])<1e-9;assert int(((a[k]==0)&(b[k]>0)).sum())==x[kind+'Rescued'];assert int(((a[k]>0)&(b[k]==0)).sum())==x[kind+'Lost']
# Saved score stays unchanged, including after current-grade level replay.
src={(a['race_id'],a['num']):a['score'] for a in source}
for r in d.itertuples():assert abs(src[(r.race_id,r.num)]-r.score)<1e-10
assert prov['dbReads']==prov['dbWrites']==prov['productionChanges']==0
out={'status':'PASS','allPredictionsConsidered':414,'uniqueForecastRaces':344,'eligibleRaces':298,'payoutKnownRaces':252,'sourceQualityHolds':len(held),'combinations':27,'trainingAndEvaluationSameData':True,'trainTestSplit':False,'verifiedPreviousStartRows':known,'unknownRestNoAdjustment':True,'sourceScoresUnchanged':True,'dbReads':0,'dbWrites':0,'productionChanges':0};(P/'validation.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
