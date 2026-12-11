// Apply only today's four immutable batches. No old held-horse retries.
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {main, request, atomic} from '../../../../scripts/apply-historical-review-links.mjs';
import M from '../../../../historical-review-matcher.js';
import L from '../../../../horse-review-link.js';

const root = fileURLToPath(new URL('../../../../', import.meta.url));
const out = path.dirname(fileURLToPath(import.meta.url));
const start = Date.parse('2026-12-11T07:30:00Z');
const deadline = Date.parse('2026-12-11T07:50:00Z');
const applying = process.argv.includes('--apply');
const pausePath = path.join(root, 'maintenance/historical-review-links/db-write-pause.json');
const registry = JSON.parse(await fs.readFile(path.join(root, 'maintenance/historical-review-links/batches.json')));
const batches = registry.batches.filter(b => ['batch-081', 'batch-082', 'batch-083', 'batch-084'].includes(b.id));
if (batches.length !== 4) throw Error('Missing expected batches');
const horses = new Set();
let reviews = 0;
for (const b of batches) {
  const raw = await fs.readFile(path.join(root, b.plan));
  if (createHash('sha256').update(raw).digest('hex') !== b.sha256) throw Error('Plan hash mismatch');
  const histories = JSON.parse(await fs.readFile(path.join(root, path.dirname(b.plan), 'official-histories.json')));
  for (const u of JSON.parse(raw).updates) {
    const h = histories.find(h => h.name === u.horseName);
    const r = M.match(u.original, h, [{...u.raceRef, name: u.raceRef.raceName, raceId: u.raceId}]);
    if (!h?.complete || h.url !== u.verification.url || r.status !== 'confirmed' || r.official.date !== u.verification.officialDate || r.official.finish !== u.verification.officialFinish || L.contradictions(u.original, {raceRef:u.raceRef}).length) throw Error('Official evidence mismatch');
    horses.add(u.horseName);
    reviews++;
  }
}
if (reviews !== 40 || horses.size !== 15) throw Error('Unexpected target size');
if (!applying) {
  console.log(JSON.stringify({mode:'offline-preview', batches:batches.map(b=>b.id), reviews, horses:horses.size, dbReads:0, dbWrites:0}));
  process.exit(0);
}
if (Date.now() < start || Date.now() >= deadline) throw Error('Outside authorized 16:30–16:50 JST window');
if (JSON.parse(await fs.readFile(pausePath)).paused) throw Error('DB pause flag active');
// Never overwrite a previous invocation's log or repeat an ambiguous result.
const log = await fs.open(path.join(out, 'invocation.json'), 'wx');
await log.writeFile(JSON.stringify({startedAt:new Date().toISOString(), batches:batches.map(b=>b.id)}));
await log.close();
const lockPath = path.join(root, '.local/historical-review-links/queue.lock');
await fs.mkdir(path.dirname(lockPath), {recursive:true});
const lock = await fs.open(lockPath, 'wx');
await lock.writeFile(JSON.stringify({pid:process.pid, startedAt:new Date().toISOString(), task:'20261211-1630'}));
const result = {startedAt:new Date().toISOString(), readAttempts:0, writeAttempts:0, successfulReads:0, successfulWrites:0, dbErrors:0, stopped:null, results:[]};
const transport = async (url, payload) => {
  if (result.stopped || Date.now() >= deadline) throw Error('DB deadline or stop reached');
  const write = !!payload;
  if (write) result.writeAttempts++; else result.readAttempts++;
  if (result.readAttempts > 15 || result.writeAttempts > 15) throw Error('Small target budget exceeded');
  await atomic(path.join(out, 'execution.json'), result);
  try {
    const response = await request(url, payload);
    if (write) result.successfulWrites++; else result.successfulReads++;
    await atomic(path.join(out, 'execution.json'), result);
    return response;
  } catch (e) {
    result.dbErrors++;
    result.stopped = {error:e.message, at:new Date().toISOString()};
    await atomic(pausePath, {paused:true, stoppedAt:new Date().toISOString(), reason:result.stopped, note:'No further DB calls or retries; retain prepared work.'});
    await atomic(path.join(out, 'execution.json'), result);
    throw e;
  }
};
try {
  for (const b of batches) {
    if (result.stopped || Date.now() >= deadline) break;
    const r = await main(['--plan', path.join(root,b.plan), '--backup-dir', path.join(root,path.dirname(b.checkpoint)), '--limit-horses','15','--apply'], transport);
    result.results.push({batch:b.id,...r});
    if (r.stopped) { result.stopped = r.stopped; break; }
  }
} finally {
  result.finishedAt = new Date().toISOString();
  await atomic(path.join(out, 'execution.json'), result);
  await lock.close();
  await fs.unlink(lockPath);
}
console.log(JSON.stringify(result,null,2));
if (result.stopped) process.exitCode = 1;
