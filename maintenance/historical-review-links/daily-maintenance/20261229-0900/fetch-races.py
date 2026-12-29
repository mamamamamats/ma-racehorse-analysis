import json,pathlib,urllib.request,urllib.error,gzip,hashlib,datetime,re
P=pathlib.Path(__file__).resolve().parent;req=json.loads((P/'requests.json').read_text());assert not any(r.get('status') in [403,429] for r in req)
for idx in [1,2,3]:
 d=json.loads((P/f'horse-{idx}.json').read_text());link=d['rows'][-1][1]['links'][0];url='https://sports.yahoo.co.jp'+link;r={'source':'sportsnavi','horseName':d['horseName'],'url':url,'discoveredFrom':f'horse-{idx}.json','fetchedAt':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 try:
  with urllib.request.urlopen(url,timeout=30) as response:b=response.read();r['status']=response.status
 except urllib.error.HTTPError as e:b=e.read();r['status']=e.code
 r['file']=f'race-{idx}.html.gz';r['sha256']=hashlib.sha256(b).hexdigest()
 with gzip.GzipFile(str(P/r['file']),'wb',mtime=0) as f:f.write(b)
 req.append(r);(P/'requests.json').write_text(json.dumps(req,ensure_ascii=False,indent=2)+'\n')
 if r['status'] in [403,429]:break
 s=b.decode('utf8',errors='strict');print(d['horseName'],re.search(r'<title[^>]*>(.*?)</title>',s,re.S)[1],sorted(set(re.findall(r'href="([^"]*/race/result/[^"?#]*)',s))),flush=True)
