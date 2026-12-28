"""Export existing saved scores only; no DB, outcome tuning or score changes."""
from pathlib import Path
import json,hashlib
import pandas as pd
P=Path(__file__).resolve().parent;R=P.parents[2];src=R/'maintenance/prediction-research/20261228-score-outcome-bands/horse-ledger.csv.gz';d=pd.read_csv(src,dtype={'date':str});cases=[];held=[]
manifest=json.loads((R/'prediction-data/manifest.json').read_text());predictions={}
for f in manifest['files']:
 if f['collection']=='predictions':
  for x in json.loads((R/'prediction-data'/f['path']).read_text())['documents']:predictions[x['_docId']]=x
for rid,g in d.groupby('race_id'):
 if g.engine_version.iloc[0]!='shared-six-race-level-v3':continue
 snapshot=predictions[g.prediction_id.iloc[0]];assert all(snapshot.get('weights',{}).get(k)==3 for k in ['overall','venue','distance','condition','form','lap']) and not snapshot.get('surfaceFilterEnabled') and snapshot.get('lapClass','auto')=='auto'
 s=g.sort_values(['score','num'],ascending=[False,True]);
 if s[s.finish.between(1,3)].finish.duplicated().any():held.append({'id':rid,'reason':'dead-heat requires official settlement'});continue
 cases.append({'id':rid,'date':s.date.iloc[0],'fieldSize':int(s.field_size.iloc[0]),'coverage':float(s.score_coverage.iloc[0]),'scores':s.score.tolist(),'finishes':[int(f) if pd.notna(f) else 99 for f in s.finish]})
ref={'schemaVersion':1,'engineVersion':'shared-six-race-level-v3','dataThrough':'20261227','sourceSha256':hashlib.sha256(src.read_bytes()).hexdigest(),'method':'nearest-saved-score-profiles-v1','settings':{'maxNeighbors':50,'minNeighbors':30,'minHits':3,'maxDistance':1.25,'maxFieldDifference':2,'maxCoverageDifference':.2,'minCoverage':.8,'maxHorses':5},'cases':cases,'preOffVerified':False,'outOfSampleValidated':False}
(R/'ticket-advisor-reference.json').write_text(json.dumps(ref,ensure_ascii=False,separators=(',',':'))+'\n')
(P/'reference-provenance.json').write_text(json.dumps({'source':str(src.relative_to(R)),'sha256':ref['sourceSha256'],'races':len(cases),'held':held,'settingsSelectedBy':'Fixed engineering defaults, not optimized against outcomes or ROI','dbReads':0,'dbWrites':0},indent=2)+'\n');print(len(cases))
