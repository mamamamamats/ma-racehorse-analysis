/* Notion approval adapter. Offline by default; connector observations are provided by the scheduled agent. */
import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {gzipSync} from 'node:zlib';
import {fileURLToPath} from 'node:url';
import {request,atomic,decode,encode,optional} from './apply-historical-review-links.mjs';
const root=fileURLToPath(new URL('../',import.meta.url));
export const directory='maintenance/review-grade-audit/notion-approvals';
export const dataSourceUrl='collection://443814eb-f369-81ad-b7c2-000b2dc60ad6';
const canonical=v=>Array.isArray(v)?v.map(canonical):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])])):v;
export const hash=v=>createHash('sha256').update(JSON.stringify(canonical(v))).digest('hex');
export const frozen=c=>Object.fromEntries(['id','horseName','original','proposedGrade','reason','confidence'].map(k=>[k,c[k]]));
const pageId=url=>{const s=String(url).split('?')[0].replaceAll('-','');return s.match(/[0-9a-f]{32}$/i)?.[0]?.toLowerCase();};
export function selectApprovals(evidence,candidates,mapping,completed=[],now=Date.now()){
 assert.equal(evidence.dataSourceUrl,dataSourceUrl);const age=now-Date.parse(evidence.observedAt);assert(Number.isFinite(age)&&age>=-60000&&age<=10*60000,'Approval observation must be fresh');
 assert(Array.isArray(evidence.rows));const seen=new Set(),updates=[],skipped=[];const done=new Set(completed.map(c=>c.id));
 for(const row of evidence.rows){
  const id=row['候補ID'];assert(!seen.has(id),'Duplicate candidate ID in observation');seen.add(id);
  if(row['承認してDB更新']!=='__YES__')continue;
  if(done.has(id)||row['反映状態']==='保存済み')continue;
  const c=candidates.find(c=>c.id===id),registered=mapping.pages.find(p=>p.properties['候補ID']===id);
  const bad=reason=>skipped.push({id,pageUrl:row.url,reason});
  if(!c||!registered){bad('Unknown candidate/page');continue;}
  if(!pageId(row.url)||pageId(row.url)!==pageId(registered.url)){bad('Page identity changed');continue;}
  const expected={'馬名':c.horseName,'対象レース':c.original.name,'コース':c.original.track||'','現在評価':c.original.eval,'提案評価':c.proposedGrade,'回顧原文':c.original.comment,'理由':c.reason,'確信度':c.confidence,'内容SHA256':c.contentSha256};
  if(c.contentSha256!==hash(frozen(c))||Object.entries(expected).some(([k,v])=>row[k]!==v)){bad('Displayed proposal differs from registered original');continue;}
  if(!['承認待ち','承認確認中'].includes(row['反映状態'])){bad('Needs renewed review');continue;}
  assert(['S','A','B','C','D','F'].includes(c.proposedGrade));
  updates.push({...frozen(c),approval:{type:'user-notion-checkbox',pageUrl:row.url,observedAt:evidence.observedAt,contentSha256:c.contentSha256}});
 }
 return {updates,skipped};
}
export function prepareGrade(raw,updates){
 assert(raw.name&&raw.updateTime&&raw.fields?.races,'Missing live document/races/updateTime');
 const old=decode(raw.fields.races),next=structuredClone(raw.fields.races),accepted=[],skipped=[];
 assert(Array.isArray(old));
 if(decode(raw.fields.deleted||{booleanValue:false}))return {accepted,skipped:updates.map(u=>({id:u.id,reason:'Deleted horse'})),write:null};
 const used=new Set();
 for(const u of updates){
  const indices=old.map((r,i)=>{try{assert.deepEqual(r,u.original);return i;}catch{return -1;}}).filter(i=>i>=0);
  if(indices.length!==1||used.has(indices[0])){skipped.push({id:u.id,reason:'Latest full original changed, linked/moved, or duplicated'});continue;}
  const i=indices[0];used.add(i);next.arrayValue.values[i].mapValue.fields.eval=encode(u.proposedGrade);accepted.push({...u,liveIndex:i});
 }
 const changed=decode(next);assert.equal(changed.length,old.length);
 for(let i=0;i<old.length;i++)assert.deepEqual({...old[i],eval:null},{...changed[i],eval:null});
 return {accepted,skipped,write:accepted.length?{update:{name:raw.name,fields:{races:next}},updateMask:{fieldPaths:['races']},currentDocument:{updateTime:raw.updateTime},updateTransforms:[{fieldPath:'archiveUpdatedAt',setToServerValue:'REQUEST_TIME'}]}:null};
}
export function windowOpen(now=new Date()){
 const t=new Date(now.getTime()+9*3600000),minutes=t.getUTCHours()*60+t.getUTCMinutes();
 return minutes<16*60+15||minutes>=16*60+50;
}
export async function run({evidence,apply=false,transport=request,repoRoot=root,clock=()=>new Date()}){
 const dir=path.join(repoRoot,directory),read=async f=>JSON.parse(await fs.readFile(path.join(dir,f),'utf8'));
 const registry=await read('candidates.json'),mapping=await read('rows.json'),ledgerFile=path.join(dir,'completed.json'),ledger=await optional(ledgerFile,{completed:[]});
 const selected=selectApprovals(evidence,registry.candidates,mapping,ledger.completed,clock().getTime()),groups=new Map();
 for(const u of selected.updates){if(!groups.has(u.horseName))groups.set(u.horseName,[]);groups.get(u.horseName).push(u);}
 const chosen=[...groups].slice(0,10);const result={mode:apply?'apply':'offline-preview',dbReadAttempts:0,dbReads:0,dbWriteAttempts:0,dbWrites:0,dbErrors:0,changedReviews:0,selectedHorses:chosen.length,deferredHorses:Math.max(0,groups.size-10),skipped:selected.skipped,saved:[],stopped:null};
 if(!apply||!chosen.length)return result;
 if(!windowOpen(clock()))return {...result,stopped:'Scheduled-link window protected; no DB access'};
 const pauseFile=path.join(repoRoot,'maintenance/historical-review-links/db-write-pause.json');if((await optional(pauseFile,{})).paused)return {...result,stopped:'DB paused; no DB access'};
 // Interrupted writes must be reconciled from existing receipts before starting anything new.
 for(const n of await fs.readdir(dir))if(n.startsWith('run-')){const prior=await optional(path.join(dir,n,'result.json'),null);assert(prior?.finishedAt,'Interrupted prior run; inspect receipts before any DB access');}
 const lockFile=path.join(repoRoot,'.local/historical-review-links/queue.lock');await fs.mkdir(path.dirname(lockFile),{recursive:true});const lock=await fs.open(lockFile,'wx');
 let out;const started=clock().getTime();
 try{
  await lock.writeFile(JSON.stringify({pid:process.pid,task:'notion-grade-approvals',startedAt:clock().toISOString()}));
  out=await fs.mkdtemp(path.join(dir,'run-'));result.run=path.relative(repoRoot,out);result.startedAt=clock().toISOString();
  await fs.writeFile(path.join(out,'approval-evidence.json'),JSON.stringify(evidence,null,2),{flag:'wx'});await fs.writeFile(path.join(out,'plan.json'),JSON.stringify({updates:chosen.flatMap(([,u])=>u)},null,2),{flag:'wx'});await atomic(path.join(out,'result.json'),result);
  const base='https://firestore.googleapis.com/v1/projects/ma-racehorse-analysis/databases/(default)/documents';
  for(const [name,updates] of chosen){
   if(!windowOpen(clock())||clock().getTime()-started>8*60000){result.stopped='Run deadline/window reached';break;}
   if((await optional(pauseFile,{})).paused){result.stopped='DB pause set during run';break;}
   // Revalidate evidence age before each horse, without refreshing a stale checkbox snapshot locally.
   if(clock().getTime()-Date.parse(evidence.observedAt)>10*60000){result.stopped='Approval observation expired';break;}
   try{
    result.dbReadAttempts++;await atomic(path.join(out,'result.json'),result);const raw=await transport(base+'/horses/'+encodeURIComponent(name));result.dbReads++;
    const prefix=path.join(out,encodeURIComponent(name));await fs.writeFile(prefix+'.before.json.gz',gzipSync(JSON.stringify(raw)),{flag:'wx'});
    const p=prepareGrade(raw,updates);result.skipped.push(...p.skipped);
    if(p.write){
     if(!windowOpen(clock())||clock().getTime()-started>8*60000||clock().getTime()-Date.parse(evidence.observedAt)>10*60000||(await optional(pauseFile,{})).paused){result.stopped='Window/pause changed before write';break;}
     result.dbWriteAttempts++;await atomic(path.join(out,'result.json'),result);const response=await transport(base+':commit',{writes:[p.write]});result.dbWrites++;
     // Keep even an unexpected response for manual reconciliation; never retry an uncertain commit.
     await fs.writeFile(prefix+'.commit.json.gz',gzipSync(JSON.stringify({response,accepted:p.accepted,write:p.write})),{flag:'wx'});
     assert.equal(response.writeResults?.length,1);assert(Number.isFinite(Date.parse(response.commitTime)));
     for(const u of p.accepted){const saved={id:u.id,horseName:name,proposedGrade:u.proposedGrade,pageUrl:u.approval.pageUrl,commitTime:response.commitTime,receipt:path.relative(repoRoot,prefix+'.commit.json.gz')};result.saved.push(saved);ledger.completed.push(saved);}
     result.changedReviews+=p.accepted.length;await atomic(ledgerFile,ledger);
    }
    await atomic(path.join(out,'result.json'),result);
   }catch(e){result.dbErrors++;result.stopped={horseName:name,error:e.message};await atomic(pauseFile,{paused:true,stoppedAt:clock().toISOString(),reason:result.stopped,note:'Notion grade approval: first DB/receipt error; no automatic retry or reset.'});break;}
  }
  result.finishedAt=clock().toISOString();await atomic(path.join(out,'result.json'),result);return result;
 }finally{await lock.close();await fs.unlink(lockFile);}
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const arg=process.argv.indexOf('--evidence');assert(arg>=0,'Pass --evidence <connector-observation.json>');const evidence=JSON.parse(await fs.readFile(process.argv[arg+1],'utf8'));console.log(JSON.stringify(await run({evidence,apply:process.argv.includes('--apply')}),null,2));
}
