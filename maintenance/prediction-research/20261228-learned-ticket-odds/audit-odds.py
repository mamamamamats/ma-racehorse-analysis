"""Reuse saved Sportsnavi final odds; never reconstruct losers' odds from winners' payouts."""
import pathlib,json,gzip,hashlib,re,datetime,collections
import pandas as pd
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];B=R/'maintenance/historical-review-links/daily-maintenance';D=pd.read_csv(R/'maintenance/prediction-research/20261227-combined-all-results/all-horse-trials.csv.gz');sha=lambda x:hashlib.sha256(x).hexdigest();records=[];held=[];sources=[]
for p in sorted(B.glob('*/horse-*.json')):
 try:d=json.loads(p.read_text())
 except:continue
 if not isinstance(d,dict) or d.get('source')!='sportsnavi' or not d.get('rows'):continue
 rawfile=p.with_name(p.stem+'.html.gz')
 if not rawfile.exists():held.append({'file':str(p.relative_to(R)),'reason':'raw-response-missing'});continue
 raw=gzip.decompress(rawfile.read_bytes());html=raw.decode('utf8',errors='strict');title=re.search(r'<title[^>]*>(.*?)</title>',html,re.S)[1];assert title=='競馬 - '+d['horseName']+' データベース - スポーツナビ'
 headers=[x['text'] for x in d['headers']]
 if '人気(オッズ)' not in headers:continue
 k=headers.index('人気(オッズ)');reqfile=p.parent/'requests.json';requests=json.loads(reqfile.read_text()) if reqfile.exists() else [];request=next((x for x in requests if x.get('horseName')==d['horseName']),{});assert not request.get('sha256') or sha(raw)==request['sha256'],'saved raw-response hash mismatch'
 sources.append({'file':str(rawfile.relative_to(R)),'sha256Uncompressed':sha(raw),'horseName':d['horseName'],'url':request.get('url'),'fetchedAt':request.get('fetchedAt') or request.get('retrievedAt'),'oddsTiming':'historical-result-profile-final-or-result-time-not-pre-race'})
 for row in d['rows']:
  o=re.fullmatch(r'(\d+)\(([0-9.]+)\)',row[k]['text']);course=re.search(r'(札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉) (芝|ダ)(\d+)m',row[1]['text'])
  if not o or not course or not row[2]['text'].isdigit():continue
  date=datetime.datetime.strptime(row[0]['text'],'%Y/%m/%d').strftime('%Y%m%d');venue,surf,dist=course.groups();match=D[(D.name==d['horseName'])&(D.date.astype(str)==date)&(D.venue==venue)&(D.surface==('芝' if surf=='芝' else 'ダート'))&(D.distance==int(dist))]
  # CSV uses either ダ or ダート depending on normalized source. Normalize explicitly.
  if match.empty:match=D[(D.name==d['horseName'])&(D.date.astype(str)==date)&(D.venue==venue)&(D.surface.map(lambda s:'ダ' if s in ['ダ','ダート'] else s)==surf)&(D.distance==int(dist))]
  if len(match)!=1:continue
  q=match.iloc[0]
  if pd.isna(q.finish) or int(q.finish)!=int(row[2]['text']):held.append({'horseName':d['horseName'],'date':date,'race_id':q.race_id,'reason':'finish-conflict','profileFinish':row[2]['text'],'appFinish':None if pd.isna(q.finish) else int(q.finish)});continue
  records.append({'race_id':q.race_id,'num':int(q.num),'name':q['name'],'date':date,'venue':venue,'surface':surf,'distance':int(dist),'finish':int(q.finish),'winOdds':float(o[2]),'popularity':int(o[1]),'source':'sportsnavi','file':str(rawfile.relative_to(R)),'rowDate':row[0]['text'],'raceLink':row[1]['links'],'rawOddsCell':row[k]['text'],'oddsTiming':'post-race-historical','rawSha256':sha(raw)})
unique=[]
for key,rows in __import__('itertools').groupby(sorted(records,key=lambda x:(x['race_id'],x['num'])),key=lambda x:(x['race_id'],x['num'])):
 rows=list(rows)
 if len({r['winOdds'] for r in rows})>1:held.append({'race_id':key[0],'num':key[1],'reason':'conflicting-saved-odds','records':rows});continue
 unique.append(rows[-1])
manifest=json.loads((R/'prediction-data/manifest.json').read_text());keys=collections.Counter()
def scan(x,collection):
 if isinstance(x,dict):
  for k,v in x.items():
   if any(s in k.lower() for s in ['odds','オッズ','人気']):keys[collection+':'+k]+=1
   scan(v,collection)
 elif isinstance(x,list):
  for v in x:scan(v,collection)
for f in manifest['files']:scan(json.loads((R/'prediction-data'/f['path']).read_text()),f['collection'])
for n,x in [('saved-win-odds.json',unique),('odds-source-manifest.json',sources),('odds-holds.json',held),('odds-audit.json',{'publicJsonOddsFields':dict(keys),'savedProfilesExamined':len(sources),'matchedHorseRaceOdds':len(unique),'matchedRaces':len({x['race_id'] for x in unique}),'fullRaceOddsCoverage':False,'preRaceOddsAvailable':False,'winnerPayoutsNotUsedAsLoserOdds':True,'newExternalFetches':0,'dbReads':0,'dbWrites':0})]:(P/n).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
print(json.loads((P/'odds-audit.json').read_text()))
