"""Offline coverage audit and descriptive Kelly sensitivity; never infer loser odds from payouts."""
from pathlib import Path
import json,gzip,zipfile,runpy,collections,hashlib,urllib.parse
import numpy as np
P=Path(__file__).resolve().parent; R=P.parents[2]
def save(name,obj): (P/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
collect=runpy.run_path(str(R/'scripts/update-ticket-calibration.py'))['collect'];records,meta=collect(R)
risk=runpy.run_path(str(R/'scripts/risk-adjusted-kelly.py'));manifest=json.loads((R/'prediction-data/manifest.json').read_text());fields=collections.Counter();samples={};docs=collections.Counter();sources=[];results=[]
def scan(x,collection):
 if isinstance(x,dict):
  for k,v in x.items():
   if any(s in k.lower() for s in ['odds','オッズ']):fields[collection+':'+k]+=1;samples.setdefault(collection+':'+k,str(v)[:120])
   scan(v,collection)
 elif isinstance(x,list):
  for v in x:scan(v,collection)
for f in manifest['files']:
 path=R/'prediction-data'/f['path'];d=json.loads(path.read_text());docs[f['collection']]+=len(d.get('documents',[]));scan(d,f['collection']);sources.append({'path':str(path.relative_to(R)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
 if f['collection']=='raceResults':results+=d['documents']
with zipfile.ZipFile(R/'keiba-data.json.zip') as z:master=json.loads(z.read(z.namelist()[0]));scan(master,'master')
coverage={}
for kind in ['win','place','wide','quinella','trio']:
 allconfirmed=[r for r in results if r.get('result',{}).get('payouts',{}).get('types',{}).get(kind,{}).get('confirmed')]
 coverage[kind]={'publicResultDocumentsConfirmed':len(allconfirmed),'standardCanonicalRacesConfirmed':sum(bool((r.get('payouts') or {}).get('types',{}).get(kind,{}).get('confirmed')) for r in records)}
saved=json.loads((R/'maintenance/prediction-research/20261228-learned-ticket-odds/saved-win-odds.json').read_text());by={r['raceId']:r for r in records};matched=[];holds=[]
for o in saved:
 r=by.get(o['race_id']);h=next((h for h in r['runners'] if h['num']==o['num'] and h['name']==o['name'] and h['finish']==o['finish'] and h['score'] is not None),None) if r else None
 if h and o['date']==r['date'] and urllib.parse.unquote(r['raceId']).split('_')[-2]==o['venue']:matched.append(dict(o,engine=r['engine']))
 else:holds.append({'raceId':o['race_id'],'num':o['num'],'reason':'No identical scored horse in canonical standard records'})
engine='shared-six-race-level-v3';quoted=[o for o in matched if o['engine']==engine];groups=collections.defaultdict(list)
for o in quoted:groups[o['race_id']].append(o)
betas=np.asarray(json.loads((R/'maintenance/prediction-research/20261228-risk-kelly/bootstrap-coefficients.json').read_text())['race']['coefficients']);runs=[]
for trial_engine in ['shared-six-race-level-v3','shared-six-v2']:
 groups=collections.defaultdict(list)
 for o in matched:
  if o['engine']==trial_engine:groups[o['race_id']].append(o)
 if trial_engine=='shared-six-v2':
  ensemble=risk['bootstrap_coefficients'](records,trial_engine,repetitions=200)
  save('v2-bootstrap.json',ensemble);betas=np.asarray(ensemble['coefficients'])
 quoted=[o for o in matched if o['engine']==trial_engine]
 for gate in ['mean','lower10']:
  for fraction in [1,.5,.25]:
   balance=50000.;peak=balance;maxdd=0.;ledger=[]
   for rid,odds in sorted(groups.items(),key=lambda kv:(by[kv[0]]['date'],kv[0])):
    r=by[rid];X=risk['F']['design'](r['runners']);z=betas@X.T;w=np.exp(z-z.max(axis=1,keepdims=True));prob=w/w.sum(axis=1,keepdims=True);q=prob.mean(axis=0);idx={h['num']:i for i,h in enumerate(r['runners'])};selected=[]
    for o in odds:
     g=risk['gate'](prob[:,idx[o['num']]],o['winOdds'])
     if (g['meanExpectedReturnPercent']>100 if gate=='mean' else g['accepted']):selected.append((o,g))
    if not selected:continue
    payout=(r.get('payouts') or {}).get('types',{}).get('win',{})
    if not payout.get('confirmed'):raise RuntimeError('Cannot settle without confirmed win payouts')
    H=np.zeros((len(q),len(selected)))
    for j,(o,g) in enumerate(selected):H[idx[o['num']],j]=1
    allocation=risk['allocate_joint'](H,q,[o['winOdds'] for o,g in selected],balance,1000,fraction)
    stakes=allocation['stakes'];paid=sum(stake*sum(p['yen']/100 for p in payout['payouts'] if p['numbers']==[o['num']]) for stake,(o,g) in zip(stakes,selected));spent=sum(stakes);before=balance;balance+=paid-spent;peak=max(peak,balance);maxdd=max(maxdd,peak-balance)
    ledger.append({'raceId':rid,'date':r['date'],'bankrollBefore':before,'tickets':[{'num':o['num'],'name':o['name'],'odds':o['winOdds'],'stake':stake,**g} for stake,(o,g) in zip(stakes,selected)],'spent':spent,'paid':paid,'bankrollAfter':balance})
   spent=sum(x['spent'] for x in ledger);paid=sum(x['paid'] for x in ledger);runs.append({'engine':trial_engine,'gate':gate,'fraction':fraction,'initialBankroll':50000,'raceCap':1000,'quotedStarts':len(quoted),'quotedRaces':len(groups),'purchaseRaces':sum(x['spent']>0 for x in ledger),'spent':spent,'paid':paid,'roiPercent':paid/spent*100 if spent else None,'finalBankroll':balance,'maxDrawdownYen':maxdd,'ledger':ledger})
# Broad settlement comparators use predeclared fixed tickets, never payout-based selection.
baselines=[]
for eng in sorted({r['engine'] for r in records}):
 for kind in ['win','place','wide','quinella']:
  rows=[]
  for r in records:
   if r['engine']!=eng:continue
   hs=sorted(r['horses'],key=lambda h:(-h['score'],h['num']));n=1 if kind in ['win','place'] else 2
   if len(hs)<n:continue
   if len(hs)>n and abs(hs[n-1]['score']-hs[n]['score'])<1e-8:continue
   payout=(r.get('payouts') or {}).get('types',{}).get(kind,{})
   if not payout.get('confirmed'):continue
   nums=sorted(h['num'] for h in hs[:n]);paid=sum(p['yen'] for p in payout['payouts'] if sorted(p['numbers'])==nums);rows.append({'raceId':r['raceId'],'numbers':nums,'spent':100,'paid':paid})
  spent=100*len(rows);paid=sum(x['paid'] for x in rows);baselines.append({'engine':eng,'type':kind,'races':len(rows),'spent':spent,'paid':paid,'roiPercent':100*paid/spent if spent else None,'ledger':rows})
audit={'publicDocuments':dict(docs),'publicAndMasterOddsFields':dict(fields),'confirmedPayoutCoverage':coverage,'standardCanonicalRaces':len(records),'engines':dict(collections.Counter(r['engine'] for r in records)),'savedOddsStarts':len(saved),'canonicalMatchedOddsStarts':len(matched),'currentEngineQuotedStarts':sum(o['engine']==engine for o in matched),'currentEngineQuotedRaces':len({o['race_id'] for o in matched if o['engine']==engine}),'fullFieldOddsRaces':sum({o['num'] for o in matched if o['race_id']==rid}=={h['num'] for h in by[rid]['runners']} for rid in {o['race_id'] for o in matched}),'oddsTiming':'post-race historical; pre-off timestamp not available','dbReads':0,'dbWrites':0,'profitValidated':False}
save('coverage.json',audit);save('matched-odds.json',matched);save('holds.json',holds);save('kelly-comparison.json',runs);save('fixed-ticket-comparators.json',baselines);save('source-provenance.json',{'manifest':manifest['generation'],'sources':sources,'masterSha256':hashlib.sha256((R/'keiba-data.json.zip').read_bytes()).hexdigest(),'codeAndOddsHashes':{str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [R/'scripts/risk-adjusted-kelly.py',R/'scripts/update-ticket-calibration.py',R/'scripts/fit-race-competition.py',R/'maintenance/prediction-research/20261228-learned-ticket-odds/saved-win-odds.json']},'bootstrapSha256':hashlib.sha256((R/'maintenance/prediction-research/20261228-risk-kelly/bootstrap-coefficients.json').read_bytes()).hexdigest()});print(json.dumps(audit,ensure_ascii=False,indent=2));print(json.dumps([{k:v for k,v in x.items() if k!='ledger'} for x in runs],ensure_ascii=False,indent=2))
