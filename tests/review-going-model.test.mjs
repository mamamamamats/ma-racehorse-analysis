import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';
import G from '../review-going-model.js';
test('explicit race headers recognize each going but never infer it from narrative or ambiguous headers',()=>{
 for(const going of ['良','稍重','重','不良'])for(const text of [`ダート1200m・${going}。1着の馬名`,`京都ダ1200${going}。`,`馬場状態：${going}\n展開`])assert.equal(G.headerGoing(text),going,text);
 for(const text of ['良馬場なら見直し','不良馬場は苦手。','ダート1200m。良馬場なら','芝1600m・良／不良。','芝1600m・良なら','芝1600m・不良ではなく良。','先行して1着。馬場：不良'])assert.equal(G.headerGoing(text),null,text);
});
test('Mirai Taylor summary synchronizes structured going without altering prose, identity, lap events or source',()=>{
 const manifest=JSON.parse(fs.readFileSync(new URL('../prediction-data/manifest.json',import.meta.url))),file=manifest.files.find(f=>f.collection==='raceReviews'&&f.month==='2026-11'),docs=JSON.parse(fs.readFileSync(new URL('../prediction-data/'+file.path,import.meta.url))).documents;
 const raw=docs.find(r=>(r.raceId||r._docId)==='race_day-2026-11-15_%E4%BA%AC%E9%83%BD_8');assert.ok(raw);assert.match(raw.review,/ダート1200m・不良/);const before=structuredClone(raw),fixed=G.normalize(raw);
 assert.equal(fixed.raceRef.trackCondition,'不良');assert.equal(fixed.raceRef.otherConditions.trackCondition,'不良');assert.equal(fixed.raceRef.track,'ダ1200不良');assert.equal(fixed.raceRef.venue,raw.raceRef.venue);assert.equal(fixed.raceRef.date,raw.raceRef.date);for(const key of Object.keys(raw).filter(k=>k!=='raceRef'))assert.deepEqual(fixed[key],raw[key]);assert.deepEqual(raw,before);assert.equal(G.normalize(fixed),fixed);
});
test('missing or unclear headers preserve existing structured data exactly',()=>{
 for(const review of ['', '前残り。良馬場ならどうか','芝1600m・良／不良。']){const raw={review,raceRef:{trackCondition:'稍重',track:'芝1600稍重'},events:{pace:'slow'}};assert.equal(G.normalize(raw),raw);}
});

test('a header describing another course cannot override the linked race metadata',()=>{for(const raceRef of [{venue:'東京',surface:'ダート',distance:1200},{venue:'京都',surface:'芝',distance:1200},{venue:'京都',surface:'ダート',distance:1400}]){const record={review:'京都ダート1200m・不良。',raceRef:{...raceRef,trackCondition:'良'}};assert.equal(G.normalize(record),record);}});
