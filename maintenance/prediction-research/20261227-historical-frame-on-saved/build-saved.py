"""Read immutable public predictions/results/cards; retain scores and original favorite."""
import pathlib,json,hashlib,zipfile,gzip,re,collections,datetime
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2]
def load(p):return json.loads(pathlib.Path(p).read_text())
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def save(n,x):(P/n).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def date(s):return ''.join(re.findall(r'\d+',str(s or '')))[:8] if not '/' in str(s) else datetime.datetime.strptime(str(s),'%Y/%m/%d').strftime('%Y%m%d')
def frame(n,h):
 if n<=8:return h
 if n<=16:
  a=16-n;return h if h<=a else a+(h-a+1)//2
 a=24-n;return (h+1)//2 if h<=2*a else a+(h-2*a+2)//3
manifest=load(R/'prediction-data/manifest.json');sets={};inputs=[]
for f in manifest['files']:
 if f['collection'] not in ['predictions','raceResults','raceDays']:continue
 p=R/'prediction-data'/f['path'];assert sha(p)==f['sha256'];inputs.append({'path':str(p.relative_to(R)),'sha256':sha(p)});sets.setdefault(f['collection'],[]).extend(load(p)['documents'])
z=zipfile.ZipFile(R/'keiba-data.json.zip');master=json.loads(z.read(z.namelist()[0]));days={x.get('id',x.get('_docId')):x for x in sets['raceDays']}
for d in master['raceDays']:
 if d['id'] not in days or master['exportedAt']>=manifest['exportedAt']:days[d['id']]=d
cards={};card_conflicts=set()
for d in days.values():
 for v in d.get('venues',[]):
  for r in v.get('races',[]):
   rid=r.get('raceId')
   if not rid:continue
   x={'date':date(d['date']),'venue':v['name'],**r}
   if rid in cards and cards[rid]!=x:card_conflicts.add(rid)
   else:cards[rid]=x
pred={x['_docId']:x for x in sets['predictions']};results={x['raceId']:x for x in sets['raceResults']};snaps=load(R/'maintenance/prediction-research/20261227-small-sample/saved-snapshots.json')
rows=[];races=[];held=[];frame_audit=[]
classes={'un':'未勝利','new':'新馬','1s':'1勝クラス','2s':'2勝クラス','3s':'3勝クラス','op':'オープン','g1':'G1','g2':'G2','g3':'G3','l':'オープン'}
for s in snaps:
 rid=s['raceId'];p=pred[s['predictionId']];c=cards.get(rid);actual=results.get(rid,{}).get('result',{});notes=[]
 if not c or rid in card_conflicts:held.append({'raceId':rid,'reason':'card-conflict-or-missing'});continue
 n=len(c['horses']);by_num={int(h['num']):h for h in c['horses']};nums=set(range(1,n+1));outcomes=actual.get('horses',[]);by_actual={int(h['num']):h for h in outcomes}
 if set(by_num)!=nums or set(by_actual)!=nums or len(outcomes)!=n or len(by_num)!=n:notes.append('incomplete-field')
 if not s['complete'] or not any(x.get('finish')==1 for x in outcomes):notes.append('incomplete-outcome')
 ref=p.get('raceRef',{});snapshot=p.get('raceSnapshot',{});track=c.get('track','');surface='ダート' if re.search('ダート|ダ',track) else '芝' if '芝' in track else None;dist=re.search(r'\d{3,4}',track);dist=int(dist[0]) if dist else None
 if date(ref.get('date') or snapshot.get('date'))!=c['date'] or s['date']!=c['date'] or ref.get('venue')!=c['venue'] or ref.get('distance')!=dist or ref.get('surface')!=surface:notes.append('context-mismatch')
 if not surface or not dist or dist>3600 or c['date']<'20260101':notes.append('unsupported-context')
 if by_actual.get(s['top'],{}).get('status') in ['取消','除外']:notes.append('favorite-nonstarter')
 if set(int(h['num']) for h in p['horses'])!=nums:notes.append('prediction-field-mismatch')
 for h in p['horses']:
  num=int(h['num']);expected=frame(n,num);ch=by_num.get(num,{})
  if h['name']!=ch.get('name'):notes.append('horse-name-mismatch')
  match=h.get('frame')==expected and ch.get('frame')==expected
  frame_audit.append({'raceId':rid,'num':num,'savedFrame':h.get('frame'),'cardFrame':ch.get('frame'),'expectedFrame':expected,'match':match})
  if not match:notes.append('frame-mismatch')
 if notes:held.append({'raceId':rid,'predictionId':s['predictionId'],'date':c['date'],'reasons':sorted(set(notes))});continue
 rr=[]
 going=p.get('targetGoing') or c.get('trackCondition') or next((x for x in ['不良','稍重','重','良'] if x in track),'不明')
 for h in p['horses']:
  num=int(h['num']);a=by_actual[num];score=h.get('score')
  if a.get('status') in ['取消','除外'] or not isinstance(score,(int,float)):continue
  finish=a.get('finish');win=int(finish==1);top3=int(isinstance(finish,int) and 1<=finish<=3)
  def payout(kind):
   t=actual.get('payouts',{}).get('types',{}).get(kind,{})
   if t.get('confirmed') is not True:return None
   return next((x['yen'] for x in t.get('payouts',[]) if x.get('numbers')==[num]),0)
  row={'race_id':rid,'prediction_id':s['predictionId'],'date':c['date'],'venue':c['venue'],'race_name':c['name'],'race_number':c['r'],'surface':surface,'distance':dist,'going':going,'race_class':classes.get(str(c.get('grade')).lower(),c.get('grade') or '不明'),'course_era':'京都改修後' if c['venue']=='京都' else '対象期間内','field_size':sum(x.get('status') not in ['取消','除外'] for x in outcomes),'declared_field':n,'num':num,'name':h['name'],'bracket':h['frame'],'score':score,'saved_rank':h.get('rank') or 999,'saved_top':num==s['top'],'finish':finish,'status':a.get('status',''),'win':win,'top3':top3,'win_payout':payout('win'),'place_payout':payout('place'),'created_at':p['createdAt'],'timing':s['timing'],'engine_version':p.get('engineVersion')};rr.append(row)
 if not rr or not any(x['saved_top'] for x in rr):held.append({'raceId':rid,'reason':'favorite-not-scored'});continue
 first=sorted(rr,key=lambda x:(-x['score'],x['saved_rank'],x['num']))[0];assert first['saved_top'],rid
 rows+=rr;races.append({'raceId':rid,'predictionId':s['predictionId'],'date':c['date'],'venue':c['venue'],'timing':s['timing'],'scored':len(rr),'field':rr[0]['field_size'],'sourceScoreUnchanged':True})
# Reuse saved official identity audits as a coverage note, without making up evidence for other races.
audit=json.loads(gzip.decompress((R/'maintenance/prediction-research/20261227-small-sample/dataset.json.gz').read_bytes()))['dateIdentityAudit'];am={x['raceId']:x for x in audit}
for r in races:
 x=am.get(r['raceId']);r['savedOfficialProfiles']=x['profiles'] if x else None;r['savedOfficialSupportedProfiles']=x['supported'] if x else None
save('saved-runners.json',rows);save('saved-races.json',races);save('held-races.json',held);save('frame-audit.json',frame_audit)
inputs+=[{'path':'prediction-data/manifest.json','sha256':sha(R/'prediction-data/manifest.json')},{'path':'keiba-data.json.zip','sha256':sha(R/'keiba-data.json.zip')},{'path':'maintenance/prediction-research/20261227-small-sample/saved-snapshots.json','sha256':sha(R/'maintenance/prediction-research/20261227-small-sample/saved-snapshots.json')},{'path':'maintenance/prediction-research/20261227-jra-history-source/normalized-runners.csv.gz','sha256':sha(R/'maintenance/prediction-research/20261227-jra-history-source/normalized-runners.csv.gz')}]
save('input-provenance.json',{'manifestExportedAt':manifest['exportedAt'],'inputFiles':inputs,'snapshots':len(snaps),'eligibleRaces':len(races),'scoredRunners':len(rows),'heldRaces':len(held),'dates':sorted(set(r['date'] for r in races)),'timings':dict(collections.Counter(r['timing'] for r in races)),'eligibleByVenue':dict(collections.Counter(r['venue'] for r in races)),'dbReads':0,'dbWrites':0,'productionChanges':0});print(json.dumps({'snapshots':len(snaps),'races':len(races),'runners':len(rows),'holds':held,'venues':dict(collections.Counter(r['venue'] for r in races))},ensure_ascii=False))
