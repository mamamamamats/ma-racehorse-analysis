/* Coherent whole-field ranking distribution. Saved scores only; no marks or top-N cutoff. */
(function(root){
 'use strict';
 const finite=x=>typeof x==='number'&&Number.isFinite(x),labels={win:'単勝',place:'複勝',wide:'ワイド',quinella:'馬連',trio:'三連複'};
 function distribution(input,model){
  if(model?.status!=='fitted'||model.coefficients?.length!==3||!model.coefficients.every(finite))return {held:'この採点方式の全馬同時モデルは、学習資料が不足しています。'};
  const original=input.horses||[],active=original.filter(h=>!['取消','除外'].includes(h.status)),field=input.fieldSize===original.length?active.length:input.fieldSize;
  if(!Number.isInteger(field)||field<4||field>18||active.length>field||active.some(h=>!Number.isInteger(h.num)||h.num<1)||new Set(active.map(h=>h.num)).size!==active.length)return {held:'出走頭数・馬番を確認してください。'};
  const rows=active.map(h=>({...h,score:finite(h.score)?h.score:null}));while(rows.length<field)rows.push({num:null,name:'未評価の出走馬',score:null});
  const known=rows.filter(h=>h.score!==null);if(!known.length)return {held:'スコアがある馬がいないため、購入条件を推定できません。'};
  const mean=known.reduce((s,h)=>s+h.score,0)/known.length,square=known.reduce((s,h)=>s+h.score*h.score,0)/known.length;
  const logits=rows.map(h=>{const x=h.score===null?[0,0,1]:[(h.score-mean)/2,(h.score*h.score-square)/8,0];return x.reduce((s,v,i)=>s+v*model.coefficients[i],0);});
  if(logits.some(v=>!finite(v)))return {held:'スコアの数値範囲を確認してください。'};
  const max=Math.max(...logits),weights=logits.map(v=>Math.exp(Math.max(-40,v-max))),total=weights.reduce((a,b)=>a+b,0),n=rows.length;
  const win=weights.map(w=>w/total),place2=Array(n).fill(0),place3=Array(n).fill(0),wide=new Map(),quinella=new Map(),trio=new Map();
  const pair=(i,j)=>i<j?i+','+j:j+','+i,inc=(map,key,p)=>map.set(key,(map.get(key)||0)+p);
  for(let i=0;i<n;i++){
   const next=weights.reduce((s,w,k)=>s+(k===i?0:w),0);
   for(let j=0;j<n;j++){if(j===i)continue;const p12=win[i]*weights[j]/next;place2[i]+=p12;place2[j]+=p12;inc(quinella,pair(i,j),p12);
    const remaining=weights.reduce((s,w,k)=>s+(k===i||k===j?0:w),0);
    for(let k=0;k<n;k++){if(k===i||k===j)continue;const p=p12*weights[k]/remaining;place3[i]+=p;place3[j]+=p;place3[k]+=p;inc(wide,pair(i,j),p);inc(wide,pair(i,k),p);inc(wide,pair(j,k),p);inc(trio,[i,j,k].sort((a,b)=>a-b).join(','),p);}
   }
  }
  const horses=rows.map((h,i)=>({...h,winProbability:win[i],placeProbability:(n>=8?place3:place2)[i],top3Probability:place3[i],scoreRank:h.score===null?null:1+known.filter(x=>x.score>h.score+1e-8).length}));
  return {held:null,horses,win,place2,place3,wide,quinella,trio,coverage:known.length/n,unknownWinProbability:horses.filter(h=>h.score===null).reduce((s,h)=>s+h.winProbability,0)};
 }
 function recommend(input,catalog){
  if(input.standard===false)return {held:'変更した採点条件は学習資料の対象外です。',tickets:[]};
  const model=catalog.competitionModels?.[input.engineVersion],d=distribution(input,model);if(d.held)return {...d,tickets:[]};
  const top=Math.max(...d.horses.filter(h=>h.score!==null).map(h=>h.score)),tickets=[],target=catalog.targetPercent||100;
  function add(type,indices,p){const hs=indices.map(i=>d.horses[i]);if(hs.some(h=>h.num==null||(h.score===null&&!input.includeUnscored)))return;
   tickets.push({type,nums:hs.map(h=>h.num),horses:hs.map(h=>({...h,gap:h.score===null?null:top-h.score,rank:h.scoreRank})),probability:p,requiredOdds:(Math.floor(target/100/p*10+1e-8)+1)/10,label:labels[type]+' '+hs.map(h=>h.num).join('－'),basis:'全出走馬を同時評価する順位モデル',basisId:'whole-field-plackett-luce',sampleRaces:model.races,estimated:true,includesLowerRank:hs.some(h=>h.scoreRank>5)});
  }
  d.horses.forEach((h,i)=>{add('win',[i],h.winProbability);add('place',[i],h.placeProbability);});
  for(const [key,p]of d.wide)add('wide',key.split(',').map(Number),p);
  for(const [key,p]of d.quinella)add('quinella',key.split(',').map(Number),p);
  for(const [key,p]of d.trio)add('trio',key.split(',').map(Number),p);
  return {held:null,tickets,coverage:d.coverage,runners:d.horses,unknownWinProbability:d.unknownWinProbability,winProbabilitySum:d.win.reduce((a,b)=>a+b,0),dataThrough:catalog.dataThrough,retrospective:!!input.date&&input.date<=catalog.dataThrough,targetPercent:target,method:catalog.method,estimated:true,modelRaces:model.races};
 }
 const api={distribution,recommend};if(typeof module==='object'&&module.exports)module.exports=api;else root.RaceCompetitionModel=api;
})(typeof window==='undefined'?globalThis:window);
