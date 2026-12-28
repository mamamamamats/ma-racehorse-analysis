from pathlib import Path
import gzip,json,runpy,hashlib
import numpy as np
P=Path(__file__).resolve().parent;R=P.parents[2];risk=runpy.run_path(str(R/'scripts/risk-adjusted-kelly.py'));records=json.loads(gzip.decompress((R/'maintenance/prediction-research/20261228-whole-field/horse-ledger.json.gz').read_bytes()));catalog=json.loads((R/'ticket-advisor-catalog.json').read_text());engine='shared-six-race-level-v3'
ensembles={block:risk['bootstrap_coefficients'](records,engine,repetitions=200,block=block) for block in ['race','date']}
(P/'bootstrap-coefficients.json').write_text(json.dumps(ensembles,indent=2)+'\n');coeff=np.array(ensembles['race']['coefficients']);date_coeff=np.array(ensembles['date']['coefficients']);summary={'engine':engine,'races':ensembles['race']['races'],'raceRefits':len(coeff),'dateRefits':len(date_coeff),'independentDates':ensembles['date']['resamplingUnits'],'raceCoefficientP10':np.quantile(coeff,.1,axis=0).tolist(),'raceCoefficientP90':np.quantile(coeff,.9,axis=0).tolist(),'dateCoefficientP10':np.quantile(date_coeff,.1,axis=0).tolist(),'dateCoefficientP90':np.quantile(date_coeff,.9,axis=0).tolist(),'productionProfitValidated':False,'dbReads':0,'dbWrites':0}
# Historic odds are biased, post-race reference observations, never pre-off execution evidence.
odds=json.loads((R/'maintenance/prediction-research/20261228-learned-ticket-odds/saved-win-odds.json').read_text());by={r['raceId']:r for r in records if r['engine']==engine};audits=[]
for o in odds:
 r=by.get(o['race_id'])
 if not r:continue
 h=next((h for h in r['runners'] if h['num']==o['num'] and h['name']==o['name'] and h['finish']==o['finish'] and h['score'] is not None),None)
 if not h:continue
 orders,probs=risk['scenarios'](r['runners'],coeff);H=risk['ticket_matrix'](orders,r['runners'],[{'type':'win','numbers':[h['num']]}]);p=(probs@H)[:,0];g=risk['gate'](p,o['winOdds']);audits.append({'raceId':r['raceId'],'num':h['num'],'name':h['name'],'finish':h['finish'],'odds':o['winOdds'],'timing':o['oddsTiming'],**g})
summary['historicQuotedStarts']=len(audits);summary['meanEVPasses']=sum(a['meanExpectedReturnPercent']>100 for a in audits);summary['conservativePasses']=sum(a['accepted'] for a in audits);summary['quoteSampleLimitation']='Selected archived post-race single odds only, in-sample; not strategy profitability validation'
(P/'historic-odds-gate.json').write_text(json.dumps(audits,ensure_ascii=False,indent=2)+'\n');(P/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
# Hypothetical prices, explicitly illustrative; no live purchase output.
example=next(r for r in records if r['engine']==engine and r['fieldSize']>=8 and len(r['horses'])>=8);orders,probs=risk['scenarios'](example['runners'],coeff);nums=[h['num'] for h in example['horses']];tickets=[{'type':'win','numbers':[nums[0]]},{'type':'wide','numbers':nums[:2]},{'type':'trio','numbers':nums[:3]}];H=risk['ticket_matrix'](orders,example['runners'],tickets);mean=(probs@H).mean(axis=0)
for t,p in zip(tickets,mean):t['odds']=round(1.4/p,1)
trial=risk['plan'](example['runners'],coeff,tickets,bankroll=10000,race_cap=1000,fraction=.25);(P/'illustrative-kelly.json').write_text(json.dumps({'hypotheticalOdds':True,'bankrollExampleNotUserSetting':10000,'raceCap':1000,'tickets':tickets,'trial':trial},ensure_ascii=False,indent=2)+'\n')
