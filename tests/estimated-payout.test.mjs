import test from 'node:test';import assert from 'node:assert/strict';import {createRequire} from 'node:module';const require=createRequire(import.meta.url),M=require('../estimated-payout-model.js');
const rows=[{num:1,score:5,winProbability:.25},{num:2,score:4,winProbability:.25},{num:3,score:3,winProbability:.25},{num:4,score:2,winProbability:.25}];
test('joint quarter Kelly matches single-ticket closed form after rounding',()=>{const p=M.allocate(rows,[{type:'win',nums:[1],scenarioOdds:5}]);assert.equal(p.spent,700);assert.equal(p.unspent,300);});
test('no price candidate never spends the budget',()=>assert.equal(M.allocate(rows,[]).spent,0));
test('negative EV rejected by log-wealth optimizer',()=>assert.equal(M.allocate(rows,[{type:'win',nums:[1],scenarioOdds:3}]).spent,0));
test('same-event bets do not multiply exposure and budget stays bounded',()=>{const p=M.allocate(rows,[{type:'win',nums:[1],scenarioOdds:5},{type:'win',nums:[1],scenarioOdds:5}]);assert.ok(p.spent<=700);assert.ok(p.tickets.every(t=>t.amount%100===0));});
test('joint states preserve mutually exclusive wins and wide correlation',()=>{const ss=M.scenarios(rows);assert.equal(ss.length,24);assert.ok(Math.abs(ss.reduce((s,x)=>s+x.p,0)-1)<1e-10);assert.equal(ss.filter(s=>M.hit('wide',[1,2],s.nums,4)).length,12);assert.equal(M.hit('place',[1],[3,2,1],4),false);});
test('unsupported high payouts are held instead of invented lower bounds',()=>{const m={model:{coefficients:[10,0,0,0,0,0],smearing:1,featureMin:[-100,-100,-100,-100,-100,-100],featureMax:[100,100,100,100,100,100]},calibration:{heldoutSamples:30,logResidualP10:-1,logResidualP90:1}};assert.ok(M.estimate(rows,[1],m).held);});
test('missing score and unsupported budgets are rejected',()=>{assert.equal(M.features([{num:1,score:null}],[1]),null);assert.throws(()=>M.allocate(rows,[],{bankroll:NaN}));});
test('browser payout estimates match Python-generated training artifact',()=>{const fs=require('fs'),root=new URL('../maintenance/prediction-research/20261229-estimated-market/',import.meta.url),input=JSON.parse(fs.readFileSync(new URL('example-input.json',root))),expected=JSON.parse(fs.readFileSync(new URL('example-estimates.json',root))),catalog=JSON.parse(fs.readFileSync(new URL('../estimated-payout-catalog.json',import.meta.url)));for(const t of expected){const e=M.estimate(input.race.runners,t.nums,catalog.models[input.race.engine][t.type]);assert.equal(Boolean(e.held),Boolean(t.held));if(!e.held){assert.equal(e.central,t.conditionalPayoutEstimate);assert.equal(e.low,t.lowerScenario);assert.equal(e.high,t.upperScenario);}}});
test('ordered bets respect finishing order and sum over unrestricted places',()=>{
 const states=M.scenarios(rows);
 for(const [type,nums,p] of [['exacta',[1,2],1/12],['trifecta',[1,2,3],1/24]]){
  const hit=states.filter(s=>M.hit(type,nums,s.nums,4));
  assert.ok(Math.abs(hit.reduce((v,s)=>v+s.p,0)-p)<1e-10);
  assert.ok(hit.every(s=>!M.hit(type,[...nums].reverse(),s.nums,4)));
  assert.notDeepEqual(M.features(rows,nums,true),M.features(rows,[...nums].reverse(),true));
  for(const catalog of Object.values(require('../estimated-payout-catalog.json').models)){
   const model=catalog[type].model;
   assert.equal(model.ordered,true);
   assert.equal(model.coefficients.length,M.features(rows,nums,true).length);
  }
 }
});
test('win market uses recent finishes consistently and preserves the legacy fallback',()=>{
 const entry=require('../estimated-payout-catalog.json').models['shared-six-v2'].win;
 const field=rows.map((h,i)=>({...h,score:4,recentReviews:[{evaluation:'B',comment:(i+1)+'着。'}]}));
 const price=n=>M.estimate(field,[n],entry,'win').central;
 assert.ok(price(1)<price(4));
 const saved=field.map(({recentReviews:[r],...h})=>({...h,recentForm:{races:[{eval:r.evaluation,comment:r.comment}]}}));
 assert.equal(M.estimate(saved,[1],entry,'win').central,price(1));
 assert.deepEqual(M.estimate(rows,[1],entry,'place'),M.estimate(rows,[1],entry));
 assert.ok(Math.abs(field.reduce((s,h)=>s+.8/price(h.num),0)-1)<.03);
});
test('market estimates respect finish order and recent form for all six payout types',()=>{
 const entries=require('../estimated-payout-catalog.json').models['shared-six-v2'];
 const field=rows.map(h=>({...h,recentReviews:[{evaluation:'B',comment:'5着。'}]}));
 for(const type of ['place','wide','quinella','exacta','trio','trifecta']){
  const ns=[1,2,3].slice(0,type==='place'?1:type.startsWith('tri')?3:2);
  const estimate=nums=>M.estimate(field,nums,entries[type],type);
  const a=estimate(ns),b=estimate([...ns].reverse());
  assert.ok(a.low<=a.central&&a.central<=a.high&&!a.actualOdds);
  assert.equal(a.central!==b.central,['exacta','trifecta'].includes(type));
  field[0].recentReviews[0].comment='1着。';
  assert.ok(estimate(ns).central<a.central,type);
  field[0].recentReviews[0].comment='5着。';
  assert.ok(estimate([99]).held);
 }
});
