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
  if(key!==raceKey){rows=[];raceKey=key;}
  rec=r;
  const S=window.TicketStructureModel;
  const prepared=S.prepare(r,payoutCatalog,context.engineVersion,{includeTrio:false});
  const best=S.select(prepared,{mode:'central'}).byFamily;
  plans=[best['one-axis'],best.single,best['wide-box'],best['quinella-box']].filter(Boolean);
 }
 function picker(){
  const horses=rec.runners.filter(h=>h.score!==null&&h.num!=null).sort((a,b)=>b.score-a.score);
  return '<label>券種 <select id="ta-type" onchange="TicketAdvisorUI.pick()">'+
    Object.entries(types).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')+'</select></label> '+
    [0,1,2].map(i=>`<select aria-label="馬${i+1}（スコア順）" id="ta-h${i}" ${i?'hidden':''}>`+
      horses.map((h,j)=>`<option value="${h.num}" ${i===j?'selected':''}>${h.num}番 ${esc(h.name)}（${h.score.toFixed(2)}）</option>`).join('')+'</select>').join(' ')+
    ' <button type="button" onclick="TicketAdvisorUI.add()">追加</button><p id="ta-note" role="status"></p>';
 }
 function pick(){
  const type=get('type').value;
  for(let i=1;i<3;i++)get('h'+i).hidden=i>=count[type];
  get('note').textContent=type==='trifecta'?'1着 → 2着 → 3着の順で選択':'';
 }
 function add(index){
  const type=get('type').value;
  const nums=Array.from({length:count[type]},(_,i)=>Number(get('h'+i).value));
  const note=get('note');
  let tickets=plans[index]?.tickets;
  if(!tickets){
   if(new Set(nums).size!==nums.length){note.textContent='異なる馬を選んでください。';return;}
   if(type==='trifecta'){
    const state=window.EstimatedPayoutModel.scenarios(rec.runners).find(s=>nums.every((n,i)=>n===s.nums[i]));
    if(state)tickets=[{type,nums,label:'三連単 '+nums.join('→'),probability:state.p}];
   }else{
    const t=rec.tickets.find(t=>id(t)===id({type,nums}));
    if(t)tickets=[t];
   }
  }
  if(!tickets){note.textContent='選択できる馬を確認してください。';return;}
  const before=rows.length;
  for(const t of tickets){
   if(rows.some(row=>id(row)===id(t)))continue;
   const estimate=t.estimate||window.EstimatedPayoutModel.estimate(rec.runners,t.nums,payoutCatalog?.models?.[context.engineVersion]?.[t.type]);
   rows.push({...t,amount:t.amount||100,central:estimate.central,odds:estimate.central??''});
  }
  note.textContent=rows.length===before?'追加済みです。':'';
  renderRows();
 }
 function renderRows(){
  get('rows').innerHTML=rows.map((t,i)=>`<div style="border-top:1px solid #8885;padding:12px 0">
   <strong>${esc(t.label)}</strong> <button type="button" onclick="TicketAdvisorUI.remove(${i})">削除</button>
   <div><label>金額 <input style="width:6em" type="number" min="100" step="100" value="${t.amount}" oninput="TicketAdvisorUI.edit(${i},'amount',this.value)"> 円</label>
   <label>オッズ <input style="width:6em" type="number" min="1" step="0.1" placeholder="入力" value="${t.odds}" oninput="TicketAdvisorUI.edit(${i},'odds',this.value)"> 倍</label>
   ${t.central?'<small>推定 '+price(t.central)+'倍</small>':''}</div>
   <div id="ta-result${i}"></div></div>`).join('');
  calculate();
 }
 const minimum=x=>Math.max(1,Math.ceil(x*10-1e-9)/10);
 function calculate(){
  const total=get('total');
  const validTarget=Number.isFinite(+target)&&target>0;
  const validAmounts=rows.every(t=>t.amount>=100&&t.amount%100===0);
  const stake=rows.reduce((s,t)=>s+Number(t.amount),0);
  const returns=rows.map(t=>t.odds>=1&&Number.isInteger(t.odds*10)?t.amount*t.probability*t.odds:null);
  const missing=returns.filter(v=>v===null).length;
  const sum=returns.reduce((s,v)=>s+(v??0),0);
  rows.forEach((t,i)=>{
   const single=minimum(target/100/t.probability);
   const available=validAmounts&&missing===Number(returns[i]===null);
   const combined=minimum((stake*target/100-(sum-(returns[i]??0)))/(t.amount*t.probability));
   const line=(label,n)=>label+' '+price(n)+'倍以上'+(returns[i]!==null&&t.odds>=n?' ✓ 購入候補':'');
   get('result'+i).textContent=validTarget?line('単独',single)+(rows.length>1?' ／ 全体で必要 '+(available?line('',combined):'—'):''):'';
  });
  total.textContent=!rows.length?'買い目を追加してください。':!validTarget?'目標回収率を入力してください。':!validAmounts?'金額は100円単位で入力してください。':missing?'オッズを1.0倍以上、0.1倍単位で入力してください。':
   `${rows.length}点 合計 ${stake.toLocaleString()}円 ／ 期待払戻 ${Math.round(sum).toLocaleString()}円 ／ 期待回収率 ${pct(sum/stake)}（${sum+1e-9>=stake*target/100?'目標達成':'目標未満'}）`;
 }
 function body(){
  const heading='<h3>推定推奨馬券</h3>';
  if(!catalog)return heading+(error?'読み込みに失敗しました。':'読み込み中…');
  const r=window.TicketAdvisorModel.lookup(context,catalog);
  if(r.held)return heading+esc(r.held);
  prepare(r);
  const recommendations=plans.map((g,i)=>`<div style="margin:12px 0"><strong>${esc(g.label)}</strong>　${g.tickets.length}点 各${g.tickets[0].amount}円
    <button type="button" onclick="TicketAdvisorUI.add(${i})">購入予定に追加</button>
    <div class="pa-muted">${g.tickets.map(t=>esc(t.label)+' '+price(t.scenarioOdds)+'倍').join(' ／ ')}</div></div>`).join('');
  return heading+(recommendations||'<p>推奨馬券はありません。</p>')+
   `<h3>配当シミュレーション</h3>
   <label>目標回収率 <input style="width:5em" type="number" min="1" value="${target}" oninput="TicketAdvisorUI.goal(this.value)"> %</label>
   <p class="pa-muted">スコア順で選択。推定オッズは実オッズに変更できます。</p>
   ${picker()}<div id="ta-rows"></div><strong id="ta-total" aria-live="polite"></strong>
   <p class="pa-muted">全体で必要な倍率は、ほかの買い目のオッズを固定した場合の目安です。</p>`;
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
  if(el&&context){el.innerHTML=body();if(get('rows'))renderRows();}
 }
 function load(){if(pending||catalog&&Date.now()-loadedAt<6*60*60*1000)return;pending=(async()=>{try{const q=await fetch(new URL('ticket-advisor-catalog.json?v=20261228-whole1',document.baseURI),{cache:'no-store'});if(!q.ok)throw Error('catalog unavailable');const data=await q.json();if(data.schemaVersion!==4||!data.competitionModels)throw Error('invalid model');catalog=data;loadedAt=Date.now();error='';try{const p=await fetch(new URL('estimated-payout-catalog.json?v=20261229-est1',document.baseURI),{cache:'no-store'});if(p.ok)payoutCatalog=await p.json();}catch{payoutCatalog=null;}}catch(e){error=e.message;}finally{pending=null;refresh();}})();}
 window.TicketAdvisorUI={winOddsHTML,pick,add,
  remove(i){rows.splice(i,1);renderRows();},
  edit(i,key,value){rows[i][key]=value;calculate();},
  goal(value){target=value;calculate();},
  html(input){
   context=input;
   if(!error)load();
   const content=body();
   queueMicrotask(()=>{if(get('rows'))renderRows();});
   return '<section class="pa-panel" id="ticketAdvisorPanel">'+content+'</section>';
  }
 };
})();
