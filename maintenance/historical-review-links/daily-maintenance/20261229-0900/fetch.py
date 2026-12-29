"""Small sequential Sportsnavi GETs; stop same-site requests at first refusal."""
import pathlib,json,urllib.request,urllib.error,gzip,hashlib,datetime,re,runpy,zipfile
P=pathlib.Path(__file__).resolve().parent;R=P.parents[3];q=json.loads((R/'maintenance/historical-review-links/daily-maintenance/20261228-1500/next-horses.json').read_text());names=['モルニケ','ラヴノー','ルグランヴァン'];selected=[x for x in q if x['horseName'] in names];assert len(selected)==3
Tables=runpy.run_path(str(R/'maintenance/historical-review-links/daily-maintenance/20261220-sportsnavi-start/extract-history.py'))['Tables'];requests=[]
for idx,item in enumerate(selected,1):
 name=item['horseName'];url=item['url'];assert name!='メトロポリターナ';assert not any(isinstance((cached:=json.loads(f.read_text())),dict) and cached.get('horseName')==name for f in (R/'maintenance/historical-review-links/daily-maintenance').glob('*/horse-*.json') if f.is_file());source=R/item['discoveredFrom'];raw=gzip.decompress(source.read_bytes()).decode('utf8',errors='strict');assert url.replace('https://sports.yahoo.co.jp','') in raw
 # No UA override, proxy switching, HEAD probing or automatic retries.
 record={**item,'source':'sportsnavi','fetchedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'discoveryFileSha256':hashlib.sha256(source.read_bytes()).hexdigest()}
 try:
  with urllib.request.urlopen(url,timeout=30) as r:b=r.read();record.update(status=r.status,finalUrl=r.geturl(),contentType=r.headers.get('content-type'))
 except urllib.error.HTTPError as e:b=e.read();record.update(status=e.code,error=str(e))
 except Exception as e:record.update(status='transport-error',error=str(e));requests.append(record);break
 file=f'horse-{idx}.html.gz'
 with gzip.GzipFile(str(P/file),'wb',mtime=0) as f:f.write(b)
 record.update(file=file,sha256=hashlib.sha256(b).hexdigest());requests.append(record);(P/'requests.json').write_text(json.dumps(requests,ensure_ascii=False,indent=2)+'\n')
 if record['status'] in [403,429]:break
 if record['status']!=200:break
 html=b.decode('utf8',errors='strict');title=re.search(r'<title[^>]*>(.*?)</title>',html,re.S)[1];assert title=='競馬 - '+name+' データベース - スポーツナビ';p=Tables();p.feed(html);tt=[t for t in p.tables if t and [c['text'] for c in t[0]][:3]==['日付','レース','着順']];assert len(tt)==1;table=tt[0];assert all(len(row)==len(table[0]) for row in table)
 d={'source':'sportsnavi','horseName':name,'title':title,'complete':False,'status':'raw-extracted-requires-coverage-and-result-check','headers':table[0],'rows':table[1:],'rowCount':len(table)-1};(P/f'horse-{idx}.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');print(name,record['status'],len(table)-1,flush=True)
(P/'requests.json').write_text(json.dumps(requests,ensure_ascii=False,indent=2)+'\n')
