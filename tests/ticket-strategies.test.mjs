import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import vm from 'node:vm';
const req=createRequire(import.meta.url);
function advisor(){
 const window={TicketStructureModel:req('../ticket-structure-model'),TicketAdvisorModel:req('../ticket-advisor-model'),EstimatedPayoutModel:req('../estimated-payout-model')};
 const fetch=async url=>({ok:true,json:async()=>req('..'+url.pathname)});
 vm.runInNewContext(readFileSync(req.resolve('../ticket-advisor-ui'),'utf8'),{window,fetch,URL,document:{baseURI:'https://example.org/',getElementById:()=>null}});
 return window.TicketAdvisorUI;
}
test('snapshot uses default budget and all three strategy slots',async()=>{
 const ui=advisor();
 const record={engineVersion:'shared-six-race-level-v3',weights:{overall:3,venue:3,distance:3,condition:3,form:3,lap:3},horses:[4.88,3.8,4.21,2.97,5.57,null,2.33,3.91,5.03,5.33,4.76,2.05,4.11,2.99].map((score,i)=>({num:i+1,score}))};
 await ui.attach(record);
 const s=record.ticketStrategies;
 assert.deepEqual(Object.keys(s.picks),['balanced','hit','value']);
 assert.equal(s.target,120);
 assert.equal(s.minReturn,300);
 assert.equal(s.hitFloor,200);
 for(const [key,g] of Object.entries(s.picks)){
  if(!g)continue;
  assert.equal(g.tickets.reduce((n,t)=>n+t.amount,0),1000);
  if(key==='value')assert.ok(g.hit>=.08-1e-12);
  if(key==='hit')assert.ok(g.tickets.every(t=>['win','place','wide'].includes(t.type)));
 }
});
test('sum simultaneous payouts once per race and exclude unresolved tickets',()=>{
 const p={ticketStrategies:{version:1,picks:{balanced:{tickets:['wide','quinella'].map(type=>({type,nums:[2,1],amount:500}))},hit:null,value:{tickets:[{type:'win',nums:[1],amount:1000}]}}}};
 const table={confirmed:true,payouts:[{numbers:[1,2],yen:160}]};
 const t=advisor().summarize([{p,resultDoc:{result:{horses:[],payouts:{types:{wide:table,quinella:table}}}}}]);
 assert.equal(t.balanced.paid,1600);
 assert.equal(t.balanced.hits,1);
 assert.equal(t.balanced.recovered,1);
 assert.equal(t.hit.skip,1);
 assert.equal(t.value.unknown,1);
 assert.equal(t.value.stake,0);
});
