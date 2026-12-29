from pathlib import Path
import urllib.request,hashlib,json,datetime
P=Path(__file__).resolve().parent;R=P.parents[2];base='https://mamamamamats.github.io/ma-racehorse-analysis/';files=[]
for f in ['index.html','estimated-payout-model.js','estimated-payout-catalog.json','ticket-advisor-ui.js']:
 try:
  with urllib.request.urlopen(base+f+'?v=3eef448',timeout=30) as response:raw=response.read();status=response.status
  actual=hashlib.sha256(raw).hexdigest();expected=hashlib.sha256((R/f).read_bytes()).hexdigest();files.append({'file':f,'status':status,'sha256':actual,'expectedSha256':expected,'matched':actual==expected})
 except Exception as e:files.append({'file':f,'matched':False,'error':str(e)})
x={'checkedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'base':base,'files':files,'confirmed':all(f['matched'] for f in files),'dbReads':0,'dbWrites':0};(P/'public-verification.json').write_text(json.dumps(x,indent=2)+'\n');print(json.dumps(x,indent=2))
