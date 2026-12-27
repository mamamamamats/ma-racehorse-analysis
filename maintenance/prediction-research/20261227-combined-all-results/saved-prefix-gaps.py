"""Verify adjacent previous starts inside cached Sportsnavi history tables.
Does not certify lifetime history completeness or prepare DB review links.
"""
import pathlib,json,gzip,hashlib,re,runpy,datetime,collections
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];Tables=runpy.run_path(str(R/'maintenance/historical-review-links/daily-maintenance/20261220-sportsnavi-start/extract-history.py'))['Tables'];rows=json.loads(gzip.decompress((P/'rows.json.gz').read_bytes()));targets=collections.defaultdict(list)
for x in rows:targets[x['name']].append(x)
root=R/'maintenance/historical-review-links/daily-maintenance';candidates=[];holds=[];inputs={}
def date(s):
 try:return datetime.datetime.strptime(s,'%Y/%m/%d').strftime('%Y%m%d')
 except:return None
def race(row):
 if len(row)!=9:return None
 d=date(row[0]['text']);c=row[1]['text'];v=re.search('札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉',c);m=re.search(r'(芝|ダート|ダ)\s*(\d{3,4})m',c);u=[x for x in row[1]['links'] if re.fullmatch(r'/keiba/race/index/\d{10}',x)]
 if not d or not v or not m or len(u)!=1:return None
 status=row[2]['text'];finish=int(status) if re.fullmatch(r'\d+',status) else None
 try:num=int(row[3]['text'])
 except:return None
 return {'date':d,'venue':v[0],'surface':'芝' if m[1]=='芝' else 'ダート','distance':int(m[2]),'finish':finish,'status':status,'num':num,'url':'https://sports.yahoo.co.jp'+u[0]}
files=list(root.glob('*/horse-*.json'))+list(root.glob('*/history.json'))
for f in files:
 try:h=json.loads(f.read_text())
 except:continue
 if not isinstance(h,dict):continue
 name=h.get('horseName')
 if h.get('source')!='sportsnavi' or name not in targets:continue
 reqfile=f.parent/'requests.json'
 if not reqfile.exists():continue
 reqs=json.loads(reqfile.read_text());reqs=reqs if isinstance(reqs,list) else [reqs];req=next((q for q in reqs if q.get('horseName')==name and q.get('status')==200 and q.get('file') and q.get('sha256') and q.get('fetchedAt') and q.get('url','').startswith('https://sports.yahoo.co.jp/keiba/directory/horse/')),None)
 if not req:continue
 try:
  rawfile=f.parent/req['file'];raw=gzip.decompress(rawfile.read_bytes());assert hashlib.sha256(raw).hexdigest()==req['sha256'];html=raw.decode('utf8',errors='strict');assert re.search(r'<title[^>]*>(.*?)</title>',html,re.S)[1]=='競馬 - '+name+' データベース - スポーツナビ';p=Tables();p.feed(html);tt=[t for t in p.tables if t and [x['text'] for x in t[0]][:3]==['日付','レース','着順']];assert len(tt)==1 and tt[0][1:]==h['rows'] and len(tt[0][0])==9
 except Exception as e:holds.append({'file':str(f.relative_to(R)),'reason':'raw-equality-or-identity-validation-failed','error':str(e)});continue
 parsed=[race(r) for r in h['rows']];ds=[x['date'] for x in parsed if x];
 if ds!=sorted(ds,reverse=True):holds.append({'file':str(f.relative_to(R)),'reason':'history-not-descending'});continue
 inputs[str(f.relative_to(R))]=hashlib.sha256(f.read_bytes()).hexdigest();inputs[str(rawfile.relative_to(R))]=hashlib.sha256(rawfile.read_bytes()).hexdigest();inputs[str(reqfile.relative_to(R))]=hashlib.sha256(reqfile.read_bytes()).hexdigest()
 for target in targets[name]:
  matches=[i for i,x in enumerate(parsed) if x and x['date']==target['date'] and x['venue']==target['venue'] and x['surface']==target['surface'] and x['distance']==target['distance'] and x['num']==target['num'] and x['finish']==target['finish']]
  if len(matches)!=1:continue
  idx=matches[0];prior=None;skipped=[]
  for j in range(idx+1,len(parsed)):
   x=parsed[j];text=' '.join(c['text'] for c in h['rows'][j])
   if x and any(t in x['status'] for t in ['取消','除外']):skipped.append({'row':j,'kind':'nonstarter'});continue
   if not x and any(t in text for t in ['転入','転出','転厩','登録抹消']):skipped.append({'row':j,'kind':'non-race-transfer'});continue
   if not x or x['finish'] is None and not any(t in x['status'] for t in ['中止','失格']):break
   if x['date']>=target['date']:break
   prior=x;break
  if prior:
   gap=(datetime.datetime.strptime(target['date'],'%Y%m%d')-datetime.datetime.strptime(prior['date'],'%Y%m%d')).days
   candidates.append({'race_id':target['race_id'],'num':target['num'],'name':name,'previous_date':prior['date'],'gap_days':gap,'source':'sportsnavi-adjacent-cached-rows','horseUrl':req['url'],'fetchedAt':req['fetchedAt'],'rawSha256':req['sha256'],'rawFile':str(rawfile.relative_to(R)),'parsedFile':str(f.relative_to(R)),'targetRow':idx,'previousRow':j,'skippedRows':skipped,'target':parsed[idx],'previous':prior,'lifetimeHistoryComplete':False,'qualification':'Unique target date/course/horse-number/finish; immediate preceding starter inside the same unfiltered fetched table, not across a page boundary.'})
by=collections.defaultdict(list)
for c in candidates:by[(c['race_id'],c['num'])].append(c)
accepted=[]
for key,cc in by.items():
 values=set((c['previous_date'],c['gap_days']) for c in cc)
 if len(values)!=1:holds.append({'race_id':key[0],'num':key[1],'reason':'cached-history-conflicting-adjacent-start','variants':list(values)});continue
 accepted.append(sorted(cc,key=lambda x:x['fetchedAt'],reverse=True)[0])
(P/'sportsnavi-adjacent-gaps.json').write_text(json.dumps(accepted,ensure_ascii=False,indent=2)+'\n');(P/'sportsnavi-gap-holds.json').write_text(json.dumps(holds,ensure_ascii=False,indent=2)+'\n');(P/'sportsnavi-gap-inputs.json').write_text(json.dumps([{'path':k,'sha256':v} for k,v in inputs.items()],ensure_ascii=False,indent=2)+'\n')
added=conflicts=0
for r in rows:
 a=next((x for x in accepted if x['race_id']==r['race_id'] and x['num']==r['num']),None)
 if not a:continue
 if r['rest_known'] and r['previous_date']!=a['previous_date']:
  r['rest_known']=False;r['previous_date']=None;r['gap_days']=None;r['rest_proof']={'known':False,'reason':'official-vs-sportsnavi-previous-start-conflict','sportsnavi':a};conflicts+=1
 elif not r['rest_known']:
  r['rest_known']=True;r['previous_date']=a['previous_date'];r['gap_days']=a['gap_days'];r['rest_proof']=a;added+=1

with gzip.GzipFile(str(P/'rows-with-rest.json.gz'),'wb',mtime=0) as f:f.write((json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode())
(P/'rest-coverage.json').write_text(json.dumps({'rows':len(rows),'officialKnown':sum(r['rest_known'] and r['rest_proof'].get('officialUrl') is not None for r in rows),'sportsnaviAdjacentAccepted':len(accepted),'sportsnaviAddedRows':added,'crossSourceConflicts':conflicts,'knownRows':sum(r['rest_known'] for r in rows),'knownCurrentV3':sum(r['rest_known'] and r['is_level_engine'] for r in rows),'knownLatestWeekend':sum(r['rest_known'] and r['date']>='20261226' for r in rows),'noNewHTTP':True,'dbReads':0,'dbWrites':0},ensure_ascii=False,indent=2)+'\n');print((P/'rest-coverage.json').read_text())
