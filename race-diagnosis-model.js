/* Read-only comparison of saved predictions, results and exactly linked horse reviews. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.RaceDiagnosisModel=api;})(globalThis,()=>{
 'use strict';
 const causes={incident:'偶発的な不利',risk:'予測可能なリスク',pace:'展開予測の誤り',overrated:'能力・適性の過大評価',underrated:'能力・適性の過小評価',hold:'その他・判断保留'};
 const successes={expected:'想定どおりの好走',unexpected:'想定と異なる展開で好走',favored:'展開・馬場の恩恵で好走',hold:'判断保留'};
 const number=v=>v!==null&&v!==undefined&&v!==''&&Number.isFinite(Number(v))?Number(v):null;
 function comparison({raceId,prediction,result,entries=[],horses=[]}){
  const saved=prediction?.horses||[],actual=result?.horses||[];
  function horse(num){const entry=entries.find(h=>Number(h.num)===Number(num)),p=saved.find(h=>Number(h.num)===Number(num)),a=actual.find(h=>Number(h.num)===Number(num)),name=entry?.name||p?.name||a?.name||'馬名不明';const records=horses.filter(h=>h.name===name).flatMap(h=>(h.races||[]).filter(r=>r.raceId===raceId));const review=records.length===1?records[0]:null;
   return {num:Number(num),name,mark:p?.mark||'',rank:number(p?.rank),score:number(p?.score),finish:number(a?.finish),status:a?.status||'',eval:records.length>1?null:review?.eval||a?.reviewEval||null,comment:review?.comment||'',ambiguous:records.length>1,rankDifference:number(p?.rank)!=null&&number(a?.finish)!=null?Number(p.rank)-Number(a.finish):null};}
  const favorite=saved.find(h=>h.mark==='◎')||saved.find(h=>Number(h.rank)===1),winners=actual.filter(h=>Number(h.finish)===1&&!['取消','中止','除外'].includes(h.status));return {favorite:favorite?horse(favorite.num):null,winners:winners.map(h=>horse(h.num)),won:!!favorite&&winners.some(h=>Number(h.num)===Number(favorite.num))};
 }
 function suggestions(view){const out=[];const f=view.favorite;if(!f)return out;const text=f.comment||'';
  if(/出遅れ|折り合い|砂.*(被|かぶ)|スタート.*(課題|不安)/.test(text))out.push({cause:'risk',reason:'本命の今回回顧にスタート・折り合い等の記載。事前の回顧にも同じ課題があったか確認。'});
  if(/不利|落馬|妨害|接触|詰ま/.test(text))out.push({cause:'incident',reason:'本命の今回回顧に不利等の記載。偶発的だったか、結果への影響があったかは手動確認。'});
  if(!view.won&&f.finish>3&&/展開.*向いた|スムーズ|力.*出しき|力.*出し切/.test(text))out.push({cause:'overrated',reason:'本命は4着以下で、回顧に展開が向いた・スムーズ等の記載。能力・適性の評価を確認。'});
  if(!view.won&&view.winners.some(h=>h.rank>5))out.push({cause:'underrated',reason:'1着馬が保存予想の6位以下。評価不足か偶発的な好走かを確認。'});
  return out;
 }
 return {causes,successes,comparison,suggestions};
});
