from pathlib import Path
import json,gzip,hashlib,datetime,subprocess
P=Path(__file__).resolve().parent;R=P.parents[3];dump=lambda n,v:(P/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n');N=R/'maintenance/review-grade-audit/notion-approvals';e=json.loads((P/'notion-export.json').read_text());created=json.loads(json.loads((P/'notion-create-response.json').read_text())['content'][0]['text'])['pages'];direct=json.loads(json.loads((P/'notion-direct-readback.json').read_text())['content'][0]['text']);text=direct['text'];props=json.loads(text.split('<properties>')[1].split('</properties>')[0]);assert 'collection://443814eb-f369-81ad-b7c2-000b2dc60ad6' in text;readback={'results':[props],'has_more':False};assert props['候補ID']=='RG-1e7995bfb69e';cd=json.loads((N/'candidates.json').read_text());rd=json.loads((N/'rows.json').read_text());done={c['id'] for c in json.loads((N/'completed.json').read_text())['completed']}
for c in e['candidatesToRegister']:
 assert c['id'] not in done and c['id'] not in {x['id'] for x in cd['candidates']};page=next(p for p in created if p['properties']['候補ID']==c['id']);row=next(x for x in readback['results'] if x['候補ID']==c['id']);assert row['承認してDB更新']=='__NO__';assert all(row[k]==v for k,v in page['properties'].items());cd['candidates'].append(c);rd['pages'].append(page)
(N/'candidates.json').write_text(json.dumps(cd,ensure_ascii=False,indent=2)+'\n');(N/'rows.json').write_text(json.dumps(rd,ensure_ascii=False,indent=2)+'\n')
for req in json.loads((P/'requests.json').read_text()):
 if req.get('file'):assert hashlib.sha256(gzip.decompress((P/req['file']).read_bytes())).hexdigest()==req['sha256']
for c in json.loads((P/'result-checks.json').read_text()):assert hashlib.sha256(gzip.decompress((R/c['resultFile']).read_bytes())).hexdigest()==c['rawSha256']
assert hashlib.sha256((R/'keiba-data.json.zip').read_bytes()).hexdigest()==json.loads((P/'source-input.json').read_text())['zipSha256']
hs=json.loads(gzip.decompress((P/'app-review-input.json.gz').read_bytes()));s=json.loads((P/'summary.json').read_text());cs=json.loads((P/'grade-candidates.json').read_text())['candidates'];assert all(next(h for h in hs if h['name']==c['horseName'])['races'][c['sourceIndex']]==c['original'] for c in cs)
# Preserve all pending originals and report public source conflicts without overwriting.
master=json.loads((R/'.local/day-preparation-20270102-1500/master.json').read_text());by={h['name']:h for h in master['horses']};lfile=P.parent/'latest.json';l=json.loads(lfile.read_text());carried=[]
for file in l['pendingGradeCandidateFiles']:
 for c in json.loads((R/file).read_text())['candidates']:
  n=sum(r==c['original'] for r in by[c['horseName']]['races']);carried.append({'id':c['id'],'originalMatches':n,'status':'unchanged' if n==1 else 'hold-public-original-changed'})
assert len(carried)==25;dump('carried-candidates-recheck.json',carried);s['notionSynced']=True;s['officialReviewCasesChecked']=4;s['fetchedResults']=3;s['reusedResults']=0;s['originalChangedGradeHolds']=sum(c['originalMatches']!=1 for c in carried);dump('summary.json',s)

dump('validation.json',{'rawHashesMatch':True,'zipUnchanged':True,'originalsAndOrderPreserved':True,'completedIdsExcluded':True,'notionUncheckedReadbackMatches':True,'dbReads':0,'dbWrites':0})
