const fs=require('fs'),zlib=require('zlib'),path=require('path'),C=require('../../../race-competition-model.js');
const records=JSON.parse(zlib.gunzipSync(fs.readFileSync(__dirname+'/horse-ledger.json.gz'))),catalog=JSON.parse(fs.readFileSync(path.resolve(__dirname,'../../../ticket-advisor-catalog.json'))),rows=[],policies=[];
for(const rec of records){
 const model=catalog.competitionModels[rec.engine];if(model.status!=='fitted')continue;
 const input={date:'20261229',engineVersion:rec.engine,standard:true,fieldSize:rec.fieldSize,horses:rec.runners},d=C.distribution(input,model),q=C.recommend(input,catalog);if(d.held)throw Error(d.held);
 const sum=a=>a.reduce((x,y)=>x+y,0);if(Math.abs(sum(d.win)-1)>1e-9||Math.abs(sum([...d.trio.values()])-1)>1e-9)throw Error('Probability normalization failed');
 const actual=rec.runners.filter(h=>h.finish<=3).map(h=>h.num),scored=new Set(rec.horses.map(h=>h.num)),ranks=new Map(rec.horses.map(h=>[h.num,h.rank])),missingTop3=actual.some(n=>!scored.has(n)),tailTop3=!missingTop3&&actual.some(n=>ranks.get(n)>5);
 rows.push({raceId:rec.raceId,engine:rec.engine,field:rec.fieldSize,scored:scored.size,unknownWinMass:d.unknownWinProbability,winSum:sum(d.win),winProbabilities:d.win,trioSum:sum([...d.trio.values()]),trioCandidates:q.tickets.filter(t=>t.type==='trio').length,tailTrioCandidates:q.tickets.filter(t=>t.type==='trio'&&t.includesLowerRank).length,missingTop3,tailTop3});
 if(actual.length!==3||new Set(rec.runners.filter(h=>h.finish<=3).map(h=>h.finish)).size!==3)continue;
 for(const n of [3,5,8,99]){
  const hs=rec.horses,cut=hs[Math.min(n,hs.length)-1].score,nums=hs.filter(h=>h.score>=cut-1e-8).map(h=>h.num),tickets=nums.length<3?0:nums.length*(nums.length-1)*(nums.length-2)/6,hit=actual.length===3&&actual.every(n=>nums.includes(n)),paid=rec.payouts?.types?.trio,confirmed=paid?.confirmed===true&&Array.isArray(paid.payouts),payout=confirmed&&hit?paid.payouts.filter(p=>p.numbers.length===3&&p.numbers.every(n=>nums.includes(n))).reduce((s,p)=>s+p.yen,0):0;
  policies.push({engine:rec.engine,raceId:rec.raceId,topN:n===99?'all':n,tickets,stake:tickets*100,hit,confirmed,payout:confirmed?payout:null,fits1000:tickets*100<=1000});
 }
}
const summary={mode:'same-data descriptive replay; no prospective EV claim',races:rows.length,engines:{},policies:[],dbReads:0,dbWrites:0};
for(const e of [...new Set(rows.map(r=>r.engine))]){const r=rows.filter(r=>r.engine===e);summary.engines[e]={races:r.length,missingTop3:r.filter(x=>x.missingTop3).length,top3IncludesRank6plus:r.filter(x=>x.tailTop3).length,maxTailTrioCandidates:Math.max(...r.map(x=>x.tailTrioCandidates)),maxWinSumError:Math.max(...r.map(x=>Math.abs(x.winSum-1)))};
 for(const n of [3,5,8,'all']){const p=policies.filter(x=>x.engine===e&&x.topN===n),paid=p.filter(x=>x.confirmed&&x.tickets),stake=paid.reduce((s,x)=>s+x.stake,0),returns=paid.reduce((s,x)=>s+x.payout,0);summary.policies.push({engine:e,topN:n,races:p.length,coveredTop3:p.filter(x=>x.hit).length,settledRaces:paid.length,stakeYen:stake,returnYen:returns,ROI:stake?100*returns/stake:null,maxTickets:Math.max(...p.map(x=>x.tickets)),budget1000Fits:p.filter(x=>x.fits1000).length});}
}
fs.writeFileSync(__dirname+'/whole-field-audit.json',JSON.stringify({summary,rows},null,2)+'\n');fs.writeFileSync(__dirname+'/expansion-ledger.json.gz',zlib.gzipSync(JSON.stringify(policies)));console.log(JSON.stringify(summary,null,2));
