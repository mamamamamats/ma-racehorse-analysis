import test from 'node:test';import assert from 'node:assert/strict';import {createRequire} from 'node:module';const require=createRequire(import.meta.url),C=require('../race-competition-model'),M=require('../estimated-payout-model'),S=require('../ticket-structure-model');
const rows=[1,2,3,4,5].map((n,i)=>({num:n,name:'horse'+n,score:6-i})),catalog={competitionModels:{test:{status:'fitted',coefficients:[.7,0,-.7],races:100}},targetPercent:100},rec=C.recommend({horses:rows,fieldSize:5,engineVersion:'test',standard:true},catalog);
test('boxes contain every pair and never a partial selection',()=>{const s=S.shapes(rec);const boxes=s.groups.filter(g=>g.family.endsWith('-box'));assert.ok(boxes.length);for(const g of boxes){const ns=new Set(g.tickets.flatMap(t=>t.nums));assert.equal(g.tickets.length,ns.size*(ns.size-1)/2);assert.equal(new Set(g.tickets.map(t=>[...t.nums].sort().join('-'))).size,g.tickets.length);assert.equal(g.anchors.length,0);}});
test('one-axis flow contains its anchor; two-axis trio contains both',()=>{const gs=S.shapes(rec).groups;for(const g of gs.filter(g=>['one-axis','two-axis'].includes(g.family)))for(const t of g.tickets){assert.ok(g.anchors.every(a=>t.nums.includes(a.num)));if(g.family==='two-axis')assert.equal(t.type,'trio');}assert.ok(gs.some(g=>g.family==='two-axis'));});
test('tied top horses do not get arbitrary single axes',()=>{const rs=C.recommend({horses:rows.map(h=>({...h,score:5})),fieldSize:5,engineVersion:'test',standard:true},catalog);const s=S.shapes(rs);assert.deepEqual(s.axes,[]);assert.ok(s.groups.every(g=>g.family.endsWith('-box')));});
test('quarter Kelly for a single binary ticket matches closed form',()=>{const g={family:'single',label:'test',anchors:[],tickets:[{type:'win',nums:[1],probability:.25,estimate:{central:5,low:3}}],states:[{mask:1,p:.25},{mask:0,p:.75}]};const p=S.bundle(g);assert.equal(p.spent,700);assert.equal(p.tickets[0].amount,700);assert.equal(S.bundle(g,{mode:'low'}),null);});
test('equal stakes preserve full boxes, unused cash and budget',()=>{const g={family:'wide-box',label:'test',anchors:[],tickets:[1,2,3].map(n=>({nums:[n],probability:.5,estimate:{central:5,low:1}})),states:[{mask:7,p:.5},{mask:0,p:.5}]};const p=S.bundle(g);assert.ok(p);assert.equal(p.tickets.length,3);assert.ok(p.tickets.every(t=>t.amount>=100&&t.amount===p.tickets[0].amount));assert.ok(p.spent<=1000);assert.equal(p.unspent,1000-p.spent);assert.equal(S.bundle(g,{raceCap:200}),null);});
test('coherent multi-ticket payout expectation equals summed individual expectations',()=>{const ss=M.scenarios(rec.runners),ts=rec.tickets.filter(t=>t.type==='wide').slice(0,3),ms=new Map();for(const state of ss){const mask=ts.reduce((a,t,j)=>a|(Number(M.hit(t.type,t.nums,state.nums,5))<<j),0);ms.set(mask,(ms.get(mask)||0)+state.p);}const g={family:'wide-box',label:'test',anchors:[],tickets:ts.map(t=>({...t,estimate:{central:20,low:1}})),states:[...ms].map(([mask,p])=>({mask,p}))};const p=S.bundle(g);assert.ok(p);assert.ok(Math.abs(p.scenarioReturnPercent-100*ts.reduce((a,t)=>a+20*t.probability,0)/ts.length)<1e-8);});
test('unsupported source or invalid bankroll cannot allocate',()=>{assert.deepEqual(S.prepare({held:'no'},null,'test').prepared,[]);assert.throws(()=>S.bundle({tickets:[]},{bankroll:NaN}));});
test('very rare high payout does not force a minimum 100 yen purchase',()=>{const g={family:'single',label:'rare',anchors:[],tickets:[{nums:[1],probability:.003,estimate:{central:500,low:100}}],states:[{mask:1,p:.003},{mask:0,p:.997}]};assert.equal(S.bundle(g),null);});
test('joint payout covers the stake and target without requiring the pair to cover alone',()=>{
 const tickets=[{odds:7,probability:.2},{odds:3.5,probability:.35}];
 const states=[{winners:[0,1],p:.2},{winners:[1],p:.15},{winners:[],p:.65}];
 const plan=S.allocate(tickets,states,1000,120);
 assert.deepEqual(plan.amounts,[700,300]);
 assert.equal(plan.hit,.35);
 assert.equal(plan.met,true);
 assert.equal(S.allocate(tickets,states,1000,500).met,false);
 assert.ok(S.allocate(tickets,states,100,120).error);
 assert.ok(S.allocate(tickets,states,1000,501).error);
 assert.ok(S.allocate(tickets,states,1000,120,0).limited);
 const groups=[{family:'pair',label:'pair',tickets,states}];
 assert.equal(S.recommendPlans(groups,1000,120).plans.length,1);
 assert.equal(S.recommendPlans(groups,1000,500).plans.length,0);
});
test('allocation agrees with exhaustive search for overlapping winners',()=>{
 const states=[{winners:[0,1],p:.2},{winners:[1,2],p:.3},{winners:[0,2],p:.1},{winners:[],p:.4}];
 for(const odds of [[1.1,1.2,1.3],[1.8,2.3,3],[10,2,4]]){
  const tickets=odds.map((v,i)=>({odds:v,probability:[.3,.5,.4][i]}));
  for(let n=3;n<=15;n++){
   let best=0;
   for(let a=1;a<n;a++)for(let b=1;b<n-a;b++){
    const paid=[a,b,n-a-b].map((x,i)=>Math.round(x*100*odds[i]));
    const totals=states.map(s=>s.winners.reduce((v,i)=>v+paid[i],0));
    if(totals.slice(0,3).every(v=>v>=100*n))best=Math.max(best,totals.reduce((s,v,i)=>s+v*states[i].p,0));
   }
   const plan=S.allocate(tickets,states,100*n,120);
   assert.ok(Math.abs((plan.expected||0)-best)<1e-6);
  }
 }
});
test('manual optimization accepts thousands of ordered finishes without expanding the stake search',()=>{
 const count=18*17*16;
 const tickets=Array.from({length:count},()=>({odds:6000,probability:1/count}));
 const states=tickets.map((_,i)=>({winners:[i],p:1/count}));
 assert.match(S.allocate(tickets,states,1000,120).error,/点数/);
 const result=S.allocate(tickets,states,count*100,120);
 assert.ok(result.met&&result.all);
 assert.ok(result.amounts.every(v=>v===100));
});
test('automatic plans prefer higher coverage to higher expected returns',()=>{
 const group=(p,odds)=>({family:'single',tickets:[{probability:p,estimate:{central:odds}}],states:[{mask:1,p},{mask:0,p:1-p}]});
 const options=[group(.25,20),group(.5,2.5)];
 assert.equal(S.recommendPlans(options,1000,120).plans[0].hit,.5);
 assert.equal(S.recommendPlans(options,1000,500).plans[0].hit,.25);
});
test('trifecta multi covers each order exactly once, keeping anchors and partners distinct',()=>{
 for(const [axes,partners,n] of [[[1],[2,3,4],18],[[1,2],[1,3,4,4],12],[[1],[2],0],[[1,1],[3],0]]){
  const tickets=S.trifectaMulti(axes,partners);
  assert.equal(tickets.length,n);
  assert.equal(new Set(tickets.map(t=>t.nums.join('-'))).size,n);
  assert.ok(tickets.every(t=>new Set(t.nums).size===3&&axes.every(a=>t.nums.includes(a))));
 }
});
test('minimum return covers every hit, including simultaneous payouts but excluding total misses',()=>{
 const states=[{winners:[0,1],p:.15},{winners:[1],p:.2},{winners:[],p:.65}];
 const tickets=[{probability:.15,odds:12},{probability:.35,odds:5}];
 const result=S.allocate(tickets,states,1000,120,30000,300);
 assert.deepEqual(result.amounts,[400,600]);
 assert.equal(result.minimumPayout,3000);
 assert.equal(result.hit,.35);
 assert.equal(result.met,true);
 assert.ok(S.allocate(tickets,states,1000,120,30000,500).error);
 const solo=[{probability:.6,odds:1.7},{probability:.01,odds:150}];
 const nested=[{winners:[0],p:.59},{winners:[0,1],p:.01},{winners:[],p:.4}];
 assert.ok(S.allocate(solo,nested,1000,120,30000,300).error);
 assert.equal(S.allocate(solo,nested,1000,120,30000,100).minimumPayout,1020);
});
test('minimum applies to the sum even if no ticket can cover it alone',()=>{
 const states=[{winners:[0,1],p:.4},{winners:[],p:.6}];
 const tickets=[{probability:.4,odds:3},{probability:.4,odds:3}];
 assert.equal(S.allocate(tickets,states,1000,120,30000,300).minimumPayout,3000);
 assert.ok(S.allocate(tickets,states,1000,120,30000,301).error);
});
test('value marks can move off the score leader without modifying scores or ranking',()=>{
 const runners=[.55,.5,.36,.32,.25,.18].map((p,i)=>({num:i+1,score:7-i,top3Probability:p,winProbability:p/3}));
 const tickets=runners.map(h=>({type:'win',nums:[h.num],probability:h.winProbability}));
 const original=JSON.stringify(runners);
 const odds=[3,9,6,13,7,20];
 const marks=S.valueMarks({runners,tickets},t=>odds[t.nums[0]-1]);
 assert.equal(marks.get(2),'◎');
 assert.equal(marks.get(1),'○');
 assert.equal(marks.get(4),'▲');
 assert.equal(marks.get(6),'☆');
 assert.equal(JSON.stringify(runners),original);
 const fallback=S.valueMarks({runners,tickets},()=>undefined);
 assert.deepEqual([...fallback.values()],['◎','○','▲','△']);
});
test('marked axes and outsider enter combinations while score order is preserved',()=>{
 const marked={...rec,runners:rec.runners.map((h,i)=>({...h,mark:['○','△','◎','▲','☆'][i]}))};
 const s=S.shapes(marked,{useMarks:true});
 assert.deepEqual(s.axes,[3,1,4]);
 assert.ok(s.groups.some(g=>g.family==='one-axis'&&g.anchors[0].num===3&&g.tickets.some(t=>t.nums.includes(5))));
});
test('▲ ignores tiny win chances and △ includes qualified partners beyond seventh',()=>{
 const runners=[.22,.19,.14,.13,.11,.10,.07,.03,.01].map((p,i)=>({num:i+1,score:10-i,winProbability:p,top3Probability:p*2.5}));
 const tickets=runners.map(h=>({type:'win',nums:[h.num],probability:h.winProbability}));
 for(let i=2;i<=9;i++)tickets.push({type:'wide',nums:[1,i],probability:.1});
 for(let i=4;i<=8;i++)tickets.push({type:'trio',nums:[1,2,i],probability:.02});
 const marks=S.valueMarks({runners,tickets},t=>t.type==='trio'?55:t.type==='wide'?11:t.nums[0]===6?16:t.nums[0]===9?300:1);
 assert.equal(marks.get(6),'▲');
 assert.equal(marks.get(9),'☆');
 assert.equal(marks.get(8),'△');
 assert.ok([...marks.values()].filter(m=>m==='△').length>2);
 const weak=S.valueMarks({runners,tickets},t=>t.type==='wide'?20:1);
 assert.equal([...weak.values()].filter(m=>m==='△').length,1);
 const low=S.valueMarks({runners,tickets},t=>t.nums[0]===9?300:1);
 assert.equal(low.get(3),'▲');
 assert.equal(low.get(9),'☆');
});
test('simple plans check every joint payout after rounding and honor edited prices',()=>{
 const marks=new Map([[1,'◎'],[2,'○'],[3,'▲'],[4,'△'],[5,'☆']]);
 const states=M.scenarios(rec.runners);
 for(const budget of [100,700,1000,1700,5000]){
  const plans=S.simplePlans(marks,states,rows.length,t=>({...t,odds:t.type==='wide'?8:40}),budget,120,150);
  assert.ok(plans.hit);
  if(budget>=1000)assert.ok(plans.balanced&&plans.value);
  for(const g of Object.values(plans)){
   assert.equal(g.tickets.reduce((s,t)=>s+t.amount,0),budget);
   assert.ok(g.tickets.every(t=>t.amount>=100&&t.amount%100===0));
   const winning=states.map(s=>g.tickets.reduce((p,t)=>p+(M.hit(t.type,t.nums,s.nums,rows.length)?t.odds*t.amount:0),0)).filter(Boolean);
   assert.equal(g.minimumPayout,Math.min(...winning));
   assert.ok(g.minimumPayout>=budget*1.5&&g.rate>=1-1e-9);
  }
 }
 assert.deepEqual(S.simplePlans(marks,states,5,t=>({...t,odds:1}),1000,120,150),{});
});
test('simple plans allow a low paying quinella only with sufficient simultaneous wide coverage',()=>{
 const price=t=>({...t,odds:t.nums.join()!=='1,2'?0:t.type==='wide'?4:t.type==='quinella'?2:0});
 const marks=new Map([[1,'◎'],[2,'○'],[3,'▲']]);
 const states=[{nums:[1,2,4],p:.3},{nums:[1,4,2],p:.2},{nums:[3,4,5],p:.5}];
 const {balanced:g}=S.simplePlans(marks,states,5,price,1000,120,200);
 assert.ok(g&&g.minimumPayout>=2000);
 assert.equal(g.hit,.5);
 assert.equal(g.tickets.length,2);
 assert.deepEqual(S.simplePlans(marks,states,5,price,1000,120,400).balanced,undefined);
});
test('hit strategy uses its own floor without relaxing other strategies',()=>{
 const marks=new Map([[1,'◎'],[2,'○'],[3,'▲']]);
 const states=[{nums:[1,2,4],p:.6},{nums:[3,4,5],p:.4}];
 const price=t=>({...t,odds:2});
 const run=f=>S.simplePlans(marks,states,5,price,1000,120,300,f);
 const plans=run(200);
 assert.equal(plans.hit.minimumPayout,2000);
 assert.equal(plans.balanced,undefined);
 assert.equal(plans.value,undefined);
 assert.equal(run(201).hit,undefined);
});
