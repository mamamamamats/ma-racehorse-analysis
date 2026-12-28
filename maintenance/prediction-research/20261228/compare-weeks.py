"""Offline paired population comparison; preserve old artifacts unchanged."""
import json,csv,collections,hashlib,sys,platform,gzip
from pathlib import Path
P=Path(__file__).parent;old=P.parent/'20261221'
load=lambda p:json.loads(p.read_text() if p.exists() else gzip.decompress(Path(str(p)+'.gz').read_bytes()))
save=lambda p,d:p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
a,b=load(old/'dataset.json'),load(P/'dataset.json');ra,rb=load(old/'results.json'),load(P/'results.json')
oldids={x['raceId'] for x in a['targets']};newids={x['raceId'] for x in b['targets']};newtargets={x['raceId']:x for x in b['targets']}
def csvrows(p):
 with p.open() as f:return list(csv.DictReader(f))
ca,cb=csvrows(old/'out-of-time-predictions.csv'),csvrows(P/'out-of-time-predictions.csv')
def tops(rows,col):
 d={}
 for x in rows:
  if x['race_id'] not in d or (float(x[col]),-int(x['num']))>(float(d[x['race_id']][col]),-int(d[x['race_id']]['num'])):d[x['race_id']]=x
 return d
common=set(x['race_id'] for x in ca)&set(x['race_id'] for x in cb);actual_a={(x['race_id'],x['num']):(x['finish'],x['y'],x['win']) for x in ca};actual_b={(x['race_id'],x['num']):(x['finish'],x['y'],x['win']) for x in cb};conflict={k[0] for k,v in actual_a.items() if k in actual_b and actual_b[k]!=v};stable=common-conflict
# Restrict same definitions to equal underlying outcome rows; horse rating coverage may still change.
def metric(rows,col,ids):
 t={k:v for k,v in tops(rows,col).items() if k in ids};vals=list(t.values());n=len(vals);d={'races':n,'wins':sum(int(x['win']) for x in vals),'places':sum(int(x['y']) for x in vals)};d['placeRate']=d['places']/n if n else None
 for k in ['win','place']:
  ps=[float(x[k+'_payout']) for x in vals if x[k+'_payout']!=''];d[k+'ROI']={'races':len(ps),'percent':sum(ps)/len(ps) if ps else None}
 return d
paired={}
for name in ['score','previous_spec_lr','weight_bonus_half','extended_lr']:
 x,y=metric(ca,name,stable),metric(cb,name,stable);paired[name]={'previousVersion':x,'currentVersionSameRaces':y,'placeRateDifferencePP':100*(y['placeRate']-x['placeRate']),'interpretation':'same race outcomes; features corrected and rolling models retrained, not a clean causal model-improvement estimate'}
saved=load(P/'saved-snapshots.json')
def savedmetric(start,end):
 rows=[x for x in saved if start<=x['date']<=end and x['complete'] and x['place'] is not None];n=len(rows);d={'races':n,'wins':sum(x['win'] for x in rows),'places':sum(x['place'] for x in rows),'timing':dict(collections.Counter(x['timing'] for x in rows))};d['placeRate']=d['places']/n if n else None
 for key in ['win','place']:
  ps=[x[key+'_payout'] for x in rows if x[key+'_payout'] is not None];d[key+'ROI']={'races':len(ps),'percent':sum(ps)/len(ps) if ps else None}
 return d
prior,current=savedmetric('20261219','20261220'),savedmetric('20261226','20261227')
coefdiff={k:{'previousLatest':ra['factorContributions'][k]['latestCoefficient'],'currentLatest':v['latestCoefficient'],'change':v['latestCoefficient']-ra['factorContributions'][k]['latestCoefficient'],'previousRemovedLossPP':ra['factorContributions'][k]['placeRateLossWhenRemovedPP'],'currentRemovedLossPP':v['placeRateLossWhenRemovedPP']} for k,v in rb['factorContributions'].items()}
selected=list(tops(cb,'score').values());pay=sorted([{'raceId':x['race_id'],'date':x['date'],'horse':x['name'],'payout':float(x['place_payout'])} for x in selected if x['place_payout']],key=lambda x:-x['payout']);total=sum(x['payout'] for x in pay)
result={'previousRun':'20261221','currentRun':'20261228','population':{'previousRaces':len(oldids),'currentRaces':len(newids),'addedRaceIds':sorted(newids-oldids),'removedRaceIds':sorted(oldids-newids),'addedByDate':dict(collections.Counter(newtargets[x]['date'] for x in newids-oldids)),'oldTestRaces':ra['testRaces'],'newTestRaces':rb['testRaces'],'commonTestRaces':len(common),'outcomeConflictRaceIds':sorted(conflict),'stableOutcomeCommonTestRaces':len(stable)},'sameRaceComparison':paired,'savedWeekComparison':{'previousWeekendRecompleted':prior,'currentWeekend':current,'placeRateDifferencePP':100*(current['placeRate']-prior['placeRate']),'interpretation':'different weekends; registration pre-off unverified, no causal improvement claim'},'factorCoefficientChanges':coefdiff,'payoutConcentration':{'top5PlaceReturns':pay[:5],'totalPlaceReturns':total,'largestShare':pay[0]['payout']/total if total else None},'productionWeightsChanged':False,'dbReads':0,'dbWrites':0}
save(P/'comparison.json',result)
save(P/'environment.json',{'python':sys.version,'platform':platform.platform(),'libraries':{k:__import__(k).__version__ for k in ['numpy','pandas','sklearn','scipy']}})
save(P/'previous-reference.json',{'previousRun':'20261221','files':[{'path':str(p.relative_to(P.parents[2])),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in [old/'dataset.json',old/'results.json',old/'fitted-models-for-next-week.json',old/'out-of-time-predictions.csv']],'frozenModelsNotRefitted':True})
print(json.dumps(result,ensure_ascii=False))
