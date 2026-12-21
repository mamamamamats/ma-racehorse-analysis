// One-document repair. Offline by default; no retry. Keep every unrelated field.
import fs from 'node:fs';import path from 'node:path';import{fileURLToPath}from'node:url';import{gzipSync,gunzipSync}from'node:zlib';import assert from'node:assert/strict';
import{request,decode,encode}from'../../../scripts/apply-historical-review-links.mjs';
const dir=path.dirname(fileURLToPath(import.meta.url));
const base='https://firestore.googleapis.com/v1/projects/ma-racehorse-analysis/databases/(default)/documents';
export function prepare(raw,card){
 const day=Object.fromEntries(Object.entries(raw.fields).map(([k,v])=>[k,decode(v)]));assert.equal(day.date,card.date);assert.ok(raw.updateTime);
 const venues=day.venues.filter(v=>v.name===card.venue);assert.equal(venues.length,1);const races=venues[0].races.filter(r=>Number(r.r)===card.raceNumber);assert.equal(races.length,1);const race=races[0];assert.match(race.name,/^阪神(?:C|カップ)$/);assert.equal(race.track,card.track);assert.equal(race.horses.length,18);assert.equal(new Set(race.horses.map(h=>Number(h.num))).size,18);
 const before=structuredClone(race),byNum=new Map(card.horses.map(h=>[h.num,h]));assert.equal(byNum.size,18);
 for(const h of race.horses){const expected=byNum.get(Number(h.num));assert.ok(expected);assert.ok(!String(h.name||'').trim()||h.name==='x'||h.name===expected.name,'Unexpected real horse name; do not overwrite');h.name=expected.name;h.frame=expected.frame;}
 race.grade=card.grade;
 const after=structuredClone(race);return {before,after,day,write:{update:{name:raw.name,fields:{venues:encode(day.venues)}},updateMask:{fieldPaths:['venues']},currentDocument:{updateTime:raw.updateTime},updateTransforms:[{fieldPath:'archiveUpdatedAt',setToServerValue:'REQUEST_TIME'}]}};
}
if(fileURLToPath(import.meta.url)===path.resolve(process.argv[1]||'')){
 const save=(name,data)=>fs.writeFileSync(path.join(dir,name),JSON.stringify(data,null,2)+'\n'),card=JSON.parse(fs.readFileSync(path.join(dir,'verified-card.json')));
 try{
  if(process.argv.includes('--check-live')){assert.ok(!fs.existsSync(path.join(dir,'before.json.gz')),'Backup already exists; preserve the original and do not reread');const raw=await request(base+'/raceDays/day-2024-12-21');fs.writeFileSync(path.join(dir,'before.json.gz'),gzipSync(JSON.stringify(raw)));const p=prepare(raw,card);save('plan.json',{target:raw.name,updateTime:raw.updateTime,before:p.before,after:p.after,dbReads:1,dbWrites:0});console.log(JSON.stringify({read:1,race:p.before.name,oldNames:p.before.horses.map(h=>h.name),newNames:p.after.horses.map(h=>h.name)}));}
  else if(process.argv.includes('--apply')){assert.ok(!fs.existsSync(path.join(dir,'commit.json')),'Already saved; do not reapply');const raw=JSON.parse(gunzipSync(fs.readFileSync(path.join(dir,'before.json.gz')))),p=prepare(raw,card);const response=await request(base+':commit',{writes:[p.write]});assert.equal(response.writeResults.length,1);save('commit.json',{request:{writes:[p.write]},response,dbReads:0,dbWrites:1});save('after-day.json',{...p.day,archiveUpdatedAt:response.writeResults[0].transformResults?.[0]?.timestampValue||response.commitTime});console.log(JSON.stringify({saved:1,commitTime:response.commitTime}));}
  else console.log('Offline default. --check-live reads one day. --apply commits one conditional write from saved before.json.gz.');
 }catch(e){save('error.json',{error:e.message,action:process.argv.slice(2),retry:false,stop:true});throw e;}
}
