from pathlib import Path
import json,gzip,re,urllib.request,urllib.error,hashlib,datetime
P=Path(__file__).resolve().parent;R=P.parents[3];assert not (P/'result-sources.json').exists(),'Use archived responses or a new run';requests=json.loads((P/'requests.json').read_text());assert not any(r.get('status') in [403,429] for r in requests);targets=[]
for i,rowIndex in [(1,-1),(2,-1),(3,-1)]:
 d=json.loads((P/f'horse-{i}.json').read_text());row=d['rows'][rowIndex];url='https://sports.yahoo.co.jp'+row[1]['links'][0];rid=url.rsplit('/',1)[-1];reused=None
 for f in sorted((R/'maintenance/historical-review-links/daily-maintenance').glob('*/requests.json')):
  if f.parent==P:continue
  try:rs=json.loads(f.read_text())
  except:continue
  if not isinstance(rs,list):continue
  for r in rs:
   u=r.get('url','')
   if not re.fullmatch(r'https://sports.yahoo.co.jp/keiba/race/(?:index|result)/'+re.escape(rid),u) or r.get('status')!=200:continue
   src=f.parent/r.get('file','')
   if not src.is_file():continue
   b=gzip.decompress(src.read_bytes()) if src.suffix=='.gz' else src.read_bytes()
   if r.get('sha256') and hashlib.sha256(b).hexdigest()!=r['sha256']:continue
   if '結果 - スポーツナビ' not in b.decode('utf8',errors='strict'):continue
   reused={'sourceFile':str(src.relative_to(R)),'sourceRequestRecord':str(f.relative_to(R)),'url':u,'sha256':hashlib.sha256(b).hexdigest()};break
  if reused:break
 record={'source':'sportsnavi','horseName':d['horseName'],'url':url,'historyFile':f'horse-{i}.json','historyRow':row,'observedAt':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 if reused:record.update(reused=reused,status=200,file=reused['sourceFile']);targets.append(record);print(d['horseName'],'reuse',reused['sourceFile'],flush=True);continue
 try:
  with urllib.request.urlopen(url,timeout=30) as q:b=q.read();record.update(status=q.status,finalUrl=q.geturl())
 except urllib.error.HTTPError as e:b=e.read();record.update(status=e.code,error=str(e))
 except Exception as e:record.update(status='transport-error',error=str(e));requests.append(record);targets.append(record);break
 file=f'result-{i}.html.gz'
 with gzip.GzipFile(str(P/file),'wb',mtime=0) as f:f.write(b)
 record.update(file=file,sha256=hashlib.sha256(b).hexdigest(),fetchedAt=record['observedAt']);requests.append(record);targets.append(record);(P/'requests.json').write_text(json.dumps(requests,ensure_ascii=False,indent=2)+'\n');print(d['horseName'],record['status'],url,flush=True)
 if record['status'] in [403,429]:break
 if record['status']!=200:break
(P/'requests.json').write_text(json.dumps(requests,ensure_ascii=False,indent=2)+'\n');(P/'result-sources.json').write_text(json.dumps(targets,ensure_ascii=False,indent=2)+'\n')
