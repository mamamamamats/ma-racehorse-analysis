"""Public snapshots only. No DB access, no forecast or scoring mutations."""
import json,pathlib,collections,math,csv,datetime,hashlib,zipfile
P=pathlib.Path;root=P(__file__).resolve().parents[3];out=P(__file__).parent
load=lambda p:json.loads(P(p).read_text())
def save(n,x):(out/n).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
m=load(root/'prediction-data/manifest.json');sets={}
for f in m['files']:
 if f['collection'] not in ['predictions','raceResults','raceDays','raceReviews']:continue
 p=root/'prediction-data'/f['path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==f['sha256'];sets.setdefault(f['collection'],[]).extend(load(p)['documents'])
ps={p['_docId']:p for p in sets['predictions']};res={r['raceId']:r for r in sets['raceResults']};snap=load(out/'saved-snapshots.json') if (out/'saved-snapshots.json').exists() else load(root/'maintenance/prediction-research/20261221/saved-snapshots.json');rows=[];races=[];counter=[];mismatches=[]
for s in snap:
 if not s['complete'] or s['date']<'20261212':continue
 p=ps[s['predictionId']];actual={int(h['num']):h for h in res[s['raceId']]['result']['horses']};capture={int(e['num']):e for e in p.get('weightResearch',{}).get('entries',[])};rr=[]
 for h in p['horses']:
  n=int(h['num']);a=actual.get(n)
  if not a or a.get('status') in ['取消','除外'] or not isinstance(h.get('score'),(float,int)) or not math.isfinite(h['score']):continue
  f=h.get('factors',{});ce=capture.get(n,{});count=h.get('runningStyle',{}).get('total');recent=h.get('recentForm',{}).get('races',[]);score=h['score'];top=n==s['top'];finish=a.get('finish');row={'raceId':s['raceId'],'predictionId':s['predictionId'],'date':s['date'],'venue':p['raceRef']['venue'],'raceNumber':p['raceRef']['r'],'raceName':p['raceRef']['name'],'name':h['name'],'num':n,'finish':finish,'status':a.get('status',''),'top':top,'scoreRank':h.get('scoreRank',h.get('rank')),'selected':h.get('selected'),'score':score,'base':h.get('baseScore'),'bonus':h.get('bonusScore'),'raceLevelBonus':h.get('raceLevelBonus'),'raceLevelCount':h.get('raceLevelCount'),'savedReviewTotal':count,'formCount':ce.get('counts',{}).get('form'),'lapCount':ce.get('counts',{}).get('lap'),'venueCount':ce.get('stats',{}).get('venue',{}).get('count'),'distanceCount':ce.get('stats',{}).get('distance',{}).get('count'),'goingCount':ce.get('stats',{}).get('condition',{}).get('count'),'factors':f,'selectionReason':h.get('selectionReason',''),'recentForm':recent,'createdAt':p['createdAt'],'win':int(finish==1),'place':int(isinstance(finish,int) and 1<=finish<=3)}
  def payout(t):
   x=res[s['raceId']]['result'].get('payouts',{}).get('types',{}).get(t,{})
   if x.get('confirmed')!=True:return None
   return next((v['yen'] for v in x.get('payouts',[]) if v.get('numbers')==[n]),0)
  row['winPayout']=payout('win');row['placePayout']=payout('place');rr.append(row);rows.append(row)
  known={k:v for k,v in f.items() if isinstance(v,(int,float)) and math.isfinite(v) and p['weights'].get(k,0)>0};den=sum(p['weights'][k] for k in known);base=sum(v*p['weights'][k] for k,v in known.items())/den if den else None
  if base is not None and abs(base+(h.get('bonusScore') or 0)+(h.get('raceLevelBonus') or 0)-score)>1e-8:mismatches.append({'raceId':s['raceId'],'num':n})
  # Exploratory shrinkage: effective count caps at3; overall uses total (including F), noted as an upper bound.
  counts={'overall':count,'form':row['formCount'],'lap':row['lapCount'],'venue':row['venueCount'],'distance':row['distanceCount'],'condition':row['goingCount']}
  shrunk={k:3+(v-3)*min(1,max(0,counts[k])/3) if isinstance(counts[k],int) else v for k,v in known.items()}
  row['trialShrinkScore']=(sum(v*p['weights'][k] for k,v in shrunk.items())/den if den else -1e9)+(h.get('bonusScore') or 0)+(h.get('raceLevelBonus') or 0)
 if rr:
  races.append({'raceId':s['raceId'],'date':s['date'],'favorite':next((x['name'] for x in rr if x['top']),None),'createdAt':p['createdAt'],'timing':s['timing']})
  if not any(x['top'] for x in rr):continue # Keep cancelled-favorite races out of all comparative denominators.
  for x in rr:x['trialRaceLevelScore']=x['score']-(x['raceLevelBonus'] or 0)+(x['raceLevelBonus'] or 0)*min(1,(x['raceLevelCount'] or 0)/3)
  for label,pick in [('raceLevelShrinkCount3',max(rr,key=lambda x:(x['trialRaceLevelScore'],-x['num']))),('scoreTop',max(rr,key=lambda x:(x['score'],-x['num']))),('excludeTotal1',max([x for x in rr if x['savedReviewTotal']!=1],key=lambda x:(x['score'],-x['num']),default=None)),('shrinkTo3Prior3',max(rr,key=lambda x:(x['trialShrinkScore'],-x['num'])))]:
   if pick:counter.append({'model':label,**{k:pick[k] for k in ['raceId','date','name','num','finish','win','place','winPayout','placePayout','savedReviewTotal']}})
assert not mismatches

validFavoriteRaces={r['raceId'] for r in races if r['favorite'] is not None}
rows=[x for x in rows if x['raceId'] in validFavoriteRaces]

def metrics(xs):
 n=len(xs);wins=sum(x['win'] for x in xs);places=sum(x['place'] for x in xs);ph=[x for x in xs if x.get('placePayout') is not None];wh=[x for x in xs if x.get('winPayout') is not None]
 def wilson(k):
  if not n:return None
  z=1.96;center=(k/n+z*z/(2*n))/(1+z*z/n);half=z*math.sqrt(k/n*(1-k/n)/n+z*z/(4*n*n))/(1+z*z/n);return [100*(center-half),100*(center+half)]
 return {'n':n,'wins':wins,'places':places,'winPct':100*wins/n if n else None,'placePct':100*places/n if n else None,'placeWilson95':wilson(places),'winRoi':sum(x['winPayout'] for x in wh)/len(wh) if wh else None,'placeRoi':sum(x['placePayout'] for x in ph)/len(ph) if ph else None,'winPayoutCoverage':len(wh),'placePayoutCoverage':len(ph)}
def band(n):return 'unknown' if not isinstance(n,int) else '0' if n==0 else '1' if n==1 else '2' if n==2 else '3-5' if n<=5 else '6+'
report={}
for label,dates in [('latest_available',['20261219','20261220']),('previous',['20261212','20261213'])]:
 xs=[x for x in rows if x['date'] in dates];ts=[x for x in xs if x['top']];report[label]={'dates':dates,'savedFavorite':metrics(ts),'allScored':metrics(xs),'favoriteBySavedReviewTotal':{k:metrics([x for x in ts if band(x['savedReviewTotal'])==k]) for k in ['0','1','2','3-5','6+','unknown']},'allBySavedReviewTotal':{k:metrics([x for x in xs if band(x['savedReviewTotal'])==k]) for k in ['0','1','2','3-5','6+','unknown']},'favoritesByLapCount':{k:metrics([x for x in ts if band(x['lapCount'])==k]) for k in ['0','1','2','3-5','6+','unknown']},'oneReviewHorses':[x for x in xs if x['savedReviewTotal']==1],'oneLapFavorites':[x for x in ts if x['lapCount']==1],'counterfactuals':{model:metrics([x for x in counter if x['date'] in dates and x['model']==model]) for model in ['scoreTop','excludeTotal1','shrinkTo3Prior3','raceLevelShrinkCount3']}}
save('snapshot-horse-ledger.json',rows);save('snapshot-race-ledger.json',races);save('counterfactual-picks.json',counter);save('small-sample-results.json',report);save('validation.json',{'savedScoreReconstructions':len(rows),'savedScoreMismatches':0,'sourceType':'saved prediction factors and counts (not latest horse count)','realTimePreoffVerified':False,'dbReads':0,'dbWrites':0});print(json.dumps({k:{z:v[z] for z in ['savedFavorite','favoriteBySavedReviewTotal','favoritesByLapCount','counterfactuals']} for k,v in report.items()},ensure_ascii=False,indent=2))
