"""Download public Kaggle v1 inputs, without authentication or racing-site scraping.
Raw archives stay outside Git. Stop on any HTTP error; do not retry automatically.
"""
import argparse,hashlib,json,pathlib,urllib.request,urllib.parse,datetime
p=argparse.ArgumentParser();p.add_argument('--output-dir',required=True);a=p.parse_args();out=pathlib.Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
items=[('old.zip','takamotoki/jra-horse-racing-dataset',None),('recent.sqlite','charischerw/jra-pedigree-graph-study-2010-2025','race-and-pedigree-inputs/tmp/repaired_jra.db')]
receipts=[]
for filename,slug,member in items:
 url='https://www.kaggle.com/api/v1/datasets/download/'+slug
 if member:url+='/'+urllib.parse.quote(member,safe='')
 url+='?datasetVersionNumber=1'
 path=out/filename
 if path.exists():raise RuntimeError('Refusing to overwrite '+str(path))
 with urllib.request.urlopen(url,timeout=60) as response,path.open('wb') as f:
  h=hashlib.sha256()
  while True:
   b=response.read(1048576)
   if not b:break
   h.update(b);f.write(b)
 receipts.append({'url':url,'file':filename,'sha256':h.hexdigest(),'bytes':path.stat().st_size,'fetchedAt':datetime.datetime.now(datetime.timezone.utc).isoformat()})
 (out/'receipts.json').write_text(json.dumps(receipts,indent=2))
print(json.dumps(receipts,indent=2))
