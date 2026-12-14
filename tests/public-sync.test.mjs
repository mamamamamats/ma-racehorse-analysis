import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {deltaQuery,merge,meter} from '../scripts/public-sync-core.mjs';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
test('delta pagination uses timestamp AND document name, overlapping cutoff, and exclusive cursor',()=>{
 const cursor={name:'projects/p/databases/(default)/documents/horses/H',fields:{archiveUpdatedAt:{timestampValue:'2026-12-14T00:00:00Z'}}};
 const q=deltaQuery('horses','2026-12-14T00:00:00Z',cursor).structuredQuery;
 assert.equal(q.where.fieldFilter.value.timestampValue,'2026-12-13T23:59:00.000Z');
 assert.deepEqual(q.orderBy.map(x=>x.field.fieldPath),['archiveUpdatedAt','__name__']);assert.equal(q.startAt.before,false);assert.equal(q.startAt.values[1].referenceValue,cursor.name);
});
test('deletions remove older records but not a recreated document, and delta replaces by ID',()=>{
 const d={collection:'horses',id:'H',deletedAt:'2026-12-14T01:00:00Z'};
 assert.deepEqual(merge('horses',[{name:'H'}],[],[d]),[]);
 assert.equal(merge('horses',[{name:'H'}],[{_docId:'H',name:'H',archiveUpdatedAt:'2026-12-14T02:00:00Z'}],[d]).length,1);
});
test('read meter distinguishes actual returned docs from minimum-read queries',()=>{const m=meter();m.record('horses',0,{query:true});m.record('meta',0,{missing:true});m.record('horses',3,{query:true});assert.equal(m.returnedDocuments,3);assert.equal(m.emptyQueries,1);assert.equal(m.missingDocuments,1);assert.equal(m.requests,3);});
test('offline full initialization, shared days, delta run, report, quota failure and no-DB default',async()=>{
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),'sync-test-')),repo=path.join(dir,'repo'),bin=path.join(dir,'bin'),fixture=path.join(dir,'fixture.json'),log=path.join(dir,'requests.jsonl');
 const python=execFileSync('python',['-c','import sys;print(sys.executable)'],{encoding:'utf8'}).trim();
 try{
  await fs.mkdir(repo);await fs.mkdir(bin);await fs.cp(path.join(root,'scripts'),path.join(repo,'scripts'),{recursive:true});
  for(const name of ['running-style-model.js'])await fs.copyFile(path.join(root,name),path.join(repo,name));
  await fs.mkdir(path.join(repo,'prediction-data'));
  const source={horses:[{_docId:'H',name:'H',races:[]}],raceDays:[{_docId:'D',id:'D',date:'2026-12-13',venues:[]}],predictions:[{_docId:'P',raceId:'R'}],raceResults:[{_docId:'R',raceId:'R'}],raceReviews:[{_docId:'V',raceId:'R'}],meta:{}};
  await fs.writeFile(fixture,JSON.stringify({source}));
  const master=path.join(dir,'master.json');await fs.writeFile(master,JSON.stringify({version:1,exportedAt:'2026-12-13T00:00:00Z',horses:source.horses,raceDays:source.raceDays,memos:[]}));
  execFileSync(python,['-c',"import zipfile,sys;z=zipfile.ZipFile(sys.argv[2],'w');z.write(sys.argv[1],'keiba-data.json');z.close()",master,path.join(repo,'keiba-data.json.zip')]);
  const sourcePath=path.join(dir,'source.json');await fs.writeFile(sourcePath,JSON.stringify(source));
  execFileSync(process.execPath,[path.join(repo,'scripts/export-prediction-data.mjs'),'--source-json',sourcePath]);
  const shim=`#!${python}\nimport sys,os,json,urllib.parse\nif len(sys.argv)==5 and 'sys.stdin=open' in sys.argv[2]:\n p=json.load(open(sys.argv[3]));f=json.load(open(os.environ['SYNC_FIXTURE']));url=p['url'];name=url.split('/documents/')[-1].split('?')[0];body=p['body']\n if body:name=body['structuredQuery']['from'][0]['collectionId']\n with open(os.environ['SYNC_LOG'],'a') as out:out.write(json.dumps({'name':name,'body':body})+'\\n')\n def enc(v):\n  if v is None:return {'nullValue':None}\n  if isinstance(v,list):return {'arrayValue':{'values':[enc(x) for x in v]}}\n  if isinstance(v,dict):return {'mapValue':{'fields':{k:enc(x) for k,x in v.items()}}}\n  return {'timestampValue' if isinstance(v,str) and 'T' in v and v.endswith('Z') else 'stringValue':v}\n def doc(d):return {'name':'projects/p/databases/(default)/documents/'+name+'/'+d['_docId'],'fields':{k:enc(v) for k,v in d.items() if k!='_docId'}}\n if f.get('fail'):print(json.dumps({'status':429,'error':'Quota exceeded.'}));sys.exit()\n if name.startswith('meta/'):print(json.dumps({'status':200,'data':{'name':url,'fields':{}}}));sys.exit()\n rows=f['source'][name]\n if body:\n  since=body['structuredQuery']['where']['fieldFilter']['value']['timestampValue'];rows=[d for d in rows if d.get('archiveUpdatedAt','')>=since];rows.sort(key=lambda d:(d['archiveUpdatedAt'],d['_docId']));cursor=body['structuredQuery'].get('startAt');rows=[d for d in rows if not cursor or (d['archiveUpdatedAt'],d['_docId'])>(cursor['values'][0]['timestampValue'],cursor['values'][1]['referenceValue'].split('/')[-1])];data=[{'document':doc(d)} for d in rows[:body['structuredQuery']['limit']]]\n else:data={'documents':[doc(d) for d in rows]}\n print(json.dumps({'status':200,'data':data}))\nelse:os.execv(${JSON.stringify(python)},[${JSON.stringify(python)}]+sys.argv[1:])\n`;
  await fs.writeFile(path.join(bin,'python'),shim,{mode:0o755});const env={...process.env,PATH:bin+path.delimiter+process.env.PATH,SYNC_FIXTURE:fixture,SYNC_LOG:log};
  const run=(report,...extra)=>execFileSync(process.execPath,[path.join(repo,'scripts/sync-public-data.mjs'),'--root',repo,'--execute','--report',report,...extra],{env,encoding:'utf8'});
  const first=path.join(dir,'first.json');run(first);const a=JSON.parse(await fs.readFile(first));assert.equal(a.mode,'full');assert.equal(a.reductionDocuments,1);
  let calls=(await fs.readFile(log,'utf8')).trim().split('\n').map(JSON.parse);assert.equal(calls.filter(x=>x.name==='raceDays').length,1);
  source.horses.push({_docId:'K',name:'K',races:[],archiveUpdatedAt:new Date().toISOString()});await fs.writeFile(fixture,JSON.stringify({source}));await fs.writeFile(log,'');
  const second=path.join(dir,'second.json');run(second);const b=JSON.parse(await fs.readFile(second));assert.equal(b.mode,'delta');assert.equal(b.collections.horses.after,2);assert.equal(b.collections.horses.received,1);assert.equal(b.reads.emptyQueries,4);assert.ok(b.reductionDocuments>0);
  calls=(await fs.readFile(log,'utf8')).trim().split('\n').map(JSON.parse);assert.equal(calls.filter(x=>x.name==='raceDays').length,1);assert.ok(calls.filter(x=>!x.name.startsWith('meta/')).every(x=>x.body));
  const stamp=new Date().toISOString();for(let i=0;i<301;i++)source.horses.push({_docId:'X'+String(i).padStart(3,'0'),name:'X'+String(i).padStart(3,'0'),races:[],archiveUpdatedAt:stamp});
  await fs.writeFile(fixture,JSON.stringify({source}));await fs.writeFile(log,'');const paged=path.join(dir,'paged.json');run(paged);const pg=JSON.parse(await fs.readFile(paged));assert.equal(pg.mode,'delta');assert.equal(pg.collections.horses.after,303);assert.equal(pg.reads.byCollection.horses.requests,2);
  const before=await fs.readFile(path.join(repo,'prediction-data/sync-state.json'));const zipBefore=await fs.readFile(path.join(repo,'keiba-data.json.zip'));await fs.writeFile(fixture,JSON.stringify({fail:true}));await fs.writeFile(log,'');
  const failed=path.join(dir,'failed.json');assert.throws(()=>run(failed));assert.deepEqual(await fs.readFile(path.join(repo,'prediction-data/sync-state.json')),before);assert.deepEqual(await fs.readFile(path.join(repo,'keiba-data.json.zip')),zipBefore);assert.equal(JSON.parse(await fs.readFile(failed)).reads.requests,1);
  await fs.writeFile(log,'');execFileSync(process.execPath,[path.join(repo,'scripts/sync-public-data.mjs')],{env});assert.equal(await fs.readFile(log,'utf8'),'');
 }finally{await fs.rm(dir,{recursive:true,force:true});}
});
