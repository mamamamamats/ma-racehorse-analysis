/* Patch public grades from saved conditional-commit receipts, with no Firestore reads. */
import fs from 'node:fs/promises';import path from 'node:path';import {fileURLToPath}from'node:url';import{gunzipSync}from'node:zlib';import{spawnSync}from'node:child_process';import assert from'node:assert/strict';import{decode}from'./apply-historical-review-links.mjs';import{directory}from'./notion-grade-approvals.mjs';
const root=fileURLToPath(new URL('../',import.meta.url)),run=process.argv[2];assert(new RegExp('^(?:'+directory+'|maintenance/review-grade-audit/20261227-twenty-approved)/run-[a-zA-Z0-9]+$').test(run||''),'Pass a completed Notion approval run directory');const out=path.join(root,run),result=JSON.parse(await fs.readFile(path.join(out,'result.json'))),plan=JSON.parse(await fs.readFile(path.join(out,'plan.json'))),updates=new Map(plan.updates.map(u=>[u.id,u]));assert(result.finishedAt);const saved=[];
for(const f of (await fs.readdir(out)).filter(n=>n.endsWith('.commit.json.gz'))){const receipt=JSON.parse(gunzipSync(await fs.readFile(path.join(out,f)))),before=JSON.parse(gunzipSync(await fs.readFile(path.join(out,f.replace('.commit.json.gz','.before.json.gz')))));assert.equal(receipt.response.writeResults?.length,1);assert(Number.isFinite(Date.parse(receipt.response.commitTime)));const old=decode(before.fields.races),next=decode(receipt.write.update.fields.races);assert.equal(old.length,next.length);for(let i=0;i<old.length;i++)assert.deepEqual({...old[i],eval:null},{...next[i],eval:null});for(const {liveIndex,...u} of receipt.accepted){assert.deepEqual(u,updates.get(u.id));assert.deepEqual(old[liveIndex],u.original);assert.equal(next[liveIndex].eval,u.proposedGrade);saved.push({id:u.id,horseName:u.horseName,original:u.original,proposedGrade:u.proposedGrade,commitTime:receipt.response.commitTime});}}
assert.equal(saved.length,result.changedReviews);if(!saved.length){console.log('No saved grades; no public patch.');process.exit(0);}
const code=`import json,zipfile,pathlib,hashlib,sys,copy
x=json.load(sys.stdin);p=pathlib.Path(x['root'])/'keiba-data.json.zip';raw=p.read_bytes();z=zipfile.ZipFile(p);name=z.namelist()[0];before=json.loads(z.read(name));d=copy.deepcopy(before);changed=[];already=[];held=[]
for u in x['saved']:
 hs=[h for h in d['horses'] if h['name']==u['horseName']]
 if len(hs)!=1:held.append({'id':u['id'],'reason':'horse missing/duplicate'});continue
 h=hs[0];target={**u['original'],'eval':u['proposedGrade']}
 if h['races'].count(target)==1:already.append(u['id']);continue
 ids=[i for i,r in enumerate(h['races']) if r==u['original']]
 if len(ids)!=1:held.append({'id':u['id'],'reason':'public original changed/duplicated'});continue
 h['races'][ids[0]]['eval']=u['proposedGrade'];h['archiveUpdatedAt']=max(h.get('archiveUpdatedAt',''),u['commitTime']);h['_publicSnapshotAt']=max(h.get('_publicSnapshotAt',''),u['commitTime']);changed.append(u['id'])
assert before['raceDays']==d['raceDays'] and before['memos']==d['memos'] and before['exportedAt']==d['exportedAt']
for old,new in zip(before['horses'],d['horses']):
 assert {k:v for k,v in old.items() if k not in ['races','archiveUpdatedAt','_publicSnapshotAt']}=={k:v for k,v in new.items() if k not in ['races','archiveUpdatedAt','_publicSnapshotAt']}
 assert len(old.get('races',[]))==len(new.get('races',[]))
 for a,b in zip(old.get('races',[]),new.get('races',[])):assert {k:v for k,v in a.items() if k!='eval'}=={k:v for k,v in b.items() if k!='eval'}
if changed:
 with zipfile.ZipFile(str(p)+'.tmp','w',zipfile.ZIP_DEFLATED,compresslevel=9) as w:w.writestr(name,json.dumps(d,ensure_ascii=False,separators=(',',':')))
 pathlib.Path(str(p)+'.tmp').replace(p)
print(json.dumps({'changedIds':changed,'alreadyPublicIds':already,'held':held,'beforeSha256':hashlib.sha256(raw).hexdigest(),'afterSha256':hashlib.sha256(p.read_bytes()).hexdigest(),'extraDbReads':0}))`;
const p=spawnSync('python',['-c',code],{input:JSON.stringify({root,saved}),encoding:'utf8',maxBuffer:4*1024*1024});assert.equal(p.status,0,p.stderr);const patch=JSON.parse(p.stdout);await fs.writeFile(path.join(out,'public-patch.json'),JSON.stringify(patch,null,2));console.log(JSON.stringify(patch,null,2));
