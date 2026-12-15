/* Publish conditional-write receipts only; zero additional DB reads. */
import fs from 'node:fs/promises';import path from 'node:path';import{fileURLToPath}from'node:url';import{gunzipSync}from'node:zlib';import{spawnSync}from'node:child_process';import assert from'node:assert/strict';import{prepareHorse,decode}from'../../../../scripts/apply-historical-review-links.mjs';
const dir=path.dirname(fileURLToPath(import.meta.url)),root=path.resolve(dir,'../../../..'),result=JSON.parse(await fs.readFile(path.join(dir,'execution.json')));assert(result.finishedAt);const horses=new Map();let links=0;
for(const batch of result.batches){if(!batch.backupDirectory)continue;for(const f of(await fs.readdir(batch.backupDirectory)).filter(n=>n.endsWith('.commit.json'))){const receipt=JSON.parse(await fs.readFile(path.join(batch.backupDirectory,f))),raw=JSON.parse(await fs.readFile(path.join(batch.backupDirectory,f.replace('.commit.json','.before.json')))),prepared=prepareHorse(raw,receipt.entries);assert.equal(prepared.accepted.length,receipt.entries.length);assert.equal(receipt.response.writeResults?.length,1);assert(Number.isFinite(Date.parse(receipt.response.commitTime)));const horse=Object.fromEntries(Object.entries(raw.fields).map(([k,v])=>[k,decode(v)])),old=horse.races;horse.races=decode(prepared.write.update.fields.races);assert.equal(old.length,horse.races.length);
for(let i=0;i<old.length;i++){for(const k of Object.keys(old[i]))assert.deepEqual(horse.races[i][k],old[i][k]);for(const k of Object.keys(horse.races[i]))if(!(k in old[i]))assert(['raceId','raceRef','linkVerification'].includes(k));}
horse.archiveUpdatedAt=receipt.response.commitTime;horse._publicSnapshotAt=receipt.response.commitTime;horses.set(horse.name,horse);links+=receipt.entries.length;}}
assert.equal(links,result.batches.reduce((n,b)=>n+b.linkedReviews,0));
if(!links){console.log('No successful writes: public ZIP unchanged');process.exit(0);}
const py=`import json,sys,zipfile,pathlib,hashlib
x=json.load(sys.stdin);p=pathlib.Path(x['root'])/'keiba-data.json.zip';before=p.read_bytes();z=zipfile.ZipFile(p);name=z.namelist()[0];old=json.loads(z.read(name));data=json.loads(z.read(name));by={h['name']:h for h in x['horses']};changed=[]
for i,h in enumerate(data['horses']):
 if h['name'] in by:data['horses'][i]=by[h['name']];changed.append(h['name'])
assert len(changed)==len(by)
assert old['raceDays']==data['raceDays'] and old['memos']==data['memos'] and old['exportedAt']==data['exportedAt']
assert all(h==data['horses'][i] for i,h in enumerate(old['horses']) if h['name'] not in by)
with zipfile.ZipFile(str(p)+'.tmp','w',zipfile.ZIP_DEFLATED,compresslevel=9) as w:w.writestr(name,json.dumps(data,ensure_ascii=False,separators=(',',':')))
pathlib.Path(str(p)+'.tmp').replace(p)
print(json.dumps({'changedHorses':changed,'beforeSha256':hashlib.sha256(before).hexdigest(),'afterSha256':hashlib.sha256(p.read_bytes()).hexdigest(),'baselineExportedAtUnchanged':data['exportedAt'],'extraDbReads':0}))`;
const proc=spawnSync('python',['-c',py],{input:JSON.stringify({root,horses:[...horses.values()]}),encoding:'utf8',maxBuffer:16*1024*1024});assert.equal(proc.status,0,proc.stderr);await fs.writeFile(path.join(dir,'public-patch.json'),JSON.stringify({linkedReviews:links,...JSON.parse(proc.stdout),originalTextGradesAndOrderPreserved:true},null,2)+'\n');console.log(proc.stdout);
