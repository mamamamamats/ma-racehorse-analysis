window.TicketAdvisorUI=(function createAdvisor(){
 'use strict';let catalog=null,pending=null,error='',context=null,loadedAt=0,payoutCatalog=null;
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),pct=v=>(100*v).toFixed(1)+'%',price=v=>v.toLocaleString('ja-JP',{minimumFractionDigits:1,maximumFractionDigits:1});
 const types={win:'単勝',place:'複勝',wide:'ワイド',quinella:'馬連',exacta:'馬単',trio:'三連複',trifecta:'三連単'};
 const count={win:1,place:1,wide:2,quinella:2,exacta:2,trio:3,trifecta:3};
 const isOrdered=type=>type==='exacta'||type==='trifecta';
 const id=t=>t.type+':'+(isOrdered(t.type)?t.nums:[...t.nums].sort((a,b)=>a-b)).join('-');
 const get=name=>document.getElementById('ta-'+name);
 let raceKey,rec,plans,rows=[],target=120,minReturn=300,hitFloor=200,budget=1000,preparedGroups=[],previous;
 let currentMarks=null;
 function refreshMarks(){
  if(!currentMarks||!context)return;
  document.querySelectorAll('[data-value-race]').forEach(el=>{
   if(el.dataset.valueRace!==String(context.raceId))return;
   el.textContent=el.dataset.valueNum?currentMarks.get(+el.dataset.valueNum)||'':
    '◎ 確率と期待値のバランス　○ 3着内重視　▲ 勝率と単勝妙味　△ 三連系の相手　☆ 穴候補';
  });
 }
 function prepare(r){
  const key=JSON.stringify([context.raceId,context.date,context.engineVersion,context.horses]);
  if(key!==raceKey){lastBatch.clear();rows=[];raceKey=key;}
  rec=r;
  ordered=null;
  for(const h of r.runners)h.mark=context.marks?.find(m=>Number(m.num)===h.num)?.mark??h.mark;
  const S=window.TicketStructureModel;
  const entries=payoutCatalog?.models?.[context.engineVersion];
  currentMarks=entries&&S.valueMarks?.(r,t=>window.EstimatedPayoutModel.estimate(r.runners,t.nums,entries[t.type],t.type).central);
  if(currentMarks)for(const h of r.runners)h.mark=currentMarks.get(h.num)||'';
  const prepared=S.prepare(r,payoutCatalog,context.engineVersion,{includeTrio:false,includeCombined:true,useMarks:!!currentMarks});
  preparedGroups=[...prepared.prepared];
 }
 function settingsOK(){
  return Number.isSafeInteger(budget/100)&&budget>=100&&target>=100&&target<=500;
 }
 // A triple can overlap a base bet. Compress the joint distribution once
 // per group, retaining all simultaneous payouts for the allocator.
 function triplePool(){
  const sorted=rec.runners.filter(h=>h.num!=null&&h.score!=null).sort((a,b)=>b.score-a.score||a.num-b.num);
  if(!currentMarks)return sorted.slice(0,7).map(h=>h.num);
  const marked=['◎','○','▲','☆','△'].flatMap(mark=>sorted.filter(h=>h.mark===mark));
  return [...new Set([...marked,...sorted])].slice(0,7).map(h=>h.num);
 }
 function tripleOptions(){
  const M=window.EstimatedPayoutModel;
  const nums=triplePool();
  const top=new Set(nums.slice(0,3));
  const partners=rec.runners.filter(h=>currentMarks?.get(h.num)==='△').map(h=>h.num);
  const withPartner=t=>t.nums.filter(n=>top.has(n)).length===2&&t.nums.some(n=>partners.includes(n));
  const candidates=[...rec.tickets.filter(t=>t.type==='trio'&&(t.nums.every(n=>nums.includes(n))||withPartner(t))),
   ...combinations('trifecta',[[...top],[...top],partners.filter(n=>!nums.includes(n))]).map(orderedTicket),
   ...combinations('trifecta',[nums]).map(orderedTicket)];
  const extras=[];
  for(const t of candidates){
   if(!t.nums.some(n=>top.has(n)))continue;
   const estimate=M.estimate(rec.runners,t.nums,payoutCatalog?.models?.[context.engineVersion]?.[t.type],t.type);
   if(!estimate.held)extras.push({...t,estimate});
  }
  return extras;
 }
 let extras=[],jointCache,selectedType='wide',breadth=3;
 function joint(tickets){
  const key=tickets.map(id).join('|');
  if(jointCache.has(key))return jointCache.get(key);
  const M=window.EstimatedPayoutModel,weights=new Map();
  for(const {nums,p} of finishes){
   let mask=0;
   tickets.forEach((t,i)=>{if(M.hit(t.type,t.nums,nums,rec.runners.length))mask|=1<<i;});
   weights.set(mask,(weights.get(mask)||0)+p);
  }
  const states=Array.from(weights,([mask,p])=>({mask,p}));
  if(jointCache.size>500)jointCache.clear();
  jointCache.set(key,states);
  return states;
 }
 let finishes=[];
 // Expand complete columns only. An unavailable price must not silently
 // turn a formation into a partial bet.
 function buildFormations(){
  const ranked=triplePool();
  const lookup=new Map(extras.map(t=>[id(t),t]));
  const result=[],seen=new Set();
  for(const type of ['trio','trifecta']){
   function expand(columns,axes,partners){
    const multi=!!axes;
    const picks=multi?window.TicketStructureModel.trifectaMulti(axes,partners):combinations(type,columns);
    if(picks.length<2||picks.length>(multi?36:12))return;
    const tickets=picks.map(t=>lookup.get(id(t)));
    if(tickets.some(t=>!t))return;
    const key=tickets.map(id).sort().join('|');
    if(seen.has(key))return;
    seen.add(key);
    const states=tickets.map((t,i)=>({winners:[i],p:t.probability}));
    states.push({winners:[],p:1-tickets.reduce((s,t)=>s+t.probability,0)});
    const description=multi?axes.length+'頭軸マルチ　軸 '+axes.join('・')+' ／ 相手 '+partners.join('・'):
     'フォーメーション '+columns.map(c=>c.join('・')).join(type==='trio'?' − ':' → ');
    result.push({tickets,states,multi,label:types[type]+' '+description+'（'+tickets.length+'点）'});
   }
   // Include every triangle even beyond the general seven-horse search pool.
   const core=ranked.slice(0,3);
   for(const a of core)for(const b of core){
    if(a===b)continue;
    const partners=rec.runners.filter(h=>currentMarks?.get(h.num)==='△'&&lookup.has(id({type,nums:[a,b,h.num]}))).map(h=>h.num);
    const third=core.find(n=>n!==a&&n!==b);
    if(third&&lookup.has(id({type,nums:[a,b,third]})))partners.unshift(third);
    for(let j=0;j<partners.length;j+=10){
     const group=partners.slice(j,j+10);
     if(group.length===1&&j)group.unshift(partners[0]);
     expand([[a],[b],group]);
    }
   }
   for(const a of ranked.slice(0,3)){
    const others=ranked.filter(n=>n!==a);
    if(type==='trifecta'){
     for(let k=2;k<=Math.min(4,others.length);k++)expand(null,[a],others.slice(0,k));
     for(const b of others.slice(0,3)){
      const rest=others.filter(n=>n!==b);
      for(let k=1;k<=rest.length;k++)expand(null,[a,b],rest.slice(0,k));
     }
    }
    for(const b of others.slice(0,3)){
     const rest=others.filter(n=>n!==b);
     for(let k=2;k<=rest.length;k++)expand([[a],[b],rest.slice(0,k)]);
    }
    for(let k=3;k<=others.length;k++)expand([[a],others.slice(0,2),others.slice(0,k)]);
   }
  }
  return result;
 }
 let formations=[];
 let strategies={};
 function recommendations(){
  strategies={};
  plans=[];
  if(!settingsOK())return '予算は100円単位、目標は100〜500%で指定してください。';
  const S=window.TicketStructureModel;
  if(!S.allocate)return '';
  const inputs=new Map(rows.map(t=>[id(t),t]));
  const priced=t=>{
   const input=inputs.get(id(t));
   return {...t,odds:input?+input.odds:t.estimate.central,edited:input&&+input.odds!==t.estimate.central};
  };

  const candidates=[],seen=new Set();
  let limited=false;
  function evaluate(tickets,states,label,formation=false,multi=false){
   if(tickets.length>budget/100)return;
   const key=tickets.map(id).sort().join('|');
   if(seen.has(key))return;
   seen.add(key);
   const result=S.allocate(tickets,states,+budget,+target,1000,minReturn);
   if(result.limited)limited=true;
   if(result.error)return;
   const plan={...result,label,formation,multi,tickets:tickets.map((t,i)=>({...t,amount:result.amounts[i]}))};
   candidates.push(plan);
  }
  for(const g of formations)evaluate(g.tickets.map(priced),g.states,g.label,!g.multi,g.multi);
  for(const g of preparedGroups)evaluate(g.tickets.map(priced),g.states,g.label);
  const singles=extras.map(priced).filter(t=>t.odds>=1);
  for(const t of singles)evaluate([t],[{mask:1,p:t.probability},{mask:0,p:1-t.probability}],t.label);
  const byReturn=(a,b)=>b.rate-a.rate||b.hit-a.hit;
  const high=(a,b)=>b.probability*b.odds-a.probability*a.odds;
  const bases=candidates.filter(g=>g.tickets.length<budget/100&&g.tickets.every(t=>count[t.type]<3));
  const shortlist=new Set([...bases.sort((a,b)=>b.hit-a.hit).slice(0,6),...bases.sort(byReturn).slice(0,4)]);
  for(const kind of ['win','wide','quinella','place']){
   const one=bases.find(g=>g.tickets.length===1&&g.tickets[0].type===kind);
   if(one)shortlist.add(one);
  }
  for(const type of ['trio','trifecta']){
   const ts=singles.filter(t=>t.type===type);
   const picks=new Set([...ts.sort(high).slice(0,4),...ts.sort((a,b)=>b.probability-a.probability).slice(0,3),...ts.sort((a,b)=>b.odds-a.odds).slice(0,2)]);
   const forms=candidates.filter(g=>g.formation&&g.tickets[0].type===type);
   const compact=[];
   for(const n of [2,3,4]){
    const subset=forms.filter(g=>g.tickets.length===n);
    if(subset.length)compact.push(subset.sort(byReturn)[0],subset.sort((a,b)=>b.hit-a.hit)[0]);
   }
   for(const base of shortlist)for(const f of new Set(compact)){
    const tickets=[...base.tickets,...f.tickets];
    if(tickets.length<=budget/100)evaluate(tickets,joint(tickets),base.label+' ＋ '+f.label+' ／ 合計'+tickets.length+'点',true);
   }
   for(const base of shortlist)for(const t of picks){
    const tickets=[...base.tickets,t];
    evaluate(tickets,joint(tickets),base.label+' ＋ '+t.label);
   }
  }
  // Keep low-EV components during combination generation only.
  for(let i=candidates.length-1;i>=0;i--)if(candidates[i].rate<1-1e-12)candidates.splice(i,1);

  for(const g of candidates){
   // Soft preference only for balanced plans. Never change reported hit/return.
   const pairs=g.tickets.filter(t=>['wide','quinella'].includes(t.type));
   const corePairs=pairs.length&&pairs.every(t=>t.nums.every(n=>['◎','○','▲'].includes(currentMarks?.get(n))));
   g.balance=g.hit*(corePairs?1.05:1);
  }
  candidates.sort((a,b)=>b.balance-a.balance||Number(b.met)-Number(a.met)||byReturn(a,b));
  // Keep a standalone triple only if it beats the best comparable
  // formation on balance. Compare mixed plans with the same base.
  for(const type of ['trio','trifecta']){
   const best=candidates.find(g=>g.formation&&g.tickets[0].type===type);
   const single=candidates.find(g=>g.tickets.length===1&&g.tickets[0].type===type);
   const baseKey=g=>g.tickets.filter(t=>count[t.type]<3).map(id).join('|');
   const mixed=new Map();
   for(const g of candidates){
    if(g.formation&&g.tickets.at(-1).type===type&&!mixed.has(baseKey(g)))mixed.set(baseKey(g),g);
   }
   for(let i=candidates.length-1;i>=0;i--){
    const g=candidates[i];
    if(!g.formation&&g.tickets.length>1&&g.tickets.at(-1).type===type){
     const alt=mixed.get(baseKey(g));
     if(alt&&g.balance<=alt.balance&&g.tickets[0].type!=='place')candidates.splice(i,1);
    }
    if(g.tickets.length!==1||g.tickets[0].type!==type)continue;
    if(g!==single||(best?g.balance<=best.balance:g!==candidates[0]))candidates.splice(i,1);
   }
  }
  function card(g,title){
   const i=plans.push(g)-1;
   return `<article class="ta-card">
   <div class="ta-bar"><strong>${title}</strong><span>${g.met?'目標達成':g.rate>=1?'目標未達':'期待回収率100%未満'}</span></div>
   <div class="ta-need">${esc(g.label)}</div>
   <div class="ta-bar"><b>推定的中率 ${chance(g.hit,g.all)}</b><b>期待回収率 ${pct(g.rate)}</b></div>
   <p>購入額回収確率 ${chance(g.hit,g.all)} ／ 期待払戻額 ${Math.round(g.expected).toLocaleString()}円<br><strong>的中時最低払戻額 ${g.minimumPayout.toLocaleString()}円</strong>（${pct(g.minimumPayout/budget)}）</p>
   ${g.tickets.map(t=>`<div class="ta-bar"><span>${esc(t.label)} ${t.nums.map(n=>currentMarks?.get(n)||'').join('')} · ${t.edited?'入力':'推定'} ${price(t.odds)}倍</span><strong>${t.amount}円</strong></div>`).join('')}
   <button class="ta-action" type="button" onclick="TicketAdvisorUI.add(${i})">購入予定に追加</button></article>`;
  }
  const quote=t=>{
   const estimate=window.EstimatedPayoutModel.estimate(rec.runners,t.nums,payoutCatalog?.models?.[context.engineVersion]?.[t.type],t.type);
   return priced({...t,estimate,label:types[t.type]+' '+t.nums.join(isOrdered(t.type)?'→':'－')});
  };
  const {balanced,hit,value:highPlan}=S.simplePlans(currentMarks,finishes,rec.runners.length,quote,+budget,+target,minReturn,hitFloor);
  for(const g of [balanced,hit,highPlan])if(g){
   const kinds=[...new Set(g.tickets.map(t=>types[t.type]))];
   g.label=kinds.join('＋')+'（'+g.tickets.length+'点）';
  }
  strategies={balanced,hit,value:highPlan};
  function show(plan,title,reason){
   return plan?card(plan,title):`<article class="ta-card"><strong>${title}</strong><p>見送り目安 · ${reason}</p></article>`;
  }
  const main=show(balanced,'バランス型（推奨）','最低回収率'+minReturn+'%と期待回収率100%以上を両立する案なし')
   +show(hit,'的中率重視','単勝・複勝・ワイドで最低回収率'+hitFloor+'%と期待回収率100%以上の案なし')
   +show(highPlan,'期待値重視','最低・期待回収率の条件と的中率8%以上を満たす案なし');
  const matching=candidates.filter(g=>!Object.values(strategies).some(plan=>plan&&plan.tickets.length===g.tickets.length&&plan.tickets.every(t=>g.tickets.some(u=>id(u)===id(t))))).filter(g=>selectedType==='multi'?g.multi:selectedType==='mix'?
   g.tickets.some(t=>count[t.type]===3)&&g.tickets.some(t=>count[t.type]<3):
   g.tickets.some(t=>t.type===selectedType));
  if(count[selectedType]===3){
   const priority=g=>g.formation?(g.tickets[0].type===selectedType?2:1):0;
   matching.sort((a,b)=>priority(b)-priority(a));
  }
  return main+`<details id="ta-other"><summary style="cursor:pointer;padding:12px 0;color:var(--pa-mint)">別案を見る　券種別・三連系ミックス</summary>
   <label>含めたい券種 <select id="ta-kind" onchange="TicketAdvisorUI.kind(this.value)">${Object.entries({mix:'三連系ミックス',...types,multi:'三連単マルチ'}).map(([v,name])=>`<option value="${v}" ${selectedType===v?'selected':''}>${name}</option>`).join('')}</select></label>
   ${matching.slice(0,breadth).map(g=>card(g,'券種別')).join('')||(selectedType==='multi'?'<p>ほかに予算と推定オッズが揃うマルチ案はありません。下の三連単から手動で選べます。</p>':'<p>この券種のほかの案はありません。</p>')}
   ${matching.length>breadth?'<button type="button" onclick="TicketAdvisorUI.more()">さらに3件表示</button>':''}
   <p class="pa-muted">最低条件を満たす案を的中率順に比較し、同率なら期待回収率を優先します。三連系は印を優先した最大7頭のうち先頭3頭のいずれかを含む推定可能な買い目から選びます。${limited?'探索上限に達した候補は除外しました。':''}</p></details>`;
 }
 function refreshPlans(){
  const open=get('other')?.open;
  get('plans').innerHTML=recommendations();
  if(open&&get('other'))get('other').open=true;
 }
 function settingsChanged(){
  calculate();
 }
 function optimize(){
  const status=get('status');
  if(!rows.length){status.textContent='買い目を追加してください。';return;}
  const result=window.TicketStructureModel.allocate(rows,selectedOutcomes(),+budget,+target,30000,minReturn);
  if(result.error){status.textContent=result.error;return;}
  if(!result.met){
   status.textContent='見送り目安 · 的中時最低回収率'+minReturn+'%を守ると最高でも期待回収率 '+pct(result.rate)+' です。金額は変更していません。';
   return;
  }
  previous=rows.map(t=>t.amount);
  rows.forEach((t,i)=>t.amount=result.amounts[i]);
  renderRows();
  status.innerHTML='全点を残して配分しました。 <button type="button" onclick="TicketAdvisorUI.restore()">金額を元に戻す</button>';
 }
 let lastBatch=new Set(),mode='normal',groups=[],page=0,ordered;
 const size=12;
 function orderedTicket(t){
  if(!ordered){
   ordered=new Map();
   for(const s of window.EstimatedPayoutModel.scenarios(rec.runners)){
    ordered.set(s.nums.join('-'),s.p);
    const pair=s.nums.slice(0,2).join('-');
    ordered.set(pair,(ordered.get(pair)||0)+s.p);
   }
  }
  return {...t,label:types[t.type]+' '+t.nums.join('→'),probability:ordered.get(t.nums.join('-'))};
 }
 function prepareMarkedBets(){
  const runners=rec.runners.filter(h=>h.num!=null);
  const num=mark=>runners.find(h=>h.mark===mark)?.num;
  const a=num('◎'),b=num('○')??num('◯'),c=num('▲');
  if(!a||(!b&&!c))return;
  function offer(type,label,orders){
   if(!orders.length)return;
   const tickets=orders.map(nums=>({...orderedTicket({type,nums}),
    estimate:window.EstimatedPayoutModel.estimate(runners,nums,payoutCatalog?.models?.[context.engineVersion]?.[type],type)}));
   // Different exact orders within one ticket type are mutually exclusive.
   const states=tickets.map((t,i)=>({winners:[i],p:t.probability}));
   states.push({winners:[],p:1-states.reduce((s,v)=>s+v.p,0)});
   const group={family:type,label:types[type]+' '+label,tickets,states};
   if(tickets.every(t=>!t.estimate.held))preparedGroups.push(group);
  }
  for(const [second,mark] of [[b,'○'],[c,'▲']]){
   if(!second)continue;
   offer('exacta','◎→'+mark,[[a,second]]);
   const rest=[...new Set([b,c,...runners.filter(h=>h.mark==='△').map(h=>h.num)])].filter(n=>n&&n!==second&&n!==a);
   offer('trifecta','◎→'+mark+'→相手',rest.map(n=>[a,second,n]));
  }
  if(b&&c)for(const type of ['exacta','trifecta'])offer(type,'◎○▲ BOX',combinations(type,[[a,b,c]]).map(t=>t.nums));
 }
 function picker(){
  mode='normal';groups=[];ordered=null;activeRows=null;page=0;
  return `<div class="ta-builder"><div class="ta-bar">
   <label>券種 <select id="ta-type" onchange="TicketAdvisorUI.pick()">${Object.entries(types).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select></label>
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
  const n=count[type],ordered=isOrdered(type);
  const axes=mode==='multi1'?1:mode==='multi2'?2:0;
  const tabs=n===1?'':`<div class="ta-tabs">${Object.entries({normal:'通常',box:'BOX',form:'フォーメーション',...(type==='trifecta'?{multi1:'1頭軸マルチ',multi2:'2頭軸マルチ'}:{})}).map(([k,v])=>`<button type="button" aria-pressed="${mode===k}" onclick="TicketAdvisorUI.pick('${k}')">${v}</button>`).join('')}</div>`;
  const label=i=>axes?(i===0?'軸':'相手'):(i+1)+(ordered?'着':'頭目');
  if(mode==='normal')return tabs+'<div class="ta-normal">'+Array.from({length:n},(_,i)=>`<label>${label(i)} · スコア順<select id="ta-h${i}" onchange="TicketAdvisorUI.preview()">${horses.map((h,j)=>`<option value="${h.num}" ${i===j?'selected':''}>${h.num}番 ${esc(h.name)}（${scoreLabel(h)}）</option>`).join('')}</select></label>`).join('')+'</div>';
  groups=Array.from({length:axes?2:mode==='box'?1:n},()=>new Set());
  const guide=axes?`<p class="pa-muted">軸${axes}頭と相手${3-axes}頭以上を選択。3頭ごとに全6通りの着順を追加します。</p>`:'';
  return tabs+guide+`<div class="ta-grid" style="--cols:${groups.length}"><span>スコア順</span>${groups.map((_,i)=>`<span>${mode==='box'?'選択':ordered?label(i):(i+1)+'列目'}</span>`).join('')}
   ${horses.map(h=>`<span><b>${h.num}</b> ${esc(h.name)} <small>${scoreLabel(h)}</small></span>`+groups.map((_,i)=>`<button type="button" aria-label="${h.num}番 ${label(i)}" aria-pressed="false" onclick="TicketAdvisorUI.toggle(this,${i},${h.num})">${h.num}</button>`).join('')).join('')}</div>`;
 }
 function pick(next){
  get('note').textContent='';
  mode=next??(count[get('type').value]===3?'form':'normal');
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
  if(mode==='multi1'||mode==='multi2'){
   if(groups[0].size!==(mode==='multi1'?1:2))return [];
   return window.TicketStructureModel.trifectaMulti([...groups[0]],[...groups[1]]);
  }
  return combinations(type,mode==='normal'?Array.from({length:count[type]},(_,i)=>[Number(get('h'+i).value)]):groups);
 }
 function preview(){
  const existing=new Set(rows.map(id));
  const picks=selected();
  const n=picks.filter(t=>!existing.has(id(t))).length,unit=Number(get('unit').value);

  if(mode==='multi1'||mode==='multi2'){
   get('note').textContent=`軸 ${[...groups[0]].join('・')||'未選択'} ／ 相手 ${groups[1].size}頭 · 全${picks.length}点`+
    (unit>0&&n*unit+rows.reduce((s,t)=>s+Number(t.amount),0)>budget?'（予算超過）':'');
  }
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
   if(isOrdered(picks[0].type)){
    tickets=picks.map(orderedTicket);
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
   const estimate=t.estimate||(window.EstimatedPayoutModel.estimate(rec.runners,t.nums,payoutCatalog?.models?.[context.engineVersion]?.[t.type],t.type));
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
   include('quinella',a,b);include('exacta',a,b);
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
  let hit=0,covered=0,alwaysHit=true,alwaysCovered=true,loss=false;
  let lowest=Infinity;
  const floors=rows.map(()=>1);
  for(const {p,winners} of selectedOutcomes()){
   if(!winners.length){alwaysHit=alwaysCovered=false;continue;}
   hit+=p;
   const paid=winners.reduce((sum,i)=>sum+payouts[i],0);
   lowest=Math.min(lowest,paid);
   for(const i of winners)floors[i]=Math.max(floors[i],minimum((stake*minReturn/100-paid+payouts[i])/rows[i].amount));
   if(ready&&paid>=stake)covered+=p;
   else {alwaysCovered=false;loss=true;}
  }
  panel.innerHTML=`<div>${rows.length===1?'推定的中率':'推定的中率（1点以上）'}<strong>${chance(hit,alwaysHit)}</strong></div>
   <div>推定購入額回収確率<strong>${ready?chance(covered,alwaysCovered):'—'}</strong></div>`;
  return {loss,floors,lowest,meetsFloor:ready&&lowest>=stake*minReturn/100};
 }
 function calculate(){
  refreshPlans();
  const total=get('total');
  get('status').textContent='';
  const validTarget=target>=100&&target<=500;
  const validAmounts=rows.every(t=>t.amount>=100&&t.amount%100===0);
  const stake=rows.reduce((s,t)=>s+Number(t.amount),0);
  const returns=rows.map(t=>t.odds>=1&&Number.isInteger(t.odds*10)?t.amount*t.probability*t.odds:null);
  const missing=returns.filter(v=>v===null).length;
  const sum=returns.reduce((s,v)=>s+(v??0),0);
  const risk=showRisk(stake,validAmounts&&!missing);
  rows.slice(page*size,page*size+size).forEach((t,j)=>{
   const i=page*size+j;
   const available=validAmounts&&missing===Number(returns[i]===null);
   const expectedMinimum=rows.length===1?minimum(target/100/t.probability):
    minimum((stake*target/100-(sum-(returns[i]??0)))/(t.amount*t.probability));
   const required=Math.max(expectedMinimum,risk.floors[i]);
   const label=rows.length===1?'この馬券':'この組み合わせ';
   const candidate=risk.meetsFloor&&stake<=budget&&settingsOK()&&t.odds>=required;
   get('result'+i).textContent=!validTarget||!validAmounts?'':!available?'ほかのオッズを入力すると必要倍率を表示':
    label+'で必要なオッズ '+price(required)+'倍以上'+(candidate?' ✓ 購入候補':'');
  });

  get('hint').textContent=!rows.length?'':(rows.length>1?'必要オッズは他の倍率を固定し、目標達成とこの馬券の的中時最低回収率を両立する最低倍率です。':'')+
   '期待払戻は的中率を織り込んだ平均額です。購入額の回収には収支ゼロを含みます。';
  total.textContent=!rows.length?'買い目を追加してください。':!validTarget?'目標回収率を入力してください。':!validAmounts?'金額は100円単位で入力してください。':missing?rows.length+'点 · '+stake.toLocaleString()+'円 ／ あと'+missing+'点のオッズを入力（1.0倍以上、0.1倍単位）':
   `${rows.length}点 合計 ${stake.toLocaleString()}円 ／ 期待払戻額 ${Math.round(sum).toLocaleString()}円 ／ 期待回収率 ${pct(sum/stake)}（${sum+1e-9>=stake*target/100?'期待値目標達成':'期待値目標未満'}）\n的中時最低払戻額 ${risk.lowest.toLocaleString()}円（${pct(risk.lowest/stake)}） · ${risk.meetsFloor?'最低条件達成':'最低条件未達'}${risk.loss?' · トリガミあり':''}${stake>budget?' · 予算超過':''}`;
 }
 function body(){
  currentMarks=null;
  const heading='<h3>推定推奨馬券</h3>';
  if(!catalog)return heading+(error?'読み込みに失敗しました。':'読み込み中…');
  const r=window.TicketAdvisorModel.lookup({...context,includeUnscored:true},catalog);
  if(r.held)return heading+esc(r.held);
  prepare(r);
  prepareMarkedBets();
  jointCache=new Map();
  finishes=window.EstimatedPayoutModel.scenarios(rec.runners);
  extras=tripleOptions();
  formations=buildFormations();
  breadth=3;selectedType='mix';
  return heading+`<div class="ta-bar">
   <label>予算 <input type="number" step="100" min="100" value="${budget}" oninput="TicketAdvisorUI.budget(this.value)"> 円</label>
</div>
   <p class="pa-muted">同時的中の払戻を合算し、どの的中パターンでも設定した最低回収率を満たし、期待回収率が100%以上の案を表示します。<br>バランス型は単勝・馬連・ワイド、的中率重視は単複・ワイド、期待値重視は三連系や馬単を含む推定的中率8%以上の案です。</p>
   <p class="ta-help">実際の配当が推定を下回ると、的中しても購入額に届かないことがあります。購入前に実オッズで再計算してください。</p>
   <div id="ta-plans">${recommendations()}</div>
   <h3>配当シミュレーション</h3>
   <div class="ta-bar">
   <label>目標期待回収率 <input type="number" min="100" max="500" step="1" list="ta-targets" value="${target}" oninput="TicketAdvisorUI.goal(this.value)"> %</label>
   <label>的中時最低回収率（的中率重視以外） <select id="ta-floor" onchange="TicketAdvisorUI.floor(this.value)">${[100,150,200,250,300,350,400,450,500].map(n=>`<option value="${n}" ${n===minReturn?'selected':''}>${n}%</option>`).join('')}</select></label>
   <label>的中率重視の最低回収率 <select id="ta-hit-floor" onchange="TicketAdvisorUI.hitFloor(this.value)">${[100,150,200,250,300,350,400,450,500].map(n=>`<option value="${n}" ${n===hitFloor?'selected':''}>${n}%</option>`).join('')}</select></label>
   <datalist id="ta-targets">${[100,110,120,130,150,200,250,300,400,500].map(x=>'<option value="'+x+'"></option>').join('')}</datalist></div>
   <p class="ta-help">1点以上当たる全着順で、同時的中分を含む払戻合計を購入総額と比較します。全点外れは0円です。</p>
   <p class="ta-help"><b>推定オッズ</b> は、各馬のスコアと近3走の着順・評価から人気を予測し、単勝は過去の確定オッズ、他の券種は券種別の的中配当をもとに算出します。特に馬単・三連単は推定誤差が大きいため、実オッズでご確認ください。</p>
   ${picker()}<h4>購入予定</h4><div id="ta-total" style="white-space:pre-line" aria-live="polite"></div>
   <div id="ta-risk"></div>
   <button type="button" class="ta-action" onclick="TicketAdvisorUI.optimize()">全点を残して予算を自動配分</button>
   <div id="ta-status" role="status"></div><p id="ta-hint" class="pa-muted"></p><div id="ta-rows"></div>`;

 }
 function winOddsText(input,num){
  const horse=input?.horses?.find(h=>Number(h.num)===Number(num));
  if(input?.standard===false||horse?.score==null||!Number.isFinite(horse.score)||!payoutCatalog||!window.EstimatedPayoutModel)return '想定単勝オッズ：—';
  const entry=payoutCatalog.models?.[input.engineVersion]?.win;
  if(!entry)return '想定単勝オッズ：—';
  const estimate=window.EstimatedPayoutModel.estimate(input.horses,[Number(num)],entry,'win');
  return '想定単勝オッズ：'+(estimate.held?'—':price(estimate.central)+'倍');
 }
 function winOddsHTML(input,num){return '<small class="pa-prediction-win-odds" data-win-odds-num="'+esc(num)+'" data-win-odds-race="'+esc(input.raceId)+'" title="過去の確定単勝オッズと今回のスコア・近3走から推定。実オッズではありません。推定対象外は—。">'+esc(winOddsText(input,num))+'</small>';}
 function refreshWinOdds(){if(!context)return;document.querySelectorAll('[data-win-odds-num]').forEach(el=>{if(el.dataset.winOddsRace===String(context.raceId))el.textContent=winOddsText(context,Number(el.dataset.winOddsNum));});}
 function refresh(){
  refreshWinOdds();
  const el=document.getElementById('ticketAdvisorPanel');
  if(el&&context){el.innerHTML=body();refreshMarks();if(get('rows')){renderRows();}}
 }
 function load(){if(pending||catalog&&Date.now()-loadedAt<6*60*60*1000)return;pending=(async()=>{try{const q=await fetch(new URL('ticket-advisor-catalog.json?v=20261228-whole1',document.baseURI),{cache:'no-store'});if(!q.ok)throw Error('catalog unavailable');const data=await q.json();if(data.schemaVersion!==4||!data.competitionModels)throw Error('invalid model');catalog=data;loadedAt=Date.now();error='';try{const p=await fetch(new URL('estimated-payout-catalog.json?v=20261229-order1',document.baseURI),{cache:'no-store'});if(p.ok)payoutCatalog=await p.json();}catch{payoutCatalog=null;}}catch(e){error=e.message;}finally{pending=null;refresh();}})();}
 // Results are evaluated against frozen tickets only.
 function summarize(records){
  const totals={};
  for(const key of ['balanced','hit','value']){
   const x=totals[key]={bought:0,hits:0,recovered:0,stake:0,paid:0,skip:0,unknown:0};
   for(const {p,resultDoc} of records){
    const saved=p.ticketStrategies;
    if(saved?.version!==1)continue;
    const plan=saved.picks[key];
    if(!plan){x.skip++;continue;}
    const result=resultDoc.result;
    const scratched=new Set(result.horses.filter(h=>h.status==='取消').map(h=>Number(h.num)));
    let paid=0,stake=0,hit=false;
    for(const t of plan.tickets){
     if(t.nums.some(n=>scratched.has(n)))continue;
     const table=result.payouts?.types?.[t.type];
     if(!table?.confirmed){stake=-1;break;}
     if(table.refundAll)continue;
     const win=table.payouts?.find(row=>id({type:t.type,nums:row.numbers})===id(t));
     hit ||= !!win;
     stake+=t.amount;
     paid+=(win?.yen??table.specialPayout??0)*t.amount/100;
    }
    if(stake<=0){x.unknown++;continue;}
    x.bought++;x.stake+=stake;x.paid+=paid;
    if(hit)x.hits++;
    if(paid>=stake)x.recovered++;
   }
  }
  return totals;
 }
 function replay(input,c,p){
  catalog=c;payoutCatalog=p;context=input;strategies={};
  body();
  if(!Object.hasOwn(strategies,'balanced'))return null;
  const picks={};
  for(const [key,g] of Object.entries(strategies)){
   picks[key]=g?{hit:g.hit,rate:g.rate,tickets:g.tickets.map(({type,nums,amount,odds})=>({type,nums,amount,odds}))}:null;
  }
  return {version:1,budget,target,minReturn,hitFloor,picks};
 }
 async function snapshot(record){
  if(!payoutCatalog){load();await pending;}
  if(!catalog||!payoutCatalog)return null;
  const horses=record.horses.map(({num,name,score,recentForm})=>({num:Number(num),name,score,recentForm}));
  return createAdvisor().replay({raceId:record.raceId,date:record.raceSnapshot?.date||record.raceRef?.date,engineVersion:record.engineVersion,standard:true,fieldSize:horses.length,horses},catalog,payoutCatalog);
 }
 async function attach(record){
  if(record.surfaceFilterEnabled||(record.lapClass||'auto')!=='auto'||!['overall','venue','distance','condition','form','lap'].every(k=>Number(record.weights?.[k])===3))return;
  try{
   const saved=await snapshot(record);
   if(saved)record.ticketStrategies={...saved,savedAt:new Date().toISOString()};
  }catch(e){console.warn('推奨馬券を保存対象から除外しました',e);}
 }
 return {summarize,replay,snapshot,attach,winOddsHTML,pick,add,preview,
  kind(value){selectedType=value;breadth=3;refreshPlans();},
  more(){breadth+=3;refreshPlans();},
  undo(){
   rows=rows.filter(t=>!lastBatch.has(t));
   lastBatch.clear();
   get('note').textContent='追加を取り消しました。';
   renderRows();
  },
  turn(delta){page+=delta;renderRows();get('total').scrollIntoView({block:'center'});},
  toggle(button,i,num){
   const group=groups[i];
   if(group.has(num))group.delete(num);
   else{
    if(mode==='multi1'||mode==='multi2'){
     const clear=(col,n)=>{
      groups[col].delete(n);
      get('select').querySelector('[aria-label="'+n+'番 '+(col?'相手':'軸')+'"]').setAttribute('aria-pressed','false');
     };
     if(!i&&group.size===(mode==='multi1'?1:2))clear(0,group.values().next().value);
     if(groups[1-i].has(num))clear(1-i,num);
    }
    group.add(num);
   }
   button.setAttribute('aria-pressed',String(group.has(num)));
   preview();
  },
  remove(i){rows.splice(i,1);renderRows();},
  edit(i,key,value){rows[i][key]=value;calculate();},
  hitFloor(value){hitFloor=Number(value);settingsChanged();},
  floor(value){minReturn=Number(value);settingsChanged();},
  goal(value){target=value;settingsChanged();},
  budget(value){budget=value;settingsChanged();},
  optimize,
  restore(){rows.forEach((t,i)=>t.amount=previous[i]);renderRows();},
  html(input){
   context=input;
   if(!error)load();
   const content=body();
   queueMicrotask(()=>{refreshMarks();if(get('rows')){renderRows();}});
   return '<section class="pa-panel" id="ticketAdvisorPanel">'+content+'</section>';
  }
 };
})();
