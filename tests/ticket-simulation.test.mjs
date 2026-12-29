import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFileSync} from 'node:fs';

test('mixed stakes, threshold rounding, missing odds and removal',async()=>{
 const fields={unit:{value:'100'},type:{value:'win'},h0:{value:'1'},h1:{value:'2'},h2:{value:'3'}};
 const document={baseURI:"https://example.org/",querySelectorAll:()=>[],getElementById:key=>fields[key.slice(3)]??={}};
 const window={EstimatedPayoutModel:{
  estimate:()=>({held:true}),
  scenarios:()=>[{nums:[1,2,3],p:.03},{nums:[1,3,2],p:.22},{nums:[2,1,3],p:.75}]
 }};
 const script=readFileSync(new URL('../ticket-advisor-ui.js',import.meta.url),'utf8');
 const rec={runners:[{num:1,score:5}],tickets:[{type:'win',nums:[1],probability:.25,label:'単勝 1'}]};
 window.TicketAdvisorModel={lookup:()=>rec};
 window.TicketStructureModel={prepare:()=>({prepared:[]}),recommendPlans:()=>({plans:[]})};
 const fetch=async()=>({ok:true,json:async()=>({schemaVersion:4,competitionModels:{}})});
 vm.runInNewContext(script,{window,document,fetch,URL,queueMicrotask});
 const ui=window.TicketAdvisorUI;
 ui.html({raceId:1});
 await new Promise(resolve=>setImmediate(resolve));
 ui.goal(100);
 ui.add();
 ui.edit(0,'amount','300');
 ui.edit(0,'odds','5');
 ui.add();
 assert.match(fields.total.textContent,/1点 合計 300円/);
 fields.type.value='trifecta';
 ui.add();
 assert.match(fields.total.textContent,/入力/);
 assert.match(fields.result0.textContent,/この組み合わせ.*8.4倍以上/);
 assert.doesNotMatch(fields.result0.textContent,/33.4倍/);
 assert.match(fields.risk.innerHTML,/25.0%/);
 assert.match(fields.risk.innerHTML,/—/);
 ui.edit(0,'odds','8.3');
 assert.match(fields.total.textContent,/目標未満/);
 ui.edit(0,'odds','8.4');
 assert.match(fields.total.textContent,/目標達成/);
 ui.goal('120');
 assert.match(fields.result0.textContent,/35.0倍以上/);
 ui.remove(0);
 assert.match(fields.total.textContent,/125.0%/);
 assert.match(fields.result0.textContent,/この馬券.*4.8倍以上/);
 rec.tickets.push({type:'win',nums:[2],probability:.75,label:'単勝 2'});
 fields.type.value='win';fields.h0.value='2';
 ui.add();ui.edit(0,'odds','1.5');
 assert.match(fields.risk.innerHTML,/100%[\s\S]*25.0%/);
 assert.match(fields.total.textContent,/121.9%/);
 assert.match(fields.total.textContent,/的中時最低払戻額 150円.*最低条件未達/);
 ui.floor(400);
 assert.match(fields.result0.textContent,/16.0倍以上/);
});
