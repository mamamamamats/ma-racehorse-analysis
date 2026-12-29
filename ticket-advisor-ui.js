(()=>{
 'use strict';let catalog=null,pending=null,error='',context=null,loadedAt=0,payoutCatalog=null;
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),pct=v=>(100*v).toFixed(1)+'%',price=v=>v.toLocaleString('ja-JP',{minimumFractionDigits:1,maximumFractionDigits:1});
 const types={win:'単勝',place:'複勝',wide:'ワイド',quinella:'馬連',trio:'三連複',trifecta:'三連単'};
 const count={win:1,place:1,wide:2,quinella:2,trio:3,trifecta:3};
 const id=t=>t.type+':'+(t.type==='trifecta'?t.nums:[...t.nums].sort((a,b)=>a-b)).join('-');
 const get=name=>document.getElementById('ta-'+name);
 let raceKey,rec,plans,rows=[],target=100;
 function prepare(r){
  const key=JSON.stringify([context.raceId,context.date,context.engineVersion,context.horses]);
  if(key!==raceKey){lastBatch.clear();rows=[];raceKey=key;}
  rec=r;
  const S=window.TicketStructureModel;
  const prepared=S.prepare(r,payoutCatalog,context.engineVersion,{includeTrio:false});
  const best=S.select(prepared,{mode:'central'}).byFamily;
  plans=[best['one-axis'],best.single,best['wide-box'],best['quinella-box']].filter(Boolean);
 }
 let lastBatch=new Set(),mode='normal',groups=[],page=0,ordered;
 const size=12;
 function picker(){
  mode='normal';groups=[];ordered=null;activeRows=null;page=0;
  return `<div class="ta-builder"><div class="ta-bar">
   <label>券種 <select id="ta-type" onchange="TicketAdvisorUI.pick('normal')">${Object.entries(types).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select></label>
   <label>各 <input id="ta-unit" type="number" min="100" step="100" value="100" oninput="TicketAdvisorUI.preview()"> 円</label></div>
   ${rec.runners.some(h=>h.num!=null&&h.score===null)?'<p class="pa-muted">未評価馬は共通の推定勝率で試算します。該当する買い目はオッズを入力してください。</p>':''}
   <div id="ta-select">${selection('win')}</div>
   <button class="ta-action" type="button" id="ta-add" onclick="TicketAdvisorUI.add()">購入予定に追加</button>
   <div id="ta-note" role="status"></div></div>`;
 }
 function selection(type){
  const horses=rec.runners.filter(h=>h.num!=null).sort((a,b)=>
   (b.score??-Infinity)-(a.score??-Infinity)||a.num-b.num);
  const scoreLabel=h=>h.score===null?'未評価':h.score.toFixed(2);
  const n=count[type],ordered=type==='trifecta';
  const tabs=n===1?'':`<div class="ta-tabs">${Object.entries({normal:'通常',box:'BOX',form:'フォーメーション'}).map(([k,v])=>`<button type="button" aria-pressed="${mode===k}" onclick="TicketAdvisorUI.pick('${k}')">${v}</button>`).join('')}</div>`;
  const label=i=>(i+1)+(ordered?'着':'頭目');
  if(mode==='normal')return tabs+'<div class="ta-normal">'+Array.from({length:n},(_,i)=>`<label>${label(i)} · スコア順<select id="ta-h${i}" onchange="TicketAdvisorUI.preview()">${horses.map((h,j)=>`<option value="${h.num}" ${i===j?'selected':''}>${h.num}番 ${esc(h.name)}（${scoreLabel(h)}）</option>`).join('')}</select></label>`).join('')+'</div>';
  groups=Array.from({length:mode==='box'?1:n},()=>new Set());
  return tabs+`<div class="ta-grid" style="--cols:${groups.length}"><span>スコア順</span>${groups.map((_,i)=>`<span>${mode==='box'?'選択':ordered?label(i):(i+1)+'列目'}</span>`).join('')}
   ${horses.map(h=>`<span><b>${h.num}</b> ${esc(h.name)} <small>${scoreLabel(h)}</small></span>`+groups.map((_,i)=>`<button type="button" aria-label="${h.num}番 ${label(i)}" aria-pressed="false" onclick="TicketAdvisorUI.toggle(this,${i},${h.num})">${h.num}</button>`).join('')).join('')}</div>`;
 }
 function pick(next){
  get('note').textContent='';
  mode=next;
  get('select').innerHTML=selection(get('type').value);
  preview();
 }
 function combinations(type,sets){
  const unique=new Map();
  function visit(nums){
   if(nums.length===count[type]){
    const t={type,nums};
    unique.set(id(t),t);
    return;
   }
   for(const num of sets[sets.length===1?0:nums.length])if(num&&!nums.includes(num))visit([...nums,num]);
  }
  visit([]);
  return [...unique.values()];
 }
 function selected(){
  const type=get('type').value;
  return combinations(type,mode==='normal'?Array.from({length:count[type]},(_,i)=>[Number(get('h'+i).value)]):groups);
 }
 function preview(){
  const existing=new Set(rows.map(id));
  const picks=selected();
  const n=picks.filter(t=>!existing.has(id(t))).length,unit=Number(get('unit').value);

  get('add').disabled=!n||!(unit>=100&&unit%100===0);
  get('add').textContent=!n?(picks.length?'すべて追加済み':'異なる馬を選択してください'):get('add').disabled?'100円単位で入力してください':`${n}点を追加 · ${(unit*n).toLocaleString()}円`;
 }
 function add(index){
  const unit=Number(get('unit').value);
  const note=get('note');
  let tickets=plans[index]?.tickets;
  if(!tickets){
   if(!(unit>=100&&unit%100===0)){preview();return;}
   const picks=selected();
   if(!picks.length){preview();return;}
   if(picks[0].type==='trifecta'){
    ordered??=new Map(window.EstimatedPayoutModel.scenarios(rec.runners).map(s=>[s.nums.join('-'),s.p]));
    tickets=picks.map(t=>({...t,label:'三連単 '+t.nums.join('→'),probability:ordered.get(t.nums.join('-'))}));
   }else{
    const lookup=new Map(rec.tickets.map(t=>[id(t),t]));
    tickets=picks.map(t=>lookup.get(id(t)));
   }
  }
  if(tickets.some(t=>!t?.probability)){note.textContent='組み合わせを確認してください。';return;}
  const existing=new Set(rows.map(id));
  const batch=[];
  for(const t of tickets){
   if(existing.has(id(t)))continue;
   const estimate=t.estimate||(t.type==='trifecta'?{}:window.EstimatedPayoutModel.estimate(rec.runners,t.nums,payoutCatalog?.models?.[context.engineVersion]?.[t.type]));
   batch.push({...t,unscored:rec.runners.some(h=>h.score===null&&t.nums.includes(h.num)),amount:t.amount||unit,central:estimate.central,odds:estimate.central??''});
  }
  if(batch.length)lastBatch=new Set(batch);
  rows.unshift(...batch);
  page=0;
  note.textContent=batch.length+'点追加'+(batch.length<tickets.length?' · 重複分は追加済みの金額を維持':'');
  renderRows();
 }
 function renderRows(){
  preview();
  page=Math.max(0,Math.min(page,Math.ceil(rows.length/size)-1));
  const start=page*size;
  const nav=rows.length<=size?'':`<div class="ta-bar"><button type="button" onclick="TicketAdvisorUI.turn(-1)" ${page?'':'disabled'}>前へ</button>${start+1}〜${Math.min(start+size,rows.length)} / ${rows.length}点<button type="button" onclick="TicketAdvisorUI.turn(1)" ${start+size>=rows.length?'disabled':''}>次へ</button></div>`;
  const undoCount=rows.filter(t=>lastBatch.has(t)).length;
  const undo=undoCount?`<button type="button" onclick="TicketAdvisorUI.undo()">直前の追加を取り消す（${undoCount}点）</button>`:'';
  get('rows').innerHTML=undo+nav+rows.slice(start,start+size).map((t,j)=>{
   const i=start+j;
   return `<article class="ta-card">
   <div class="ta-bar"><strong>${esc(t.label)}${t.unscored?'（未評価含む）':''}</strong><button type="button" onclick="TicketAdvisorUI.remove(${i})">削除</button></div>
   <div class="ta-need" id="ta-result${i}"></div>
   ${rows.length>1?'<small>この馬券の的中率 '+chance(t.probability,false)+'</small>':''}
   <div class="ta-bar"><label>金額 <input type="number" min="100" step="100" value="${t.amount}" oninput="TicketAdvisorUI.edit(${i},'amount',this.value)"> 円</label>
   <label>試算オッズ <input type="number" min="1" step="0.1" placeholder="入力" value="${t.odds}" oninput="TicketAdvisorUI.edit(${i},'odds',this.value)"> 倍</label></div>
   <small>${t.central?'推定オッズ '+price(t.central)+'倍':'実オッズを入力してください'}</small></article>`;
  }).join('')+nav;
  calculate();
 }
 const minimum=x=>Math.max(1,Math.ceil(x*10-1e-9)/10);
 // Each ordered finish contributes once, even when several tickets pay.
 let outcomes,activeRows;
 function selectedOutcomes(){
  if(activeRows?.length===rows.length&&rows.every((t,i)=>t===activeRows[i]))return outcomes;
  activeRows=rows.slice();
  const positions=new Map(rows.map((t,i)=>[id(t),i]));
  outcomes=window.EstimatedPayoutModel.scenarios(rec.runners).map(({nums,p})=>{
   const winners=[];
   function include(type,...numbers){
    if(numbers.includes(null))return;
    const i=positions.get(id({type,nums:numbers}));
    if(i!==undefined)winners.push(i);
   }
   const [a,b,c]=nums;
   include('win',a);
   include('place',a);include('place',b);
   if(rec.runners.length>=8)include('place',c);
   include('quinella',a,b);
   include('wide',a,b);include('wide',a,c);include('wide',b,c);
   include('trio',a,b,c);
   include('trifecta',a,b,c);
   return {p,winners};
  });
  return outcomes;
 }
 function chance(value,all){
  if(all)return '100%';
  if(value>=.9995)return '99.9%超';
  return value>0&&value<.0005?'0.1%未満':pct(value);
 }
 function showRisk(stake,ready){
  const panel=get('risk');
  if(!rows.length){panel.innerHTML='';return;}
  const payouts=rows.map(t=>Math.round(t.amount*t.odds));
  let hit=0,covered=0,alwaysHit=true,alwaysCovered=true;
  for(const {p,winners} of selectedOutcomes()){
   if(!winners.length){alwaysHit=alwaysCovered=false;continue;}
   hit+=p;
   if(ready&&winners.reduce((sum,i)=>sum+payouts[i],0)>=stake)covered+=p;
   else alwaysCovered=false;
  }
  panel.innerHTML=`<div>${rows.length===1?'この馬券の的中率':'1点以上の的中率'}<strong>${chance(hit,alwaysHit)}</strong></div>
   <div>購入額を回収する確率<strong>${ready?chance(covered,alwaysCovered):'—'}</strong></div>`;
 }
 function calculate(){
  const total=get('total');
  const validTarget=Number.isFinite(+target)&&target>0;
  const validAmounts=rows.every(t=>t.amount>=100&&t.amount%100===0);
  const stake=rows.reduce((s,t)=>s+Number(t.amount),0);
  const returns=rows.map(t=>t.odds>=1&&Number.isInteger(t.odds*10)?t.amount*t.probability*t.odds:null);
  const missing=returns.filter(v=>v===null).length;
  const sum=returns.reduce((s,v)=>s+(v??0),0);
  rows.slice(page*size,page*size+size).forEach((t,j)=>{
   const i=page*size+j;
   const available=validAmounts&&missing===Number(returns[i]===null);
   const required=rows.length===1?minimum(target/100/t.probability):
    minimum((stake*target/100-(sum-(returns[i]??0)))/(t.amount*t.probability));
   const label=rows.length===1?'この馬券で目標達成':'この組み合わせで目標達成';
   const candidate=returns[i]!==null&&t.odds>=required;
   get('result'+i).textContent=!validTarget||!validAmounts?'':!available?'ほかのオッズを入力すると必要倍率を表示':
    label+'に必要なオッズ '+price(required)+'倍以上'+(candidate?' ✓ 購入候補':'');
  });
  showRisk(stake,validAmounts&&!missing);
  get('hint').textContent=!rows.length?'':(rows.length>1?'必要オッズは、ほかの買い目の倍率を固定して計算します。':'')+
   '期待払戻は的中率を織り込んだ平均額です。購入額の回収には収支ゼロを含みます。';
  total.textContent=!rows.length?'買い目を追加してください。':!validTarget?'目標回収率を入力してください。':!validAmounts?'金額は100円単位で入力してください。':missing?rows.length+'点 · '+stake.toLocaleString()+'円 ／ あと'+missing+'点のオッズを入力（1.0倍以上、0.1倍単位）':
   `${rows.length}点 合計 ${stake.toLocaleString()}円 ／ 期待払戻 ${Math.round(sum).toLocaleString()}円 ／ 期待回収率 ${pct(sum/stake)}（${sum+1e-9>=stake*target/100?'目標達成':'目標未満'}）`;
 }
 function body(){
  const heading='<h3>推定推奨馬券</h3>';
  if(!catalog)return heading+(error?'読み込みに失敗しました。':'読み込み中…');
  const r=window.TicketAdvisorModel.lookup({...context,includeUnscored:true},catalog);
  if(r.held)return heading+esc(r.held);
  prepare(r);
  const recommendations=plans.map((g,i)=>`<div class="ta-card"><strong>${esc(g.label)}</strong>　${g.tickets.length}点 各${g.tickets[0].amount}円
    <button type="button" onclick="TicketAdvisorUI.add(${i})">購入予定に追加</button>
    <div class="pa-muted">推定オッズ　${g.tickets.map(t=>esc(t.label)+' '+price(t.scenarioOdds)+'倍').join(' ／ ')}</div></div>`).join('');
  return heading+(recommendations||'<p>推奨馬券はありません。</p>')+
   `<h3>配当シミュレーション</h3>
   <label>目標回収率 <input style="width:5em" type="number" min="1" value="${target}" oninput="TicketAdvisorUI.goal(this.value)"> %</label>
   <p class="ta-help"><b>推定オッズ</b> は過去の配当からの予測です。試算欄は実オッズに書き換えられます。</p>
   ${picker()}<h4>購入予定</h4><div id="ta-total" aria-live="polite"></div>
   <div id="ta-risk"></div><p id="ta-hint" class="pa-muted"></p><div id="ta-rows"></div>`;

 }
 function winOddsText(input,num){
  const horse=input?.horses?.find(h=>Number(h.num)===Number(num));
  if(input?.standard===false||horse?.score==null||!Number.isFinite(horse.score)||!payoutCatalog||!window.EstimatedPayoutModel)return '想定単勝オッズ：—';
  const entry=payoutCatalog.models?.[input.engineVersion]?.win;
  if(!entry)return '想定単勝オッズ：—';
  const estimate=window.EstimatedPayoutModel.estimate(input.horses,[Number(num)],entry);
  return '想定単勝オッズ：'+(estimate.held?'—':price(estimate.central)+'倍');
 }
 function winOddsHTML(input,num){return '<small class="pa-prediction-win-odds" data-win-odds-num="'+esc(num)+'" data-win-odds-race="'+esc(input.raceId)+'" title="過去の的中配当とスコア構成からの中心推定。実オッズではありません。推定対象外は—。">'+esc(winOddsText(input,num))+'</small>';}
 function refreshWinOdds(){if(!context)return;document.querySelectorAll('[data-win-odds-num]').forEach(el=>{if(el.dataset.winOddsRace===String(context.raceId))el.textContent=winOddsText(context,Number(el.dataset.winOddsNum));});}
 function refresh(){
  refreshWinOdds();
  const el=document.getElementById('ticketAdvisorPanel');
  if(el&&context){el.innerHTML=body();if(get('rows')){renderRows();}}
 }
 function load(){if(pending||catalog&&Date.now()-loadedAt<6*60*60*1000)return;pending=(async()=>{try{const q=await fetch(new URL('ticket-advisor-catalog.json?v=20261228-whole1',document.baseURI),{cache:'no-store'});if(!q.ok)throw Error('catalog unavailable');const data=await q.json();if(data.schemaVersion!==4||!data.competitionModels)throw Error('invalid model');catalog=data;loadedAt=Date.now();error='';try{const p=await fetch(new URL('estimated-payout-catalog.json?v=20261229-est1',document.baseURI),{cache:'no-store'});if(p.ok)payoutCatalog=await p.json();}catch{payoutCatalog=null;}}catch(e){error=e.message;}finally{pending=null;refresh();}})();}
 window.TicketAdvisorUI={winOddsHTML,pick,add,preview,
  undo(){
   rows=rows.filter(t=>!lastBatch.has(t));
   lastBatch.clear();
   get('note').textContent='追加を取り消しました。';
   renderRows();
  },
  turn(delta){page+=delta;renderRows();get('total').scrollIntoView({block:'center'});},
  toggle(button,i,num){
   const group=groups[i];
   if(group.has(num))group.delete(num);else group.add(num);
   button.setAttribute('aria-pressed',String(group.has(num)));
   preview();
  },
  remove(i){rows.splice(i,1);renderRows();},
  edit(i,key,value){rows[i][key]=value;calculate();},
  goal(value){target=value;calculate();},
  html(input){
   context=input;
   if(!error)load();
   const content=body();
   queueMicrotask(()=>{if(get('rows')){renderRows();}});
   return '<section class="pa-panel" id="ticketAdvisorPanel">'+content+'</section>';
  }
 };
})();
