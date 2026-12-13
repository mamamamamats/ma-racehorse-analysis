import Going from '../review-going-model.js';
import test from 'node:test';import assert from 'node:assert/strict';import {readFileSync} from 'node:fs';import vm from 'node:vm';import builder from '../scripts/build-prediction-archive.cjs';
const source={predictions:[{_docId:'p',predictionId:'p',createdByUid:'omit',raceId:'r',raceSnapshot:{date:'2026/11/14'},horses:[{num:1,name:'H',score:4}]}],raceResults:[{_docId:'r',raceId:'r',result:{horses:[{num:1,finish:1}]}}],raceReviews:[],raceDays:[{id:'d',date:'2026/11/14',venues:[{name:'東京',races:[{raceId:'r',r:11,name:'R',track:'芝1600良',horses:[{num:1,name:'H'}],privateDraft:'not needed'}]}]}],horses:[{name:'H',races:[{raceId:'r',eval:'A',comment:'通過順位1→1番手。'}]}],meta:{}};
test('monthly archive is deterministic, strips account UID, separates positions and does not rewrite unchanged files',()=>{const a=builder.build(source,{startedAt:'2026-11-15T00:00:00Z',exportedAt:'2026-11-15T00:00:01Z'}),b=builder.build(source,{startedAt:'2026-11-16T00:00:00Z',exportedAt:'2026-11-16T00:00:01Z',previous:a.manifest});assert.equal(b.unchanged,true);assert.equal(b.manifest.exportedAt,a.manifest.exportedAt);assert.ok(a.manifest.files.find(f=>f.collection==='predictions').path.includes('2026-11'));const text=[...a.files.values()].join('');assert.ok(!text.includes('createdByUid'));assert.ok(!text.includes('privateDraft'));assert.equal(a.manifest.counts.positionRecords,1);for(const f of a.manifest.files)assert.equal(builder.hash(a.files.get(f.path)),f.sha256);});
test('changing one month leaves unrelated monthly paths and hashes stable',()=>{const input=structuredClone(source);input.predictions.push({...structuredClone(input.predictions[0]),_docId:'old',predictionId:'old',raceSnapshot:{date:'2026/10/1'}});const a=builder.build(input,{startedAt:'2026-11-15T00:00:00Z',exportedAt:'2026-11-15T00:00:01Z'});input.predictions[0].horses[0].score=6;const b=builder.build(input,{startedAt:'2026-11-16T00:00:00Z',exportedAt:'2026-11-16T00:00:01Z',previous:a.manifest});assert.equal(a.manifest.files.find(f=>f.collection==='predictions'&&f.month==='2026-10').path,b.manifest.files.find(f=>f.collection==='predictions'&&f.month==='2026-10').path);assert.notEqual(a.manifest.generation,b.manifest.generation);});
const provider=readFileSync(new URL('../data-archive.js',import.meta.url),'utf8');
function fixture(){const build=builder.build(source,{startedAt:'2026-11-15T00:00:00Z',exportedAt:'2026-11-15T00:00:01Z'}),db={predictions:[{_docId:'new',createdAt:'2026-11-15T02:00:00Z',archiveUpdatedAt:'2026-11-15T02:00:00Z',raceSnapshot:{date:'2026/11/15'},horses:[]}],meta:[]},reads=[],writes=[];const snap=(id,data)=>({id,data:()=>data,exists:()=>!!data});let network=true;
 const env={Map,Set,URL,Date,Promise,Proxy,JSON,Object,Array,Error,Number,String,TextEncoder,console,setTimeout,crypto:{},CustomEvent:class{constructor(type,options){this.type=type;this.detail=options?.detail}},document:{baseURI:'https://example.test/app/'},isEditMode:true,waitForFirebase:async()=>true};env.window=env;env.dispatchEvent=()=>{};env.fetch=async url=>{if(!network)throw Error('offline');const rel=new URL(url).pathname.split('/prediction-data/')[1],data=rel==='manifest.json'?JSON.stringify(build.manifest):build.files.get(rel);return {ok:!!data,json:async()=>JSON.parse(data),text:async()=>data,clone(){return this}};};env._fbDb={};env._fbFns={collection:(_d,col)=>col,query:(col,...cs)=>({col,cs}),where:(key,op,value)=>({key,op,value}),orderBy:key=>({order:key}),limit:n=>({n}),startAfter:d=>({after:d.id}),doc:(_d,col,id)=>({col,id}),serverTimestamp:()=>({server:true}),getDocs:async q=>{reads.push(q);const docs=db[q.col]||[];return {docs:docs.map(d=>snap(d._docId,d))}},getDoc:async ref=>snap(ref.id,null),setDoc:async(ref,data)=>{writes.push({ref,data})},deleteDoc:async()=>{},runTransaction:async(_d,cb)=>cb({get:async()=>snap('x',null),set:(ref,data)=>writes.push({ref,data}),delete:ref=>writes.push({ref,deleted:true})})};vm.runInNewContext(provider,env);return {env,db,reads,writes,offline:()=>network=false};}
test('snapshot baseline is merged with timestamped deltas and reused without a second database scan',async()=>{const f=fixture(),rows=await f.env.DataArchive.read('predictions');assert.equal(rows.length,2);assert.equal(rows.find(p=>p._docId==='p').horses[0].score,4);assert.equal(f.reads.length,1);assert.ok(f.reads[0].cs.some(c=>c.key==='archiveUpdatedAt'));await f.env.DataArchive.read('predictions');assert.equal(f.reads.length,1);assert.equal(f.writes.length,0);});
test('writes and transactions receive server timestamps and invalidate their collection cache',async()=>{const f=fixture();await f.env.DataArchive.read('predictions');await f.env._fbFns.setDoc({col:'predictions',id:'p'},{horses:[]});assert.equal(f.writes[0].data.archiveUpdatedAt.server,true);await f.env.DataArchive.read('predictions');assert.equal(f.reads.length,2);await f.env._fbFns.runTransaction({},tx=>{tx.set({col:'raceResults',id:'r'},{result:{}})});assert.equal(f.writes[1].data.archiveUpdatedAt.server,true);});
test('missing archive falls back to paginated Firestore and explicit full refresh remains available',async()=>{const f=fixture();f.offline();const rows=await f.env.DataArchive.read('predictions');assert.equal(rows.length,1);assert.ok(!f.reads[0].cs.some(c=>c.key==='archiveUpdatedAt'));await f.env.DataArchive.read('predictions',{fresh:true});assert.equal(f.reads.length,2);});

test('explicit full refresh also replaces monthly cached results',async()=>{const f=fixture();await f.env.DataArchive.read('predictions',{months:['2026-11']});f.db.predictions=[{_docId:'corrected'}];await f.env.DataArchive.read('predictions',{fresh:true});const rows=await f.env.DataArchive.read('predictions',{months:['2026-11']});assert.equal(rows.length,1);assert.equal(rows[0]._docId,'corrected');assert.equal(f.reads.length,2);});

test('ordinary refresh uses the JSON baseline and timestamp delta, never an unbounded full scan',async()=>{
 const f=fixture();await f.env.DataArchive.read('predictions');await f.env.DataArchive.read('predictions',{refresh:true});
 assert.equal(f.reads.length,2);assert.ok(f.reads.every(q=>q.cs.some(c=>c.key==='archiveUpdatedAt')));
});
test('quota failures retain published data in editor mode and pause repeated reads',async()=>{
 const f=fixture();let calls=0;f.env._fbFns.getDocs=async()=>{calls++;throw Object.assign(Error('Quota exceeded.'),{code:'resource-exhausted'});};
 const rows=await f.env.DataArchive.read('predictions');assert.equal(rows.length,1);assert.equal(rows[0]._docId,'p');assert.match(f.env.DataArchive.status().source,/上限超過/);
 await f.env.DataArchive.read('predictions',{refresh:true});assert.equal(calls,1);assert.ok(f.env.DataArchive.status().warnings.some(x=>/最新差分/.test(x)));
 await assert.rejects(f.env.DataArchive.read('predictions',{fresh:true}),/Quota/);assert.equal(calls,1);
});
test('editor permission errors are reported rather than hidden as quota fallback',async()=>{
 const f=fixture();f.env._fbFns.getDocs=async()=>{throw Object.assign(Error('Denied'),{code:'permission-denied'});};
 await assert.rejects(f.env.DataArchive.read('predictions'),/最新差分を取得できません/);
});
test('a refreshed review archive can advance only its own cutoff without hiding updates to other collections',async()=>{
 const f=fixture(),fetch=f.env.fetch;
 f.env.fetch=async url=>{const response=await fetch(url);if(String(url).endsWith('manifest.json'))return {...response,json:async()=>({...await response.json(),collectionStartedAt:{predictions:'2026-11-16T00:00:00Z'}})};return response;};
 await f.env.DataArchive.read('predictions');await f.env.DataArchive.read('raceResults');
 assert.equal(f.reads[0].cs.find(c=>c.key==='archiveUpdatedAt').value.toISOString(),'2026-11-15T23:59:00.000Z');
 assert.equal(f.reads[1].cs.find(c=>c.key==='archiveUpdatedAt').value.toISOString(),'2026-11-14T23:59:00.000Z');
});

test('editor can display published baseline while Firebase connection is unavailable',async()=>{
 const f=fixture();f.env._fbFns.getDocs=async()=>{throw Object.assign(Error('Firebaseに接続できません'),{code:'unavailable'});};
 const rows=await f.env.DataArchive.read('predictions');assert.equal(rows.length,1);assert.equal(rows[0]._docId,'p');
 assert.ok(f.env.DataArchive.status().warnings.some(x=>/Firebase/.test(x)));
});

test('public-only baseline, delta reads and explicit editor writes use the same review going without touching prediction snapshots',async()=>{
 const f=fixture();f.env.ReviewGoingModel=Going;
 const raw={_docId:'review',raceId:'review',review:'ダート1200m・不良。1着ブルーマッキンジー。',raceRef:{trackCondition:'良',track:'ダ1200',venue:'京都',date:'2026/11/15'}};
 const originalFetch=f.env.fetch;f.env.fetch=async url=>{if(String(url).endsWith('manifest.json')){const r=await originalFetch(url);return {...r,json:async()=>{const m=await r.json();return {...m,files:[...m.files,{collection:'raceReviews',month:'2026-11',path:'raceReviews/test.json',count:1,sha256:'unused'}]};}};}
 if(String(url).endsWith('raceReviews/test.json')){const text=JSON.stringify({schemaVersion:1,documents:[raw]});return {ok:true,clone(){return this},text:async()=>text};}return originalFetch(url);};
 const baseline=await f.env.DataArchive.publicBaseline('raceReviews');assert.equal(baseline[0].raceRef.trackCondition,'不良');assert.equal(f.reads.length,0);
 f.db.raceReviews=[raw];const records=await f.env.DataArchive.read('raceReviews');assert.equal(records[0].raceRef.trackCondition,'不良');assert.equal(raw.raceRef.trackCondition,'良');
 await f.env._fbFns.setDoc({col:'raceReviews',id:'review'},raw);assert.equal(f.writes.at(-1).data.raceRef.trackCondition,'不良');
 await f.env._fbFns.runTransaction({},tx=>tx.set({col:'raceReviews',id:'review'},raw));assert.equal(f.writes.at(-1).data.raceRef.trackCondition,'不良');
 await f.env._fbFns.setDoc({col:'predictions',id:'saved'},raw);assert.equal(f.writes.at(-1).data.raceRef.trackCondition,'良');
 await f.env._fbFns.setDoc({col:'raceReviews',id:'partial'},{review:raw.review});assert.equal(f.writes.at(-1).data.raceRef,undefined);
});
