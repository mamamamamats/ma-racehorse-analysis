import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const html=fs.readFileSync(new URL('../index.html',import.meta.url),'utf8');
const source=html.slice(html.indexOf('async function applyRhcReviewJson('),html.indexOf('// AI回顧JSONの着順を'));
function setup(isNew=false){
 const prefix=isNew?'rhc-new-r':'rhc-add-';
 const grade={value:'B',dataset:{},matches:()=>true};
 const comment={value:'',matches:()=>false};
 const form={dataset:{horseName:'テスト馬'},style:{},previousElementSibling:{classList:{add(){}}},querySelector(s){if(s==='.rhc-new-rname')return isNew?{value:'新馬'}:null;if(s==='.'+prefix+'eval')return grade;if(s==='.'+prefix+'comment')return comment;return null;}};
 const box={value:''},msg={style:{}};
 const env={document:{getElementById:id=>id==='rhcReviewJsonInput'?box:msg,querySelector:()=>null,querySelectorAll:()=>[form]},saveRhcJsonRaceFinishes:async()=>({}),showToast(){}};
 vm.runInNewContext(source,env);
 return {grade,comment,async apply(row){box.value=JSON.stringify({horses:[{horseName:'テスト馬',...row}]});await env.applyRhcReviewJson();}};
}
for(const isNew of [false,true])test(`JSON grades replace untouched B (${isNew?'new':'existing'} horse)`,async()=>{
 for(const evalValue of ['S','A','B','C','D','F','ａ']){const f=setup(isNew);await f.apply({eval:evalValue,comment:'回顧本文'});assert.equal(f.grade.value,evalValue==='ａ'?'A':evalValue);assert.equal(f.comment.value,'回顧本文');}
});
test('manual B, manual other grades, and prior imports survive repeated imports',async()=>{
 const f=setup();f.grade.dataset.gradeEdited='true';await f.apply({eval:'S'});assert.equal(f.grade.value,'B');
 const g=setup();g.grade.value='C';await g.apply({eval:'A'});assert.equal(g.grade.value,'C');
 const h=setup();await h.apply({evaluation:'F'});await h.apply({rating:'A'});assert.equal(h.grade.value,'F');
});
test('missing and invalid grades preserve default B; comment input is preserved',async()=>{
 const f=setup();f.comment.value='手入力';await f.apply({eval:'不明',comment:'上書き'});assert.equal(f.grade.value,'B');assert.equal(f.comment.value,'手入力');assert.equal(f.grade.dataset.gradeEdited,undefined);await f.apply({comment:'本文'});assert.equal(f.grade.value,'B');
});
test('redraw retains imported grade and its edited state while other horses are saved',()=>{
 const before={value:'A',className:'rhc-add-eval search-input',dataset:{gradeEdited:'true'},matches:()=>true};
 const after={value:'B',dataset:{},matches:()=>true};
 const form=el=>({dataset:{horseName:'テスト馬'},style:{display:'none'},querySelectorAll:()=>[el],querySelector:()=>el});
 let active=form(before);
 const env={document:{querySelectorAll:s=>s==='.rhc-edit-form'?[active]:[],getElementById:()=>null},currentView:'week',selectedDate:'day',raceDays:[{id:'day'}],renderWeekContent(){active=form(after);}};
 vm.runInNewContext(html.slice(html.indexOf('function refreshActiveRaceGrid()'),html.indexOf('// AI基本回顧JSONを、')),env);
 env.refreshActiveRaceGrid();assert.equal(after.value,'A');assert.equal(after.dataset.gradeEdited,'true');
});
