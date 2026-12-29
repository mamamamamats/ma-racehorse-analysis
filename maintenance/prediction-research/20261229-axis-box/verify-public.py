from pathlib import Path
import urllib.request,json,hashlib,datetime
P=Path(__file__).resolve().parent;R=P.parents[2];base='https://mamamamamats.github.io/ma-racehorse-analysis/';files=[]
for f in ['index.html','ticket-structure-model.js','ticket-advisor-ui.js']:
 try:
  with urllib.request.urlopen(base+f+'?v=35f8a6f',timeout=30) as q:b=q.read();status=q.status
  actual=hashlib.sha256(b).hexdigest();expected=hashlib.sha256((R/f).read_bytes()).hexdigest();files.append({'file':f,'status':status,'sha256':actual,'expectedSha256':expected,'matched':actual==expected})
 except Exception as e:files.append({'file':f,'matched':False,'error':str(e)})
x={'base':base,'checkedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'files':files,'confirmed':all(f['matched'] for f in files),'dbReads':0,'dbWrites':0};(P/'public-verification.json').write_text(json.dumps(x,indent=2)+'\n');print(json.dumps(x,indent=2))
