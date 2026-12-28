// Archived run orchestration; fixed date and completed checkpoints prevent replay.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {main,request,atomic} from '../../../../scripts/apply-historical-review-links.mjs';
const base='maintenance/historical-review-links',out=base+'/daily-maintenance/20261228-1630',pausePath=base+'/db-write-pause.json',lockPath='.local/historical-review-links/queue.lock';
const registry=JSON.parse(await fs.readFile(base+'/batches.json'));
const selected=registry.batches.filter(b=>['batch-105','batch-106','batch-107'].includes(b.id));
for(const b of selected){if(createHash('sha256').update(await fs.readFile(b.plan)).digest('hex')!==b.sha256)throw Error('Hash mismatch');}
const summary={startedAt:new Date().toISOString(),selectedBatches:selected.map(b=>b.id),maxHorses:5,attemptedReads:0,attemptedWrites:0,results:[],stopped:null};
let lock;
try{
 if(JSON.parse(await fs.readFile(pausePath)).paused)throw Error('Paused');
 const now=Date.now();if(now<Date.parse('2026-12-28T07:30:00Z')||now>=Date.parse('2026-12-28T07:48:00Z'))throw Error('Outside safe window');
 lock=await fs.open(lockPath,'wx');await lock.writeFile(JSON.stringify({pid:process.pid,startedAt:summary.startedAt,task:'20261228-1630',batches:summary.selectedBatches}));
 const transport=async(url,payload)=>{
  if(Date.now()>=Date.parse('2026-12-28T07:48:00Z'))throw Error('Time guard: no new DB operation');
  if(JSON.parse(await fs.readFile(pausePath)).paused)throw Error('Pause guard');
  if(payload)summary.attemptedWrites++;else summary.attemptedReads++;
  if(summary.attemptedReads>5||summary.attemptedWrites>5)throw Error('Budget exceeded');
  await atomic(out+'/run.json',summary);
  return request(url,payload);
 };
 for(const b of selected){
  const result=await main(['--plan',b.plan,'--backup-dir',path.dirname(b.checkpoint),'--limit-horses','5','--apply'],transport);
  summary.results.push({batch:b.id,...result});await atomic(out+'/run.json',summary);
  if(result.stopped){summary.stopped=result.stopped;await atomic(pausePath,{paused:true,stoppedAt:new Date().toISOString(),batch:b.id,reason:result.stopped,note:'No retries. Inspect receipts before resuming.'});break;}
 }
}catch(e){summary.stopped={error:e.message};if(summary.attemptedReads||summary.attemptedWrites)await atomic(pausePath,{paused:true,stoppedAt:new Date().toISOString(),reason:summary.stopped,note:'No retries. Inspect receipts before resuming.'});process.exitCode=1;}
finally{summary.finishedAt=new Date().toISOString();await atomic(out+'/run.json',summary);if(lock){await lock.close();await fs.unlink(lockPath);}console.log(JSON.stringify(summary,null,2));}
