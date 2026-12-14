#!/usr/bin/env node
// Read-only exporter. POST is used solely for Firestore runQuery, never for writes.
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {collections,sha,document,id,merge,deltaQuery,meter} from './public-sync-core.mjs';
const execute=promisify(execFile),args=process.argv.slice(2);
const option=(k,d)=>args.includes(k)?args[args.indexOf(k)+1]:d;
if(!args.includes('--execute')){console.log('No DB access. To run at the scheduled time: node scripts/sync-public-data.mjs --execute [--full] [--report PATH]');process.exit(0);}
const root=path.resolve(option('--root',path.join(path.dirname(fileURLToPath(import.meta.url)),'..'))),archive=path.join(root,'prediction-data');
const startedAt=new Date().toISOString(),stats=meter(),base='https://firestore.googleapis.com/v1/projects/ma-racehorse-analysis/databases/(default)/documents';
const reportPath=path.resolve(option('--report',path.join(root,'maintenance/public-data-sync',startedAt.replace(/[:.]/g,'-')+'.json')));
const report={schemaVersion:1,startedAt,status:'started',firestoreWrites:0,measurement:'Observed returned documents and requests; not billed reads. Empty queries/missing docs may cost a minimum read; index reads and other clients are excluded.'};
let temp;
async function request(url,name,body){
 // No automatic retry, including quota failures. Always preserve error details.
 const py="import urllib.request,urllib.error,json,sys\np=json.load(sys.stdin);req=urllib.request.Request(p['url'],data=json.dumps(p['body']).encode() if p['body'] is not None else None,headers={'Content-Type':'application/json'})\ntry:\n r=urllib.request.urlopen(req,timeout=45);print(json.dumps({'status':r.status,'data':json.load(r)}))\nexcept urllib.error.HTTPError as e:print(json.dumps({'status':e.code,'error':e.read().decode()}))";
 // Use a file argument rather than a shell or argv containing large query bodies.
 report.attemptedRequests=(report.attemptedRequests||0)+1;const input=path.join(temp,'request.json');await fs.writeFile(input,JSON.stringify({url,body:body??null}));
 const wrapper="import runpy,sys;sys.stdin=open(sys.argv[1]);exec(sys.argv[2])";
 const {stdout}=await execute('python',['-c',wrapper,input,py],{maxBuffer:64*1024*1024,timeout:50000});const res=JSON.parse(stdout);
 if(res.status===404){stats.record(name,0,{missing:true});return null;}
 if(res.status<200||res.status>=300){stats.record(name,0);throw Error(`Firestore HTTP ${res.status}: ${res.error}`);}
 return res.data;
}
async function read(name,since){
 const rows=[];let cursor=null,token=null;
 do{
  if(since){const response=await request(base+':runQuery',name,deltaQuery(name,since,cursor));const docs=(response||[]).filter(x=>x.document).map(x=>x.document);stats.record(name,docs.length,{query:true});rows.push(...docs.map(document));if(docs.length<300)break;const next=docs.at(-1);if(next.name===cursor?.name)throw Error('Repeated delta cursor');cursor=next;}
  else{const params=new URLSearchParams({pageSize:'300',orderBy:'__name__'});if(token)params.set('pageToken',token);const response=await request(base+'/'+name+'?'+params,name);if(!response)throw Error('Missing collection '+name);const docs=response.documents||[];stats.record(name,docs.length,{query:true});rows.push(...docs.map(document));token=response.nextPageToken;if(!token)break;}
 }while(true);
 return rows;
}
async function readArchive(manifest){const out={};for(const f of manifest.files){const b=await fs.readFile(path.join(archive,f.path));if(sha(b)!==f.sha256||b.length!==f.bytes)throw Error('Invalid archive '+f.path);if(f.collection==='meta')continue;const p=JSON.parse(b);if(p.documents.length!==f.count)throw Error('Invalid count '+f.path);(out[f.collection]??=[]).push(...p.documents);}for(const name of collections.filter(x=>x!=='horses'))if((out[name]||[]).length!==manifest.counts[name])throw Error('Invalid baseline '+name);return out;}
try{
 temp=await fs.mkdtemp(path.join(path.dirname(root),'.public-sync-'));
 const zipPath=path.join(root,'keiba-data.json.zip'),zip=await fs.readFile(zipPath);
 const {stdout}=await execute('python',['-c',"import zipfile,sys;z=zipfile.ZipFile(sys.argv[1]);assert z.testzip() is None;print(z.read('keiba-data.json').decode())",zipPath],{maxBuffer:512*1024*1024});
 const oldMaster=JSON.parse(stdout),manifest=JSON.parse(await fs.readFile(path.join(archive,'manifest.json'),'utf8')),old=await readArchive(manifest);
 let state=null;try{state=JSON.parse(await fs.readFile(path.join(archive,'sync-state.json'),'utf8'));}catch(e){if(e.code!=='ENOENT')throw e;}
 // Initialize/reconcile periodically to catch legacy writes without a timestamp and unlogged deletes.
 const valid=state?.schemaVersion===1&&Number.isFinite(Date.parse(state.startedAt))&&Number.isFinite(Date.parse(state.lastFullAt))&&Array.isArray(state.horseIds)&&Array.isArray(state.raceDays)&&state.masterSha256===sha(zip)&&state.generation===manifest.generation;
 const full=args.includes('--full')||!valid||Date.parse(startedAt)-Date.parse(state.lastFullAt)>7*86400000;
 report.mode=full?'full':'delta';report.reason=args.includes('--full')?'explicit full':!valid?'initialize or baseline changed':full?'weekly reconciliation':'checkpoint valid';
 old.horses=oldMaster.horses.map(h=>({...h,_docId:h.name}));
 if(!full){const known=new Set(state.horseIds);old.horses=old.horses.filter(h=>known.has(id('horses',h)));}
 if(!full)old.raceDays=state.raceDays;
 // Read small meta first: abort before large reads if quota is already exhausted.
 const meta={};for(const name of ['publicWeeklyReport','publicConditionTraits','syncInfo','dataArchiveDeletions']){const d=await request(base+'/meta/'+name,'meta');if(d){stats.record('meta',1);meta[name]=document(d);}}
 const deletions=Object.values(meta.dataArchiveDeletions?.entries||{}),source={meta};
 report.collections={};
 for(const name of collections){
  const delta=await read(name,full?null:state.startedAt);
  source[name]=full?delta:merge(name,old[name]||[],delta,deletions);
  if((old[name]||[]).length&&source[name].length<(old[name].length*0.8))throw Error(`${name} dropped by more than 20%; inspect before publishing`);
  report.collections[name]={before:(old[name]||[]).length,after:source[name].length,received:delta.length};
 }
 // Keep historical local-only records in the master; archives use the raw DB set above.
 const clean=d=>Object.fromEntries(Object.entries(d).filter(([k])=>k!=='_docId'));
 const master={...oldMaster,exportedAt:startedAt,
  horses:merge('horses',oldMaster.horses,source.horses,deletions).filter(h=>h.name&&h.deleted!==true).map(clean),
  raceDays:merge('raceDays',oldMaster.raceDays,source.raceDays,deletions).map(clean)};
 // Full scans also remove previously authoritative records that are now absent, not legacy-only data.
 if(full&&valid)for(const [name,key]of [['horses','name'],['raceDays','id']]){const known=new Set(name==='horses'?state.horseIds:state.raceDays.map(d=>id(name,d))),live=new Set(source[name].map(d=>id(name,d)));master[name]=master[name].filter(d=>!known.has(d[key])||live.has(d[key]));}
 const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const masterChanged=!same({...oldMaster,exportedAt:null},{...master,exportedAt:null});
 const sourcePath=path.join(temp,'source.json');await fs.writeFile(sourcePath,JSON.stringify(source));
 // All DB reads completed before writing published files. Both outputs reuse precisely the same source.
 const staged=path.join(temp,'prediction-data');await fs.cp(archive,staged,{recursive:true});
 const {stdout:summary}=await execute(process.execPath,[path.join(root,'scripts/export-prediction-data.mjs'),'--source-json',sourcePath,'--out',staged],{maxBuffer:1024*1024});
 const nextManifest=JSON.parse(await fs.readFile(path.join(staged,'manifest.json'),'utf8'));
 let nextZip=zip;
 if(masterChanged){const masterPath=path.join(temp,'keiba-data.json'),newZip=path.join(temp,'keiba-data.json.zip');await fs.writeFile(masterPath,JSON.stringify(master,null,2)+'\n');await execute('python',['-c',"import zipfile,sys;z=zipfile.ZipFile(sys.argv[2],'w',zipfile.ZIP_DEFLATED,compresslevel=9);z.write(sys.argv[1],'keiba-data.json');z.close();assert zipfile.ZipFile(sys.argv[2]).testzip() is None",masterPath,newZip]);nextZip=await fs.readFile(newZip);}
 // One shared watermark, advanced only after every collection and archive generation succeeded.
 const nextState={schemaVersion:1,startedAt,lastFullAt:full?startedAt:state.lastFullAt,masterSha256:sha(nextZip),generation:nextManifest.generation,horseIds:source.horses.map(d=>id('horses',d)),raceDays:source.raceDays};
 await fs.writeFile(path.join(staged,'sync-state.json'),JSON.stringify(nextState)+'\n');
 await fs.writeFile(zipPath,nextZip);await fs.rm(archive,{recursive:true});await fs.rename(staged,archive);
 report.status='success';report.masterChanged=masterChanged;report.archiveChanged=nextManifest.generation!==manifest.generation;
 // A counterfactual at the SAME returned snapshot, not a second database fetch.
 report.previousFullExportDocuments=source.horses.length+2*source.raceDays.length+source.predictions.length+source.raceResults.length+source.raceReviews.length+Object.keys(meta).length;
 report.reductionDocuments=report.previousFullExportDocuments-stats.returnedDocuments;
 report.reductionPercent=100*report.reductionDocuments/report.previousFullExportDocuments;
 report.minimumDocumentReadEstimate=stats.returnedDocuments+stats.emptyQueries+stats.missingDocuments;
 report.archiveSummary=JSON.parse(summary.trim());
}catch(e){report.status='failed';report.error=e.message;process.exitCode=1;}
finally{report.finishedAt=new Date().toISOString();report.reads=stats;await fs.mkdir(path.dirname(reportPath),{recursive:true});await fs.writeFile(reportPath,JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report,null,2));if(temp)await fs.rm(temp,{recursive:true,force:true});}
