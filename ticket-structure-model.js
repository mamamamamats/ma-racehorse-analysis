/* Experimental complete ticket structures. No result/odds fetching or score changes. */
(function(root){
'use strict';const M=typeof module==='object'&&module.exports?require('./estimated-payout-model'):root.EstimatedPayoutModel,finite=Number.isFinite;
const key=t=>t.type+':'+[...t.nums].sort((a,b)=>a-b).join('-');
function choose(a,k){if(k===0)return [[]];if(a.length<k)return [];return a.flatMap((x,i)=>choose(a.slice(i+1),k-1).map(xs=>[x,...xs]));}
// Race-local comparisons only. Cap the effect of outlying estimates and
// average within each bet type so the many pairs do not swamp singles.
function valueMarks(rec,estimate){
 const field=rec.runners.filter(h=>h.num!=null&&finite(h.score)&&finite(h.top3Probability)&&finite(h.winProbability))
  .sort((a,b)=>b.top3Probability-a.top3Probability||b.score-a.score||a.num-b.num);
 if(field.length<3)return null;
 const top=field.slice(0,5),leaders=new Set(top.map(h=>h.num));
 const rates=new Map(field.map(h=>[h.num,{win:[],place:[],wide:[],quinella:[]}]));
 for(const t of rec.tickets){
  if(!['win','place','wide','quinella'].includes(t.type)||!t.nums.every(n=>rates.has(n)))continue;
  if(t.nums.length===2&&!t.nums.some(n=>leaders.has(n)))continue;
  const odds=estimate(t);
  if(!finite(odds)||odds<1)continue;
  const ev=Math.min(2,t.probability*odds);
  for(const n of t.nums)if(t.nums.every(m=>m===n||leaders.has(m)))rates.get(n)[t.type].push({nums:t.nums,ev});
 }
 const avg=xs=>xs.reduce((s,v)=>s+v,0)/xs.length;
 const metrics=field.map(h=>{
  const r=rates.get(h.num),values=Object.values(r).filter(xs=>xs.length).map(xs=>avg(xs.map(x=>x.ev)));
  return {...h,winEV:r.win[0]?.ev,value:values.length?avg(values):null};
 });
 const main=metrics.slice(0,5),marks=new Map();
 function take(mark,pool,score){
  const horse=pool.filter(h=>!marks.has(h.num)&&finite(score(h))).sort((a,b)=>score(b)-score(a))[0];
  if(horse)marks.set(horse.num,mark);
  return horse;
 }
 const eligible=main.filter(h=>h.value!=null);

 const maxValue=Math.max(...eligible.map(h=>h.value));
 const first=take('◎',eligible.length>=2&&maxValue>0?eligible:[],h=>{
  const chance=h.top3Probability/main[0].top3Probability,value=h.value/maxValue;
  return 2*chance*value/(chance+value);
 })||take('◎',main,h=>h.top3Probability);
 const second=take('○',main,h=>h.top3Probability);
 // Only let price influence ▲ above both probability floors.
 const contenders=metrics.filter(h=>h.winProbability>=.08&&h.top3Probability>=.20&&h.winEV>=1.10);
 const third=take('▲',contenders,h=>h.winEV*Math.sqrt(h.winProbability))
  ||take('▲',metrics,h=>h.winProbability);
 const axes=[first,second,third].filter(Boolean);
 // Compare third partners across disjoint trifecta sets (unordered top three).
 const support=new Map();
 // An outsider needs a specific value case for a win or a high-paying
 // combination with a principal pick. Do not assign a star by rank alone.
 const outsider=new Map(metrics.slice(5).map(h=>[h.num,h.winEV>1?h.winEV:0]));
 const core=new Set(axes.map(h=>h.num));
 for(const t of rec.tickets){
  if(!['quinella','trio'].includes(t.type))continue;
  const other=t.nums.filter(n=>!core.has(n));
  if(other.length!==1||(!outsider.has(other[0])&&t.type!=="trio"))continue;
  const odds=estimate(t);
  if(t.type==='trio'&&finite(odds)&&odds>=1&&t.probability>0){
   const v=support.get(other[0])||{hit:0,total:0,count:0};
   v.hit+=t.probability;
   v.total+=Math.min(2,t.probability*odds);
   v.count++;
   support.set(other[0],v);
  }
  if(outsider.has(other[0])&&finite(odds)&&odds>=10&&odds*t.probability>1)
   outsider.set(other[0],Math.max(outsider.get(other[0]),Math.min(2,odds*t.probability)));
 }
 // Reserve one partner before considering an optional outsider.
 const partner=h=>{
  const v=support.get(h.num);
  return v?Math.sqrt(v.hit)*v.total/v.count:NaN;
 };
 take('△',metrics,partner)||take('△',metrics,h=>h.top3Probability);
 take('☆',metrics.filter(h=>outsider.get(h.num)>0),h=>outsider.get(h.num));
 for(const h of metrics){
  const v=support.get(h.num);
  if(!marks.has(h.num)&&v&&v.total/v.count>=1)marks.set(h.num,'△');
 }
 return marks;
}
function shapes(rec,{includeTrio=true,includeCombined=false,useMarks=false}={}){
 if(rec.held)return {groups:[],pool:[],axes:[]};const known=rec.runners.filter(h=>h.score!==null&&h.num!==null).sort((a,b)=>b.score-a.score||a.num-b.num),threshold=known[Math.min(4,known.length-1)]?.score,pool=known.filter(h=>h.score>=threshold-1e-9);if(pool.length>6)return {groups:[],pool:[],axes:[],held:'候補境界の同点が多いため保留'};
 const marked=useMarks?['◎','○','▲','☆','△'].flatMap(mark=>known.filter(h=>h.mark===mark)):[];
 if(marked.length)pool.splice(0,pool.length,...[...new Set([...marked,...pool])].slice(0,6));
 const axes=marked.length?marked.filter(h=>['◎','○','▲'].includes(h.mark)):known.slice(0,2).filter(h=>known.filter(x=>Math.abs(x.score-h.score)<1e-9).length===1),tickets=new Map(rec.tickets.map(t=>[key(t),t])),groups=[],seen=new Set();
 function ticket(type,nums){return tickets.get(key({type,nums}));}
 function add(family,label,anchor,ts){if(ts.some(t=>!t)||!ts.length)return;const ks=ts.map(key).sort();if(new Set(ks).size!==ks.length)return;const sig=ks.join('|');if(seen.has(sig))return;seen.add(sig);groups.push({family,label,anchors:anchor.map(h=>({num:h.num,name:h.name,score:h.score,winProbability:h.winProbability,placeProbability:h.placeProbability,top3Probability:h.top3Probability})),tickets:ts});}
 if(includeCombined){
  for(const h of pool)for(const type of ['win','place']){
   const t=ticket(type,[h.num]);
   if(t)add('single',t.label,[h],[t]);
  }
  for(const [a,b] of choose(pool,2)){
   const nums=[a.num,b.num];
   add('pair','馬連＋ワイド '+nums.join('－'),[],[ticket('quinella',nums),ticket('wide',nums)]);
  }
 }
 for(const a of axes){add('single','単勝 '+a.num,[a],[ticket('win',[a.num])]);add('single','複勝 '+a.num,[a],[ticket('place',[a.num])]);add('single','単勝＋複勝 '+a.num,[a],[ticket('win',[a.num]),ticket('place',[a.num])]);const others=pool.filter(h=>h.num!==a.num);
  for(const n of [1,2,3])for(const partners of choose(others,n))for(const type of ['wide','quinella']){const base=partners.map(h=>ticket(type,[a.num,h.num])),label=(type==='wide'?'ワイド':'馬連')+' '+a.num+'軸→'+partners.map(h=>h.num).join('・');add('one-axis',label,[a],base);for(const single of ['win','place'])add('one-axis',label+'＋'+(single==='win'?'単勝':'複勝'),[a],[...base,ticket(single,[a.num])]);}
 }
 for(const n of [3,4])for(const hs of choose(pool,n))for(const type of ['wide','quinella'])add(type==='wide'?'wide-box':'quinella-box',(type==='wide'?'ワイド':'馬連')+' '+hs.map(h=>h.num).join('・')+' BOX',[],choose(hs,2).map(pair=>ticket(type,pair.map(h=>h.num))));
 if(includeTrio&&axes.length===2){const others=pool.filter(h=>!axes.some(a=>a.num===h.num));for(const n of [2,3])for(const ps of choose(others,n))add('two-axis','三連複 '+axes.map(a=>a.num).join('・')+' 2頭軸→'+ps.map(h=>h.num).join('・'),axes,ps.map(h=>ticket('trio',[...axes.map(a=>a.num),h.num])));}
 return {groups,pool:pool.map(h=>h.num),axes:axes.map(h=>h.num),fixedShapeRules:true};
}
function prepare(rec,catalog,engine,options={}){
 if(rec.held||!Array.isArray(rec.runners))return {prepared:[],groups:[],held:rec.held||'出走馬不足'};const built=shapes(rec,options),entries=catalog?.models?.[engine];if(!entries)return {...built,prepared:[],held:'推定配当資料なし'};const needed=new Map();for(const g of built.groups)for(const t of g.tickets)needed.set(key(t),t);
 const states=M.scenarios(rec.runners),cache=new Map();for(const [k,t]of needed){const estimate=M.estimate(rec.runners,t.nums,entries[t.type],t.type),hits=Uint8Array.from(states,s=>Number(M.hit(t.type,t.nums,s.nums,rec.runners.length)));cache.set(k,{...t,estimate,hits});}
 const prepared=[];for(const g of built.groups){const ts=g.tickets.map(t=>cache.get(key(t)));if(ts.some(t=>t.estimate.held))continue;const masks=new Map();for(let i=0;i<states.length;i++){let mask=0;for(let j=0;j<ts.length;j++)mask|=ts[j].hits[i]<<j;masks.set(mask,(masks.get(mask)||0)+states[i].p);}prepared.push({...g,tickets:ts.map(({hits,...t})=>t),states:[...masks].map(([mask,p])=>({mask,p}))});}
 return {...built,prepared,allGenerated:built.groups.length,unsupportedGroups:built.groups.length-prepared.length};
}
function bundle(group,{mode='central',factor=1,bankroll=50000,raceCap=1000,fraction=.25}={}){
 if(![bankroll,raceCap,fraction,factor].every(finite)||bankroll<=0||raceCap<100||fraction<=0||fraction>1||factor<=0||factor>1||!['central','low'].includes(mode))throw Error('Invalid trial settings');const k=group.tickets.length;if(!k||k*100>raceCap)return null;
 const prices=group.tickets.map(t=>mode==='low'?t.estimate.low:Math.max(1,Math.floor(t.estimate.central*factor*10+1e-8)/10)),outcomes=group.states.map(s=>{let multiple=0;for(let j=0;j<k;j++)if(s.mask&(1<<j))multiple+=prices[j];return {...s,multiple:multiple/k,gain:multiple/k-1};}),expected=outcomes.reduce((a,s)=>a+s.p*s.multiple,0);if(expected<=1+1e-10)return null;
 const derivative=f=>outcomes.reduce((a,s)=>a+s.p*s.gain/(1+f*s.gain),0),cap=Math.min(.95,raceCap/(bankroll*fraction));let f=cap;if(derivative(cap)<0){let lo=0,hi=cap;for(let i=0;i<65;i++){const mid=(lo+hi)/2;if(derivative(mid)>0)lo=mid;else hi=mid;}f=(lo+hi)/2;}
 const each=Math.floor(f*bankroll*fraction/(k*100)+1e-9)*100,spent=each*k;if(!spent)return null;if(spent>raceCap+1e-6)throw Error('Budget exceeded');let log=0,loss=0,allMiss=0,profit=0;for(const s of outcomes){const paid=s.multiple*spent;log+=s.p*Math.log(1+(paid-spent)/bankroll);if(paid<spent-1e-7)loss+=s.p;if(paid>spent+1e-7)profit+=s.p;if(s.mask===0)allMiss+=s.p;}
 return {family:group.family,label:group.label,anchors:group.anchors,tickets:group.tickets.map((t,j)=>({...t,amount:each,scenarioOdds:prices[j],individualExpectedReturn:t.probability*prices[j]})),spent,unspent:raceCap-spent,expectedLogGrowth:log,scenarioReturnPercent:expected*100,scenarioLossProbability:loss,scenarioProfitProbability:profit,scenarioAllMissProbability:allMiss,fullShapePreserved:true,individualBelowBreakEven:group.tickets.filter((t,j)=>t.probability*prices[j]<=1).length,estimatedPricesOnly:true};
}
function select(prepared,options={}){const evaluated=prepared.prepared.map(g=>bundle(g,options)).filter(Boolean).sort((a,b)=>b.expectedLogGrowth-a.expectedLogGrowth||a.spent-b.spent||a.label.localeCompare(b.label));const byFamily={};for(const g of evaluated)if(!byFamily[g.family])byFamily[g.family]=g;return {best:evaluated[0]||null,byFamily,evaluatedGroups:evaluated.length,allGenerated:prepared.allGenerated,unsupportedGroups:prepared.unsupportedGroups,alternatives:evaluated.filter(g=>g.family!==evaluated[0]?.family).filter((g,i,a)=>a.findIndex(x=>x.family===g.family)===i).slice(0,2),policy:'complete equal-stake bundles; quarter Kelly; maximum expected log-growth among fixed shapes'};}
// Fixed picks have a fixed hit rate. Cover each distinct winning set first,
// then maximize expected payout within that set of feasible allocations.
function allocate(tickets,states,budget,target,limit=30000,minReturn=100){
 const units=budget/100,n=tickets.length;
 if(!Number.isInteger(minReturn)||minReturn<100||minReturn>500)return {error:'的中時最低回収率は100〜500%で指定してください。'};
 // Odds are integer tenths. A 100-yen unit therefore pays prices[i] * 10 yen.
 const threshold=Math.ceil(units*minReturn/10);
 if(!Number.isSafeInteger(units)||units<1||!finite(target)||target<100||target>500)
  return {error:'予算は100円単位、目標は100〜500%で指定してください。'};
 if(!n||n>units)return {error:'全点に100円ずつ配分できません。点数または予算を調整してください。'};
 const prices=tickets.map(t=>Number(t.odds??t.estimate?.central)*10);
 if(prices.some(x=>!Number.isSafeInteger(x)||x<10))return {error:'全点のオッズを1.0倍以上、0.1倍単位で入力してください。'};
 const ev=tickets.map((t,i)=>t.probability*prices[i]/10);
 const best=ev.indexOf(Math.max(...ev));
 const base=Array(n).fill(1),sets=new Map(),solo=new Set();
 let hit=0,all=true;
 for(const s of states){
  const ids=s.winners??tickets.flatMap((_,i)=>s.mask&(1<<i)?[i]:[]);
  if(!ids.length){all=false;continue;}
  hit+=s.p;
  if(ids.length===1){solo.add(ids[0]);base[ids[0]]=Math.ceil(threshold/prices[ids[0]]);}
  else sets.set(ids.join(','),ids);
 }
 const constraints=[...sets.values()].sort((a,b)=>a.length-b.length);
 const stack=[base],seen=new Set();
 let solution,work=0;
 while(stack.length){
  const a=stack.pop(),key=a.join(',');
  if(seen.has(key))continue;
  seen.add(key);
  const left=units-a.reduce((s,v)=>s+v,0);
  if(left<0)continue;
  const upper=a.reduce((s,v,i)=>s+v*ev[i],left*ev[best]);
  if(solution&&upper<=solution.expected/100+1e-10)continue;
  if((work+=n+constraints.length)>limit||stack.length*n>100000)return {error:'組み合わせが多く探索上限に達しました。点数を減らしてください。',limited:true};
  const need=constraints.find(ids=>ids.reduce((s,i)=>s+prices[i]*a[i],0)<threshold);
  if(need){
   // Every feasible extension must add at least one unit to a winner here.
   if(left)for(const i of need){const next=a.slice();next[i]++;stack.push(next);}
   continue;
  }
  a[best]+=left;
  solution={amounts:a.map(v=>v*100),expected:upper*100,hit,all,rate:upper/units,met:upper+1e-9>=units*target/100};
 }
 if(!solution)return {error:'全点を残すと、的中時最低回収率'+minReturn+'%を満たせません。'};
 let minimumPayout=Infinity;
 const paid=i=>solution.amounts[i]/100*prices[i]*10;
 for(const i of solo)minimumPayout=Math.min(minimumPayout,paid(i));
 for(const ids of constraints)minimumPayout=Math.min(minimumPayout,ids.reduce((sum,i)=>sum+paid(i),0));
 if(!finite(minimumPayout))return {error:'的中する着順がありません。'};
 return {...solution,minimumPayout};
}
function recommendPlans(groups,budget,target){
 const byFamily=new Map();
 let limited=false;
 for(const g of groups){
  const plan=allocate(g.tickets,g.states,budget,target,1000);
  if(plan.limited)limited=true;
  if(!plan.met)continue;
  const old=byFamily.get(g.family);
  if(old&&(old.hit>plan.hit+1e-12||Math.abs(old.hit-plan.hit)<1e-12&&old.expected>=plan.expected))continue;
  byFamily.set(g.family,{...plan,label:g.label,tickets:g.tickets.map((t,i)=>({...t,amount:plan.amounts[i]}))});
 }
 return {limited,plans:[...byFamily.values()].sort((a,b)=>b.hit-a.hit||b.expected-a.expected)};
}
function trifectaMulti(axes,partners){
 if(![1,2].includes(axes.length)||new Set(axes).size!==axes.length)return [];
 const others=[...new Set(partners)].filter(n=>!axes.includes(n));
 return choose(others,3-axes.length).flatMap(group=>{
  const [a,b,c]=[...axes,...group];
  return [[a,b,c],[a,c,b],[b,a,c],[b,c,a],[c,a,b],[c,b,a]].map(nums=>({type:'trifecta',nums}));
 });
}
// Evaluate complete bet sets. Each bit represents one ticket that pays in
// the same finish, so a winning quinella can be covered by its wide.
function simplePlans(marks,states,field,price,budget,target,floor,hitFloor=floor){
 const units=budget/100;
 if(!marks||!Number.isSafeInteger(units)||units<1||!finite(floor)||floor<100||!finite(hitFloor)||hitFloor<100||!finite(target)||target<100)return {};
 const marked=m=>[...marks].filter(x=>x[1]===m).map(x=>x[0]);
 const core=['◎','○','▲'].flatMap(marked);
 if(core.length!==3)return {};
 const [a,b,c]=core,others=['△','☆'].flatMap(marked);
 const cache=new Map(),best={};
 function ticket(type,...nums){
  if(!['exacta','trifecta'].includes(type))nums.sort((a,b)=>a-b);
  const id=type+nums.join('-');
  if(!cache.has(id)){
   const t=price({type,nums}),ix=[];
   let probability=0;
   if(finite(t.odds)&&t.odds>=1)states.forEach((s,i)=>{
    if(M.hit(type,nums,s.nums,field)){ix.push(i);probability+=s.p;}
   });
   cache.set(id,{...t,ix,probability});
  }
  return cache.get(id);
 }
 const W=n=>ticket('win',n),P=n=>ticket('place',n),Q=(a,b)=>ticket('quinella',a,b),V=(a,b)=>ticket('wide',a,b);
 function group(mode,ts){
  if(!ts.length||ts.length>Math.min(units,10)||ts.some(t=>!t.ix.length)||new Set(ts).size!==ts.length)return;
  const mask=new Uint16Array(states.length),ps=new Map();
  ts.forEach((t,j)=>{for(const i of t.ix)mask[i]|=1<<j;});
  for(let i=0;i<mask.length;i++)if(mask[i])ps.set(mask[i],(ps.get(mask[i])||0)+states[i].p);
  const hit=[...ps.values()].reduce((u,v)=>u+v,0);
  if(!hit||(mode==='value'&&hit<.08))return;
  // Exact 100-yen splits up to 1,000 yen. Scale the same grid for larger budgets.
  const grid=Math.min(10,units);
  function split(ar,left){
   if(ar.length+1<ts.length){
    for(let j=1;j<=left-(ts.length-ar.length-1);j++)split([...ar,j],left-j);
    return;
   }
   let cumulative=0,allocated=0;
   const amounts=[...ar,left].map(n=>{
    cumulative+=n;
    const next=Math.round(cumulative*units/grid),amount=(next-allocated)*100;
    allocated=next;
    return amount;
   });
   const pay=ts.map((t,j)=>Math.round(t.odds*amounts[j]));
   let minimumPayout=Infinity,rate=0,soft=0,safe=0;
   for(const [bits,prob]of ps){
    let y=0;
    for(let j=0;j<ts.length;j++)if(bits&(1<<j))y+=pay[j];
    if(y<units*(mode==="hit"?hitFloor:floor))return;
    minimumPayout=Math.min(minimumPayout,y);
    rate+=prob*y/budget;
    soft+=prob*Math.min(1,y/budget/(mode==='value'?3:1.5));
    safe+=prob*Math.min(30,y/budget);
   }
   if(!finite(rate)||rate<1-1e-9)return;
   const ev=Math.min(1,rate*100/target),cover=.65*hit+.35*soft;
   // Cap the ranking contribution of very long odds, never the displayed payout.
   const score=mode==='hit'?hit*(.8+.2*ev):mode==='value'?
    (.8*safe+.2*Math.min(rate,2))*(.75+.25*soft/hit):Math.sqrt(cover*ev)*(.7+.3*ev);
   if(best[mode]&&best[mode].score>=score)return;
   best[mode]={score,hit,rate,minimumPayout,expected:rate*budget,met:rate*100>=target,
    all:mask.every(Boolean),tickets:ts.map(({ix,...t},j)=>({...t,amount:amounts[j]}))};
  }
  split([],grid);
 }
 const pairs=[[a,b],[a,c],[b,c]],wide=pairs.map(v=>V(...v)),quin=pairs.map(v=>Q(...v));
 for(const ts of [wide,quin,wide.slice(0,2),quin.slice(0,2),[wide[0],quin[1]],[wide[1],quin[0]],...pairs.map((_,j)=>[wide[j],quin[j]])]){
  group('balanced',ts);
  for(const n of core)group('balanced',[W(n),...ts]);
 }
 for(const n of core){
  for(const ts of [[W(n)],[P(n)],[W(n),P(n)]])group('hit',ts);
  for(const t of wide){group('hit',[P(n),t]);group('hit',[W(n),t]);}
  group('hit',[P(n),...wide.slice(0,2)]);
 }
 for(const ts of [wide,wide.slice(0,2),...wide.map(t=>[t])])group('hit',ts);
 for(const [u,v] of pairs){
  const rest=[core.find(n=>n!==u&&n!==v),...others];
  for(let j=2;j<=Math.min(9,rest.length);j++){
   const ps=rest.slice(0,j);
   const trio=ps.map(n=>ticket('trio',u,v,n));
   group('value',trio);
   for(const t of [W(c),V(a,b)])group('value',[t,...trio]);
   group('value',ps.map(n=>ticket('trifecta',u,v,n)));
   group('value',ps.flatMap(n=>[ticket('trifecta',u,v,n),ticket('trifecta',v,u,n)]));
  }
 }
 group('value',trifectaMulti([a,b],[c]).map(t=>ticket(t.type,...t.nums)));
 group('value',[ticket('exacta',a,b),ticket('exacta',a,c)]);
 return best;
}
const api={simplePlans,valueMarks,trifectaMulti,allocate,recommendPlans,choose,shapes,prepare,bundle,select};if(typeof module==='object'&&module.exports)module.exports=api;else root.TicketStructureModel=api;
})(typeof window==='undefined'?globalThis:window);
