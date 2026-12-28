/* Score-only, read-only conditional ticket comparisons. No marks or scoring changes. */
(function(root){
 'use strict';
 const finite=x=>typeof x==='number'&&Number.isFinite(x),types={win:'単勝',place:'複勝',wide:'ワイド',quinella:'馬連'};
 const tied=(scores,n)=>scores.slice(0,n).some((v,i)=>i>0&&Math.abs(v-scores[i-1])<1e-9)||(scores.length>n&&Math.abs(scores[n-1]-scores[n])<1e-9);
 function wilson(k,n){if(!n)return null;const z=1.959963984540054,p=k/n,a=1+z*z/n,c=(p+z*z/(2*n))/a,h=z*Math.sqrt(p*(1-p)/n+z*z/(4*n*n))/a;return [Math.max(0,c-h),Math.min(1,c+h)];}
 function hit(type,ranks,finishes,field){const f=ranks.map(i=>finishes[i]);if(f.some(v=>!finite(v)))return false;if(type==='win')return f[0]===1;if(type==='place')return f[0]<= (field>=8?3:2);if(type==='wide')return f.every(v=>v<=3);return f.every(v=>v<=2)&&f.some(v=>v===1);}
 function analyze(input,reference,options={}){
  const target=options.targetPercent??100;if(!finite(target)||target<100||target>300)return {held:'目標回収率は100〜300%で指定してください。',tickets:[]};
  if(!/^20\d{6}$/.test(input.date||''))return {held:'比較対象の開催日を確認してください。',tickets:[]};
  if(reference?.schemaVersion!==1||!Array.isArray(reference.cases)||reference.engineVersion!==input.engineVersion)return {held:'この採点方式の比較資料はまだありません。',tickets:[]};
  if(input.standard===false)return {held:'重み・採点条件を変更したスコアは比較資料の対象外です。',tickets:[]};
  const cfg=reference.settings;
  if(!cfg||!['maxNeighbors','minNeighbors','minHits','maxDistance','maxFieldDifference','maxCoverageDifference','minCoverage','maxHorses'].every(k=>finite(cfg[k])))return {held:'比較資料の設定を確認できません。',tickets:[]};
  const rows=(input.horses||[]).filter(h=>finite(h.score)).map(h=>({...h})).sort((a,b)=>b.score-a.score||a.num-b.num),field=input.fieldSize;
  if(!Number.isInteger(field)||field<4||rows.length>field||new Set(rows.map(h=>h.num)).size!==rows.length)return {held:'出走頭数・馬番を確認してください。',tickets:[]};
  const coverage=rows.length/field,n=Math.min(cfg.maxHorses,rows.length);
  if(n<2||coverage<cfg.minCoverage)return {held:'評価済みが80%未満、または比較できる馬が不足しています。',tickets:[]};
  const scores=rows.map(h=>h.score);if(tied(scores,n))return {held:'候補順位に同点があり、順位対応を確定できないため判定保留です。',tickets:[]};
  const neighbors=reference.cases.filter(c=>c.id!==input.raceId&&(!input.date||c.date<input.date)&&c.scores.length>=n&&c.finishes.length>=n&&!tied(c.scores,n)&&Math.abs(c.fieldSize-field)<=cfg.maxFieldDifference&&(c.fieldSize>=8)===(field>=8)&&Math.abs(c.coverage-coverage)<=cfg.maxCoverageDifference).map(c=>{
   // Both the absolute scores and their distances from the leader define similarity.
   const distance=Math.sqrt(scores.slice(0,n).reduce((sum,s,i)=>sum+(s-c.scores[i])**2+((scores[0]-s)-(c.scores[0]-c.scores[i]))**2,0)/(2*n));return {...c,distance};
  }).filter(c=>c.distance<=cfg.maxDistance).sort((a,b)=>a.distance-b.distance||a.id.localeCompare(b.id)).slice(0,cfg.maxNeighbors);
  const tickets=[],make=(type,ranks)=>{
   const outcomes=neighbors.map(c=>Number(hit(type,ranks,c.finishes,c.fieldSize))),hits=outcomes.reduce((a,b)=>a+b,0),total=outcomes.length,probability=total?hits/total:null,interval=wilson(hits,total),supported=total>=cfg.minNeighbors&&hits>=cfg.minHits;
   const p=options.conservative?interval?.[0]:probability,requiredOdds=supported&&p>0? (Math.floor(target/100/p*10+1e-8)+1)/10:null;
   const nums=ranks.map(i=>rows[i].num),key=type+':'+nums.join('-'),value=options.odds?.[key],odds=value==null||value===''?null:Number(value),validOdds=finite(odds)&&odds>=1;
   const qualified=supported&&validOdds&&odds>=requiredOdds;
   tickets.push({key,type,label:types[type]+' '+nums.join('－'),nums,ranks,hits,total,probability,interval,supported,requiredOdds,odds:validOdds?odds:null,invalidOdds:odds!==null&&!validOdds,expectedReturnPercent:validOdds&&probability!=null?100*probability*odds:null,qualified,status:!supported?'推定不足':odds===null?'オッズ待ち':!validOdds?'入力を確認':qualified?'条件達成候補':'見送り候補',outcomes});
  };
  for(let i=0;i<n;i++){make('win',[i]);make('place',[i]);for(let j=i+1;j<n;j++){make('wide',[i,j]);make('quinella',[i,j]);}}
  return {held:null,method:reference.method,neighbors:neighbors.map(c=>({id:c.id,date:c.date,distance:c.distance})),coverage,tickets,targetPercent:target,conservative:!!options.conservative,dataThrough:reference.dataThrough};
 }
 function portfolios(analysis,{budget=600,maxTickets=3,objective='profit'}={}){
  if(analysis.held||!Number.isInteger(budget)||budget<100||budget%100||!Number.isInteger(maxTickets)||maxTickets<1||maxTickets>3)return [];
  const candidates=analysis.tickets.filter(t=>t.qualified).sort((a,b)=>b.expectedReturnPercent-a.expectedReturnPercent||a.key.localeCompare(b.key)).slice(0,12),sets=[];
  function evaluate(group){const unit=Math.floor(budget/100/group.length)*100;if(!unit)return;const amounts=group.map(()=>unit);amounts[0]+=budget-unit*group.length;const n=group[0].outcomes.length;let sum=0,profit=0,loss=0,any=0,variance=0;const returns=[];
   for(let i=0;i<n;i++){const paid=group.reduce((a,t,j)=>a+t.outcomes[i]*t.odds*amounts[j],0);returns.push(paid);sum+=paid;if(paid>budget+1e-8)profit++;if(paid<budget-1e-8)loss++;if(paid>0)any++;}
   const expected=sum/n;for(const paid of returns)variance+=(paid-expected)**2/n;
   sets.push({tickets:group.map((t,j)=>({key:t.key,label:t.label,amount:amounts[j]})),budget,expectedReturnPercent:100*expected/budget,profitPercent:100*profit/n,lossPercent:100*loss/n,hitPercent:100*any/n,returnSD:Math.sqrt(variance),sampleCount:n});
  }
  function visit(start,group){if(group.length)evaluate(group);if(group.length>=maxTickets)return;for(let i=start;i<candidates.length;i++)visit(i+1,[...group,candidates[i]]);}
  visit(0,[]);return sets.sort((a,b)=>(objective==='return'?b.expectedReturnPercent-a.expectedReturnPercent:b.profitPercent-a.profitPercent)||b.expectedReturnPercent-a.expectedReturnPercent||a.returnSD-b.returnSD).slice(0,3);
 }
 function lookup(input,catalog){
  if(catalog?.schemaVersion!==2||!Array.isArray(catalog.patterns)||catalog.engineVersion!==input.engineVersion)return {held:'この採点方式の分析済みパターンはまだありません。',tickets:[]};
  if(!/^20\d{6}$/.test(input.date||'')||input.date<=catalog.dataThrough)return {held:'この開催日より前の分析済み資料がないため、候補を表示できません。',tickets:[]};
  if(input.standard===false)return {held:'変更した採点条件に対応する分析済みパターンはまだありません。',tickets:[]};
  const cfg=catalog.settings,rows=(input.horses||[]).filter(h=>finite(h.score)).map(h=>({...h})).sort((a,b)=>b.score-a.score||a.num-b.num),field=input.fieldSize;
  if(!cfg||!finite(cfg.maxLookupDistance)||!Number.isInteger(field)||field<4||rows.length>field||new Set(rows.map(h=>h.num)).size!==rows.length)return {held:'出走データを確認できないため候補を表示できません。',tickets:[]};
  const coverage=rows.length/field,n=Math.min(cfg.maxHorses,rows.length),scores=rows.map(h=>h.score);
  if(n<2||coverage<cfg.minCoverage)return {held:'評価できている馬が少ないため、対応する購入候補は未確定です。',tickets:[]};
  if(tied(scores,n))return {held:'同点で順位対応を確定できないため、購入候補は未確定です。',tickets:[]};
  const matches=catalog.patterns.filter(p=>!p.held&&p.scores.length>=n&&Math.abs(p.fieldSize-field)<=cfg.maxFieldDifference&&(p.fieldSize>=8)===(field>=8)&&Math.abs(p.coverage-coverage)<=cfg.maxCoverageDifference).map(p=>{
   const distance=Math.sqrt(scores.slice(0,n).reduce((sum,v,i)=>sum+(v-p.scores[i])**2+((scores[0]-v)-(p.scores[0]-p.scores[i]))**2,0)/(2*n));return {pattern:p,distance};
  }).filter(p=>p.distance<=cfg.maxLookupDistance).sort((a,b)=>a.distance-b.distance||a.pattern.id.localeCompare(b.pattern.id));
  // Select by scores alone; never search for another pattern with better outcomes.
  const match=matches[0];if(!match)return {held:'このスコアの並びに対応する分析済みの購入候補はまだありません。',tickets:[]};
  const tickets=match.pattern.tickets.filter(t=>t.supported&&t.requiredOdds!=null&&t.ranks.every(r=>r<n)).map(t=>({...t,nums:t.ranks.map(r=>rows[r].num),horses:t.ranks.map(r=>({num:rows[r].num,name:rows[r].name||'',score:rows[r].score,gap:scores[0]-rows[r].score})),label:types[t.type]+' '+t.ranks.map(r=>rows[r].num).join('－')}));
  return {held:tickets.length?null:'対応パターンはありますが、購入条件を示すための事例数が不足しています。',tickets,patternId:match.pattern.id,patternScores:match.pattern.scores,matchDistance:match.distance,dataThrough:catalog.dataThrough,sampleCount:match.pattern.neighbors.length,targetPercent:catalog.targetPercent};
 }
 const api={analyze,portfolios,hit,wilson,lookup};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.TicketAdvisorModel=api;
})(typeof window==='undefined'?globalThis:window);
