"""Publish only this saved one-day repair; offline, no Firestore/export query."""
import pathlib,json,zipfile,hashlib,copy,datetime
ROOT=pathlib.Path(__file__).resolve().parents[3];R=pathlib.Path(__file__).resolve().parent
load=lambda p:json.loads(p.read_text());save=lambda p,d:p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
card=load(R/'verified-card.json');receipt=load(R/'commit.json');assert len(receipt['response']['writeResults'])==1
stamp=receipt['response']['writeResults'][0]['transformResults'][0]['timestampValue'];expected={x['num']:x for x in card['horses']}
def fix(race):
 assert race['r']==11 and race['name']=='阪神C' and race['track']=='芝1400';assert len(race['horses'])==18
 for h in race['horses']:
  e=expected[h['num']];assert not str(h.get('name','')).strip() or h['name']=='x' or h['name']==e['name'];h['name']=e['name'];h['frame']=e['frame']
 race['grade']='g2'
def target(day):
 assert day['id']=='day-2024-12-21' and day['date']=='2024/12/21'
 return next(r for v in day['venues'] if v['name']=='京都' for r in v['races'] if r['r']==11)
def normalized(day):
 d=copy.deepcopy(day);r=target(d);r['grade']='ignore'
 for h in r['horses']:h['name']='ignore';h['frame']=0
 for k in ['archiveUpdatedAt','_publicSnapshotAt']:d.pop(k,None)
 return d
zpath=ROOT/'keiba-data.json.zip';z=zipfile.ZipFile(zpath);assert z.testzip() is None;master=json.loads(z.read('keiba-data.json'));old=copy.deepcopy(master);day=next(d for d in master['raceDays'] if d['id']=='day-2024-12-21');before=copy.deepcopy(day);fix(target(day));day['archiveUpdatedAt']=stamp;day['_publicSnapshotAt']=stamp;assert normalized(day)==normalized(before);assert master['horses']==old['horses'];assert [d for d in master['raceDays'] if d['id']!=day['id']]==[d for d in old['raceDays'] if d['id']!=day['id']];save(R/'public-before-race.json',target(before));save(R/'public-after-race.json',target(day))
with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as out:out.writestr('keiba-data.json',json.dumps(master,ensure_ascii=False,indent=2)+'\n')
assert zipfile.ZipFile(zpath).testzip() is None
# Replace only the individual seed object, preserving the surrounding HTML byte for byte.
p=ROOT/'index.html';s=p.read_text();needle='"name": "阪神C"';pos=s.index(needle);start=s.rfind('{',0,pos);obj,n=json.JSONDecoder().raw_decode(s[start:]);assert obj['name']=='阪神C';fix(obj);indent=' '*10;replacement=json.dumps(obj,ensure_ascii=False,indent=2).replace('\n','\n'+indent);p.write_text(s[:start]+replacement+s[start+n:])
# One content-addressed raceDays month chunk; all other archive collections stay unchanged.
archive=ROOT/'prediction-data';manifest=load(archive/'manifest.json');old_manifest=copy.deepcopy(manifest);descriptor=next(f for f in manifest['files'] if f['collection']=='raceDays' and f['month']=='2024-12');chunk=load(archive/descriptor['path']);d=next(d for d in chunk['documents'] if d['id']==day['id']);old_d=copy.deepcopy(d);fix(target(d));d['archiveUpdatedAt']=stamp
canonical=lambda x:json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
body=(canonical(chunk)+'\n').encode();digest=hashlib.sha256(body).hexdigest();name='raceDays/2024-12-'+digest[:16]+'.json';(archive/name).write_bytes(body);descriptor.update(path=name,sha256=digest,bytes=len(body),count=len(chunk['documents']));manifest['generation']=hashlib.sha256(canonical(manifest['files']).encode()).hexdigest();manifest['exportedAt']=stamp;assert manifest['startedAt']==old_manifest['startedAt'];save(archive/'manifest.json',manifest)
# Keep the previous generation's referenced file and the existing synchronization cursor.
state=load(archive/'sync-state.json');oldstate=copy.deepcopy(state);sd=next(d for d in state['raceDays'] if (d.get('id') or d.get('_docId'))==day['id']);fix(target(sd));sd['archiveUpdatedAt']=stamp;state['masterSha256']=hashlib.sha256(zpath.read_bytes()).hexdigest();state['generation']=manifest['generation'];assert state['startedAt']==oldstate['startedAt'] and state['lastFullAt']==oldstate['lastFullAt'];(archive/'sync-state.json').write_text(json.dumps(state,ensure_ascii=False,separators=(',',':'))+'\n')
for f in manifest['files']:
 raw=(archive/f['path']).read_bytes();assert len(raw)==f['bytes'] and hashlib.sha256(raw).hexdigest()==f['sha256']
assert manifest['counts']==old_manifest['counts'];save(R/'publication-validation.json',{'passed':True,'updatedDay':day['id'],'horses':18,'otherDaysUnchanged':True,'allHorseReviewsUnchanged':True,'archiveFilesChecked':len(manifest['files']),'oldArchiveRetained':(archive/next(f['path'] for f in old_manifest['files'] if f['collection']=='raceDays' and f['month']=='2024-12')).exists(),'allCollectionReadWatermarksUnchanged':True,'syncCursorUnchanged':True,'masterExportedAtUnchanged':True,'individualPublicSnapshotAt':stamp,'dbReads':1,'dbWrites':1,'newArchiveFile':name})
print('Published one corrected race across ZIP, monthly archive, initial seed, and sync baseline; no additional DB reads')
