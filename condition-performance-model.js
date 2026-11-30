/* Descriptive associations from frozen prediction scores, never live re-scoring. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.ConditionPerformanceModel=api;})(globalThis,()=>{
 'use strict';const KEYS=['score','baseScore','bonusScore','overall','venue','distance','condition','form','lap'];
 const number=v=>typeof v==='number'&&Number.isFinite(v)?v:null;
 const stat=xs=>{xs=xs.filter(x=>x!=null);return {count:xs.length,average:xs.length?xs.reduce((a,b)=>a+b,0)/xs.length:null};};
 function summarize(rows){const records=[],seen=new Set();let races=0,excludedF=0,missingSnapshot=0;
  for(const row of rows){if(!row.outcome?.complete||!row.prediction)continue;const id=row.raceId||row.prediction.raceId;if(!id||seen.has(id))continue;seen.add(id);races++;const used=new Set();for(const result of row.result?.horses||[]){const num=Number(result.num),finish=Number(result.finish);if(used.has(num)||!Number.isInteger(finish)||finish<1||['取消','中止','除外'].includes(result.status))continue;used.add(num);if(row.actualByNum?.[num]?.postRaceEval==='F'){excludedF++;continue;}const saved=row.prediction.horses?.find(h=>Number(h.num)===num);if(!saved){missingSnapshot++;continue;}records.push({good:finish<=3,values:Object.fromEntries(KEYS.map(k=>[k,number(['score','baseScore','bonusScore'].includes(k)?saved[k]:saved.factors?.[k])]))});}}
  const factors=KEYS.map(key=>{const good=stat(records.filter(r=>r.good).map(r=>r.values[key])),other=stat(records.filter(r=>!r.good).map(r=>r.values[key]));return {key,good,other,difference:good.average!=null&&other.average!=null?good.average-other.average:null,available:records.filter(r=>r.values[key]!=null).length};});
  const bands=[[-Infinity,2,'2点未満'],[2,3,'2〜3点未満'],[3,4,'3〜4点未満'],[4,5,'4〜5点未満'],[5,Infinity,'5点以上']].map(([lo,hi,label])=>{const xs=records.filter(r=>r.values.score!=null&&r.values.score>=lo&&r.values.score<hi),good=xs.filter(r=>r.good).length;return {label,count:xs.length,good,rate:xs.length?good/xs.length:null};});
  return {races,horses:records.length,good:records.filter(r=>r.good).length,excludedF,missingSnapshot,factors,bands};
 }
 return {KEYS,summarize};
});
