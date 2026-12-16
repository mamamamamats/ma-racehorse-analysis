/* Offline only: reproduce the match and simulate writes in memory; no Firebase/HTTP. */
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {gunzipSync} from 'node:zlib';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {createRequire} from 'node:module';
import {prepareHorse,encode,decode} from '../../../scripts/apply-historical-review-links.mjs';
const require=createRequire(import.meta.url),M=require('../../../historical-review-matcher.js');
const dir=path.dirname(fileURLToPath(import.meta.url)),root=path.resolve(dir,'../../..'),read=p=>JSON.parse(fs.readFileSync(p)),plan=read(path.join(dir,'plan.json')),histories=read(path.join(dir,'official-histories.json')),master=JSON.parse(gunzipSync(fs.readFileSync(path.join(dir,'matching-master.json.gz')))),report=read(path.join(dir,'matching-plan.json'));
const registry=read(path.join(dir,'../batches.json')).batches.find(b=>b.id==='batch-101');assert.equal(createHash('sha256').update(fs.readFileSync(path.join(root,registry.plan))).digest('hex'),registry.sha256);
for(const item of read(path.join(dir,'profile-sources-manifest.json'))){assert.equal(createHash('sha256').update(gunzipSync(fs.readFileSync(path.join(dir,item.key+'.html.gz')))).digest('hex'),item.htmlSha256);assert.equal(item.completeTableValidated,true);}
const archive=fs.readFileSync(path.join(dir,'source-responses.json.gz')),sourceMeta=read(path.join(dir,'sources-manifest.json'));assert.equal(createHash('sha256').update(archive).digest('hex'),sourceMeta.sourceArchiveSha256);const archiveFiles=JSON.parse(gunzipSync(archive)).files;assert.equal(archiveFiles.length,sourceMeta.files);for(const item of archiveFiles)assert.equal(createHash('sha256').update(Buffer.from(item.htmlBase64,'base64')).digest('hex'),item.htmlSha256);
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'batch095-offline-'));
try{
 fs.writeFileSync(path.join(tmp,'master.json'),JSON.stringify(master));
 const replay=spawnSync(process.execPath,[path.join(root,'scripts/plan-historical-review-links.cjs'),'--master',path.join(tmp,'master.json'),'--histories',path.join(dir,'official-histories.json'),'--include-dated-debuts','--out',path.join(tmp,'plan.json')],{encoding:'utf8'});assert.equal(replay.status,0,replay.stderr);assert.deepEqual(read(path.join(tmp,'plan.json')),report);
 fs.mkdirSync(path.join(tmp,'raw'));
 const sources=read(path.join(dir,'profile-sources-manifest.json'));fs.writeFileSync(path.join(tmp,'raw/fetches.json'),JSON.stringify(sources));
 for(const item of sources)for(const ext of ['html','headers'])fs.writeFileSync(path.join(tmp,'raw',item.key+'.'+ext),gunzipSync(fs.readFileSync(path.join(dir,item.key+'.'+ext+'.gz'))));
 const parsed=spawnSync('python',[path.join(root,'maintenance/historical-review-links/daily-maintenance/20261209-recovery/parse-official-pages.py'),path.join(tmp,'raw'),path.join(tmp,'parsed')],{encoding:'utf8'});assert.equal(parsed.status,0,parsed.stderr);
 const collected=spawnSync(process.execPath,[path.join(root,'scripts/collect-jra-history-sources.cjs'),'--work-dir',path.join(tmp,'parsed')],{encoding:'utf8'});assert.equal(collected.status,0,collected.stderr);
 const withoutTime=a=>a.map(({retrievedAt,...h})=>h);assert.deepEqual(withoutTime(read(path.join(tmp,'parsed/histories.json'))),withoutTime(histories));
 let simulated=0;
 for(const horse of master.horses){
  const updates=plan.updates.filter(u=>u.horseName===horse.name),before=structuredClone(horse);
  for(const u of updates){assert.equal(horse.races.filter(r=>JSON.stringify(r)===JSON.stringify(u.original)).length,1);assert.notEqual(M.finish(u.original),null);}
  const prepared=prepareHorse({name:'projects/offline/databases/(default)/documents/horses/'+horse.name,updateTime:'offline-only',fields:encode(horse).mapValue.fields},updates);assert.equal(prepared.accepted.length,updates.length);
  if(!updates.length){assert.equal(prepared.write,null);assert.deepEqual(horse,before);continue;}
  const after=decode({mapValue:{fields:prepared.write.update.fields}});assert.equal(after.races.length,horse.races.length);
  for(let i=0;i<horse.races.length;i++){const old=horse.races[i],next=after.races[i];for(const key of Object.keys(old))assert.deepEqual(next[key],old[key]);for(const key of Object.keys(next))if(!(key in old))assert.ok(['raceId','raceRef','linkVerification'].includes(key));}
  assert.deepEqual(horse,before);simulated+=updates.length;
 }
 assert.equal(simulated,3);console.log(JSON.stringify({rawResponsesValidated:5,officialHistoriesReproduced:5,matchingPlanReproduced:true,simulatedLinks:simulated,originalTextGradesAndOrderUnchanged:true,dbReads:0,dbWrites:0}));
}finally{fs.rmSync(tmp,{recursive:true,force:true});}

const selected=read(path.join(dir,'selected-matching-plan.json'));const missing=report.updates.filter(u=>M.finish(u.original)==null);const expected={...report,updates:report.updates.filter(u=>M.finish(u.original)!=null),cases:[...report.cases,...missing.map(u=>({horse:u.horseName,run:u.original,status:'named-without-own-finish',reason:'Named race matches but own finish is missing; do not infer it from uniqueness.'}))]};assert.deepEqual(selected,expected);assert.deepEqual(plan.updates,selected.updates);assert.equal(missing.length,1);
