/* Offline compilation. The app only matches these already analyzed patterns. */
const fs=require('node:fs'),crypto=require('node:crypto'),path=require('node:path');
const root=path.resolve(__dirname,'../../..'),M=require(path.join(root,'ticket-advisor-model.js')),bytes=fs.readFileSync(path.join(root,'ticket-advisor-reference.json')),reference=JSON.parse(bytes),cutoff=reference.dataThrough,nextDay=new Date(Date.UTC(Number(cutoff.slice(0,4)),Number(cutoff.slice(4,6))-1,Number(cutoff.slice(6,8))+1)),date=nextDay.toISOString().slice(0,10).replaceAll('-','');
const patterns=reference.cases.map(c=>{
 const input={raceId:c.id,date,engineVersion:reference.engineVersion,fieldSize:c.fieldSize,standard:true,horses:c.scores.map((score,i)=>({score,num:i+1}))},a=M.analyze(input,reference,{targetPercent:100,conservative:false});
 return {id:c.id,fieldSize:c.fieldSize,coverage:c.coverage,scores:c.scores.slice(0,5),held:a.held,neighbors:a.neighbors||[],tickets:a.tickets.map(t=>({type:t.type,ranks:t.ranks,hits:t.hits,total:t.total,probability:t.probability,interval:t.interval,supported:t.supported,requiredOdds:t.requiredOdds}))};
});
const catalog={schemaVersion:2,engineVersion:reference.engineVersion,dataThrough:reference.dataThrough,method:'precomputed-score-pattern-lookup-v1',sourceSha256:crypto.createHash('sha256').update(bytes).digest('hex'),settings:{...reference.settings,maxLookupDistance:.5},targetPercent:100,conservative:false,patterns};
fs.writeFileSync(path.join(root,'ticket-advisor-catalog.json'),JSON.stringify(catalog)+'\n');
fs.writeFileSync(path.join(__dirname,'catalog-audit.json'),JSON.stringify({patterns:patterns.length,structurallyHeld:patterns.filter(x=>x.held).length,withSupportedTickets:patterns.filter(x=>x.tickets.some(t=>t.supported)).length,allSelfExcluded:patterns.every(x=>x.neighbors.every(n=>n.id!==x.id)),analysisDuringBuildOnly:true,dbReads:0,dbWrites:0},null,2)+'\n');console.log('Compiled',patterns.length,'pre-analyzed profiles');
