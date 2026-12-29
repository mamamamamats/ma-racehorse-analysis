import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import C from '../race-competition-model.js';
const model={status:'fitted',coefficients:[.7,0,-.7],races:100},input=scores=>({engineVersion:'test',date:'20261229',fieldSize:scores.length,standard:true,horses:scores.map((score,i)=>({num:i+1,name:'馬'+(i+1),score}))}),near=(a,b)=>assert.ok(Math.abs(a-b)<1e-9,`${a} != ${b}`),sum=m=>[...m.values()].reduce((a,b)=>a+b,0);
test('one coherent ranking distribution sums to 100% and respects event containment',()=>{const r=C.distribution(input([8,7,6,5,4,3,2,1]),model);near(r.win.reduce((a,b)=>a+b,0),1);near(sum(r.quinella),1);near(sum(r.trio),1);near(sum(r.wide),3);near(r.place3.reduce((a,b)=>a+b,0),3);for(const [key,p]of r.trio){const ix=key.split(',').map(Number);for(let a=0;a<3;a++)for(let b=a+1;b<3;b++){const pair=[ix[a],ix[b]].sort((x,y)=>x-y).join(',');assert.ok(p<=r.wide.get(pair)+1e-12);}}for(const [key,p]of r.wide)for(const i of key.split(',').map(Number))assert.ok(p<=r.place3[i]+1e-12);});
test('a horse unchanged at seven points becomes less likely when its competitor strengthens',()=>{const a=C.distribution(input([8,7,6,5,4,3,2,1]),model),b=C.distribution(input([10,7,6,5,4,3,2,1]),model);assert.ok(b.win[1]<a.win[1]);assert.ok(b.win[0]>a.win[0]);});
test('missing-score runners keep probability mass without being treated as zero score',()=>{const r=C.distribution(input([8,7,6,5,4,3,null,null]),model);assert.ok(r.unknownWinProbability>0);assert.ok(r.win.slice(0,6).reduce((a,b)=>a+b,0)<1);near(r.win.reduce((a,b)=>a+b,0),1);const zero=C.distribution(input([8,7,6,5,4,3,0,0]),model);assert.notEqual(r.win[6],zero.win[6]);});
test('marks do not change probability and all ranks including lower-ranked triples are enumerated',()=>{const a=input([10,9,8,7,6,5,4,3,2,1]),cat={targetPercent:100,dataThrough:'20261227',method:'whole-field',competitionModels:{test:model}},before=JSON.stringify(a),r=C.recommend(a,cat);assert.equal(r.tickets.filter(t=>t.type==='trio').length,120);assert.equal(r.tickets.filter(t=>t.type==='win').length,10);assert.ok(r.tickets.some(t=>t.type==='trio'&&t.nums.includes(10)));const b=structuredClone(a);b.horses.forEach((h,i)=>h.mark=i===9?'☆':'◎');assert.deepEqual(C.recommend(b,cat).tickets.map(t=>t.probability),r.tickets.map(t=>t.probability));assert.equal(JSON.stringify(a),before);});
test('small fields use top two for place; unknown placeholders and known cancellations are handled',()=>{const a=input([7,6,5,4,3,2,1]),r=C.distribution(a,model);near(r.place2.reduce((a,b)=>a+b,0),2);near(r.horses.reduce((a,b)=>a+b.placeProbability,0),2);const b=input([7,6,5,4,3,2,1,0]);b.horses[7].status='取消';assert.equal(C.distribution(b,model).horses.length,7);const p={...input([7,6,5,4]),fieldSize:8};const d=C.distribution(p,model);assert.equal(d.horses.length,8);assert.ok(d.unknownWinProbability>0);});
test('extreme strengths remain finite and equal-score runners are exchangeable',()=>{const r=C.distribution(input([100,0,0,0]),{...model,coefficients:[10,5,-5]});for(const p of [...r.win,...r.trio.values()])assert.ok(Number.isFinite(p));near(sum(r.trio),1);const same=C.distribution(input([5,5,5,5]),model);same.win.forEach(p=>near(p,.25));});
test('published parameters are explicitly fitted without odds or prospective profit claims',()=>{const c=JSON.parse(fs.readFileSync(new URL('../ticket-advisor-catalog.json',import.meta.url)));assert.equal(c.schemaVersion,4);const m=c.competitionModels['shared-six-race-level-v3'];assert.equal(m.status,'fitted');assert.ok(m.races>=30);assert.equal(m.oddsUsed,false);assert.equal(m.marksUsed,false);assert.equal(m.productionEVValidated,false);});
test('manual simulation includes numbered unscored runners without changing the default pool',()=>{
 const data=input([8,null,6,5,4,3,2,null]);
 data.horses[2].status='除外';
 data.fieldSize=9;
 const catalog={competitionModels:{test:model}};
 const normal=C.recommend(data,catalog);
 const sim=C.recommend({...data,includeUnscored:true},catalog);
 assert.ok(normal.tickets.every(t=>!t.nums.includes(2)));
 assert.ok(sim.tickets.every(t=>!t.nums.includes(null)&&!t.nums.includes(3)));
 for(const type of ['win','place','wide','quinella','trio']){
  assert.ok(sim.tickets.some(t=>t.type===type&&t.nums.includes(2)&&t.probability>0));
 }
 near(sim.tickets.find(t=>t.type==='win'&&t.nums.includes(2)).probability,normal.runners[1].winProbability);
});
