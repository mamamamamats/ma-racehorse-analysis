/* Conditional-on-hit payout scenarios. These are not observed or calibrated market quotes. */
(function(root){
'use strict';const finite=v=>typeof v==='number'&&Number.isFinite(v);
function features(rows,nums,ordered=false){const known=rows.filter(h=>finite(h.score)),hs=nums.map(n=>rows.find(h=>h.num===n));if(!known.length||hs.some(h=>!h||!finite(h.score)))return null;const mean=known.reduce((s,h)=>s+h.score,0)/known.length,s=hs.map(h=>(h.score-mean)/2);if(ordered)return [1,...s,Math.log(rows.length/12),1-known.length/rows.length];return [1,s.reduce((a,b)=>a+b,0)/s.length,Math.min(...s),Math.max(...s)-Math.min(...s),Math.log(rows.length/12),1-known.length/rows.length];}
// Ridge on within-race log win odds, 255 saved standard races through 2026-12-27.
// Centered score, square, missing score, then finish and review features per start.
const winWeights=[-.528515,.036497,.344246,.411766,.400638,.144883,-.096776,.31933,.340939,.023429,-.072353,.207509,.396541,-.005443,-.18253];
function marketSignals(rows){
 const known=rows.filter(h=>finite(h.score));

 const mean=known.reduce((s,h)=>s+h.score,0)/known.length;
 const logs=rows.map(h=>{
  const z=finite(h.score)?(h.score-mean)/2:0;
  const x=[z,z*z,Number(!finite(h.score))];
  for(let j=0;j<3;j++){
   const r=h.recentReviews?.[j]||h.recentForm?.races?.[j];
   const f=String(r?.comment||'').split('。')[0].match(/(?<![0-9])([1-9]|1[0-8])着/);
   const grade=['S','A','B','C','D','F'].indexOf(r?.evaluation??r?.eval);
   x.push(f?Math.log(Number(f[1])/5):0,Number(!f),grade<0?0:grade-2,Number(grade<0));
  }
  return x.reduce((s,v,i)=>s+v*winWeights[i],0);
 });
 return logs;
}
// Log payout regression by bet type. Slopes follow finish order for ordered tickets,
// and ascending relative log odds for unordered tickets.
const payoutFits={"exacta": [[4.136596, 1.632434, 0.570974, 0.463905], [-1.25881, 1.5334]],
 "place": [[1.042022, 0.717487, 0.410772], [-0.47126, 0.89968]],
 "quinella": [[3.313805, 1.615227, 0.324105, 0.67663], [-1.29737, 1.39904]],
 "trifecta": [[6.264308, 2.48955, 0.591739, 0.500013, 0.380823], [-1.19511, 1.8944]],
 "trio": [[4.44672, 2.392, 0.429348, 0.361562, 0.607397], [-0.97844, 1.84246]],
 "wide": [[2.471616, 1.666222, 0.364905, 0.536986], [-0.78672, 1.22314]]};
function marketEstimate(rows,nums,type){
 const selected=nums.map(n=>rows.findIndex(h=>h.num===n));
 const fit=payoutFits[type];
 if(rows.length<4||rows.length>18||nums.length!==(type==='win'?1:fit[0].length-2)||
    new Set(nums).size!==nums.length||selected.some(i=>i<0||!finite(rows[i].score)))return {held:'比較資料不足'};
 const logs=marketSignals(rows);
 if(type!=='win'){
  const [weights,[lo,hi]]=fit;
  const mean=logs.reduce((a,b)=>a+b,0)/rows.length;
  const signals=selected.map(i=>logs[i]-mean);
  if(type!=='exacta'&&type!=='trifecta')signals.sort((a,b)=>a-b);
  const logOdds=signals.reduce((s,x,i)=>s+x*weights[i+2],weights[0]+weights[1]*Math.log(rows.length/12));
  if(!finite(logOdds)||logOdds>Math.log(1000))return {held:'高配当域・推定範囲外'};
  const price=x=>Math.max(1,Math.round(Math.exp(x)*10)/10);
  return {central:price(logOdds),low:price(logOdds+lo),high:price(logOdds+hi),actualOdds:false};
 }
 // Normalize implied shares using the standard win payout rate.
 const odds=.8*logs.reduce((s,v)=>s+Math.exp(logs[selected[0]]-v),0);
 if(!finite(odds)||odds>1000)return {held:'単勝の推定範囲外'};
 const round=v=>Math.max(1,Math.round(v*10)/10);
 return {central:round(odds),low:round(odds*Math.exp(-.753028)),high:round(odds*Math.exp(1.794816)),actualOdds:false};
}
function estimate(rows,nums,entry,type){
 if((type==="win"||Object.hasOwn(payoutFits,type))&&entry?.model&&rows.some(h=>h.recentReviews||h.recentForm))return marketEstimate(rows,nums,type);
 const x=features(rows,nums,entry?.model?.ordered),m=entry?.model,c=entry?.calibration;if(!x||!m||!c||c.heldoutSamples<20)return {held:'比較資料不足'};if(x.some((v,i)=>v<m.featureMin[i]-1e-9||v>m.featureMax[i]+1e-9))return {held:'スコア構成が検証範囲外'};const z=x.reduce((s,v,i)=>s+v*m.coefficients[i],0),central=Math.exp(z)*m.smearing,lo=Math.exp(z+c.logResidualP10),hi=Math.exp(z+c.logResidualP90);if(![central,lo,hi].every(finite)||hi>1000)return {held:'高配当域・推定範囲外'};return {central:Math.max(1,Math.round(central*10)/10),low:Math.max(1,Math.floor(lo*10)/10),high:Math.max(1,Math.ceil(hi*10)/10),actualOdds:false};}
function scenarios(rows){const w=rows.map(h=>h.winProbability);if(w.some(v=>!finite(v)||v<0)||Math.abs(w.reduce((a,b)=>a+b,0)-1)>1e-6)throw Error('Invalid win probabilities');const out=[];for(let i=0;i<w.length;i++)for(let j=0;j<w.length;j++){if(i===j)continue;const s2=w.reduce((s,v,k)=>s+(k===i?0:v),0);for(let k=0;k<w.length;k++){if(k===i||k===j)continue;const s3=w.reduce((s,v,a)=>s+(a===i||a===j?0:v),0);out.push({nums:[rows[i].num,rows[j].num,rows[k].num],p:w[i]*w[j]/s2*w[k]/s3});}}return out;}
function hit(type,nums,state,field){if(type==='exacta'||type==='trifecta')return nums.every((n,i)=>state[i]===n);if(type==='win')return state[0]===nums[0];if(type==='place')return state.slice(0,field>=8?3:2).includes(nums[0]);return nums.every(n=>state.slice(0,type==='quinella'?2:3).includes(n));}
function project(v,cap){let p=v.map(x=>Math.max(0,x));if(p.reduce((a,b)=>a+b,0)<=cap)return p;const u=[...v].sort((a,b)=>b-a);let sum=0,theta=0;for(let i=0;i<u.length;i++){sum+=u[i];const t=(sum-cap)/(i+1);if(i===u.length-1||u[i+1]<=t){theta=t;break;}}return v.map(x=>Math.max(0,x-theta));}
function allocate(rows,tickets,{bankroll=50000,raceCap=1000,fraction=.25}={}){if(![bankroll,raceCap,fraction].every(finite)||bankroll<=0||raceCap<100||fraction<=0||fraction>1)throw Error('Invalid budget');if(!tickets.length)return {tickets:[],spent:0,unspent:raceCap,held:'仮定した配当では条件を満たす買い目なし'};const groups=new Map();for(const state of scenarios(rows)){const hits=tickets.map(t=>Number(hit(t.type,t.nums,state.nums,rows.length))),key=hits.join('');if(!groups.has(key))groups.set(key,{hits,p:0});groups.get(key).p+=state.p;}const states=[...groups.values()],cap=Math.min(.95,raceCap/(bankroll*fraction)),R=states.map(s=>tickets.map((t,j)=>s.hits[j]*t.scenarioOdds-1));let x=tickets.map(()=>0),converged=false;
function value(x,gradient=false){let log=0,g=tickets.map(()=>0);for(let i=0;i<states.length;i++){const wealth=1+R[i].reduce((s,r,j)=>s+r*x[j],0);if(wealth<=0)return {log:-Infinity,g};log+=states[i].p*Math.log(wealth);if(gradient)for(let j=0;j<g.length;j++)g[j]+=states[i].p*R[i][j]/wealth;}return {log,g};}
for(let it=0;it<400;it++){const old=value(x,true);let step=1,next=x;for(let ls=0;ls<35;ls++){next=project(x.map((a,j)=>a+step*old.g[j]),cap);const delta=next.map((v,j)=>v-x[j]);if(value(next).log>=old.log+1e-4*delta.reduce((s,v,j)=>s+v*old.g[j],0)-1e-14)break;step*=.5;}if(Math.max(...next.map((v,j)=>Math.abs(v-x[j])))<1e-8||Math.abs(value(next).log-old.log)<1e-13){x=next;converged=true;break;}x=next;}
if(!converged)return {tickets:[],spent:0,unspent:raceCap,held:'配分計算が収束しないため保留'};const stakes=x.map(v=>Math.floor(Math.max(0,v*bankroll*fraction)/100+1e-9)*100),spent=stakes.reduce((a,b)=>a+b,0);if(spent>raceCap+1e-6)throw Error('Budget exceeded');let paid=0,loss=0;for(let i=0;i<states.length;i++){const ret=tickets.reduce((s,t,j)=>s+stakes[j]*(R[i][j]+1),0);paid+=states[i].p*ret;if(ret<spent-1e-6)loss+=states[i].p;}return {tickets:tickets.map((t,j)=>({...t,amount:stakes[j]})).filter(t=>t.amount>0),spent,unspent:raceCap-spent,scenarioReturnPercent:spent?100*paid/spent:null,scenarioLossProbability:spent?loss:null,estimatedPricesOnly:true,bankroll,raceCap,fraction};}
function trial(recommendation,catalog,engine,{mode='low',...budget}={}){if(!['central','low'].includes(mode))throw Error('Invalid scenario');const models=catalog?.models?.[engine];if(!models||recommendation.held)return {held:'推定配当の比較資料がありません',estimates:[],portfolio:{tickets:[],spent:0}};const estimates=recommendation.tickets.map(t=>{const e=estimate(recommendation.runners,t.nums,models[t.type],t.type);return {...t,estimate:e,scenarioOdds:e[mode],scenarioReturn:e[mode]?t.probability*e[mode]:null};});const candidates=estimates.filter(t=>['win','place','wide','quinella'].includes(t.type)&&!t.estimate.held&&t.scenarioReturn>1).sort((a,b)=>b.scenarioReturn-a.scenarioReturn||a.type.localeCompare(b.type)||a.nums.join('-').localeCompare(b.nums.join('-'))).slice(0,12);return {estimates,portfolio:allocate(recommendation.runners,candidates,budget),comparedCandidates:candidates.length,candidateLimit:12,globalOptimumClaimed:false,mode};}
const api={features,estimate,scenarios,hit,allocate,trial};if(typeof module==='object'&&module.exports)module.exports=api;else root.EstimatedPayoutModel=api;
})(typeof window==='undefined'?globalThis:window);
