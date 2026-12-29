/* Display fitted whole-field probabilities; no odds entry, marks or live training. */
(()=>{
 'use strict';let catalog=null,pending=null,error='',context=null,loadedAt=0,payoutCatalog=null,payoutMode='low',payoutStyle='free';
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),pct=v=>(100*v).toFixed(1)+'%',price=v=>v.toLocaleString('ja-JP',{minimumFractionDigits:1,maximumFractionDigits:1});

 function payoutTrial(r){
  let h='<details><summary>配当実績から購入配分を試算（試験）</summary><p>これは実オッズではなく、同様のスコア構成で的中した場合の配当目安です。単勝オッズからワイドを換算したモデルではありません。実際の購入前に各買い目の実オッズを必要倍率と比べてください。</p>';
  if(!payoutCatalog||!window.EstimatedPayoutModel)return h+'<p>推定配当資料は未取得です。</p></details>';
  const trial=window.EstimatedPayoutModel.trial(r,payoutCatalog,context.engineVersion,{mode:payoutMode,bankroll:50000,raceCap:1000,fraction:.25});
  h+='<label>配当の仮定 <select id="payoutScenarioMode" onchange="window.TicketAdvisorUI.setPayoutMode(this.value)"><option value="low"'+(payoutMode==='low'?' selected':'')+'>低めの配当を仮定</option><option value="central"'+(payoutMode==='central'?' selected':'')+'>中心推定で試算</option></select></label><p class="pa-muted">総資金50,000円・1/4ケリー・1レース上限1,000円・100円単位。従来方式は単勝・複勝・ワイド・馬連の最大12候補を比較します。軸・BOX方式は買い方ごとに全点を比較し、2頭軸三連複は別の選択肢で試せます。全買い目の最適解や利益を保証する表示ではありません。余りは使いません。</p>';
  if(trial.held)return h+'<p>'+esc(trial.held)+'</p></details>';
  h+='<label> 買い方 <select id="payoutStructureMode" onchange="window.TicketAdvisorUI.setPayoutStyle(this.value)"><option value="free"'+(payoutStyle==='free'?' selected':'')+'>従来の自由構成</option><option value="structure"'+(payoutStyle==='structure'?' selected':'')+'>1頭軸・単複・BOXを比較</option><option value="with-trio"'+(payoutStyle==='with-trio'?' selected':'')+'>2頭軸三連複も比較</option></select></label>';
  if(payoutStyle!=='free'&&!window.TicketStructureModel)return h+'<p>軸・BOX計算を読み込めませんでした。ページを再読み込みしてください。</p></details>';
  if(payoutStyle!=='free'&&window.TicketStructureModel){
   const prepared=window.TicketStructureModel.prepare(r,payoutCatalog,context.engineVersion,{includeTrio:payoutStyle==='with-trio'}),comparison=window.TicketStructureModel.select(prepared,{mode:payoutMode,bankroll:50000,raceCap:1000,fraction:.25});
   h+='<p class="pa-muted">軸候補はスコア上位2頭、相手・BOX候補は上位5頭と境界同点から試します。同点で軸を確定できない場合は軸案を出しません。各案は全点同額で比較し、BOXの一部だけを外しません。この候補範囲は検証中の設定です。</p>';
   const renderPlan=(g,title)=>'<h4>'+title+esc(g.label)+'（'+g.tickets.length+'点）</h4><p>'+ (g.anchors.length?'軸：'+g.anchors.map(a=>esc(a.num+'番 '+a.name)+'／推定勝率 '+pct(a.winProbability)+'・3着内率 '+pct(a.top3Probability)).join('、'):'軸なし')+'</p><ul>'+g.tickets.map(t=>'<li>'+esc(t.label)+'：'+t.amount+'円<br><small>仮定配当 '+price(t.scenarioOdds)+'倍 ／ 的中率 '+pct(t.probability)+' ／ 実オッズ '+price(t.requiredOdds)+'倍以上が個別の採算目安。'+price(Math.ceil(1.2/t.probability*10-1e-8)/10)+'倍なら推定回収率 '+(t.probability*Math.ceil(1.2/t.probability*10-1e-8)/10*100).toFixed(0)+'%</small></li>').join('')+'</ul><p>合計 '+g.spent+'円、未使用 '+g.unspent+'円。仮定上の回収率 '+g.scenarioReturnPercent.toFixed(1)+'%、収支マイナス率 '+pct(g.scenarioLossProbability)+'。</p>'+(g.individualBelowBreakEven?'<p class="pa-muted">この案はセット全体で比較しています。'+g.individualBelowBreakEven+'点は仮定配当が個別の採算目安未満です。個別基準で外す場合、全点を買うBOX・流しとは別の買い方になります。</p>':'');
   if(!comparison.best)h+='<p><strong>軸・BOXの条件と100円単位を満たす案なし（見送り）</strong></p>';
   else{h+=renderPlan(comparison.best,'試算案：');if(comparison.alternatives.length)h+='<details><summary>ほかの買い方（追加購入ではなく、どれか1案）</summary>'+comparison.alternatives.map(g=>renderPlan(g,'別案：')).join('')+'</details>';}
   h+='<p class="pa-muted">セット全体の資金変動も考慮して比較しています。軸やBOXにすれば利益が出ると検証できたわけではありません。必要倍率は今の推定確率に基づき、実価格が変われば金額も再検討が必要です。</p></details>';return h;
  }
  const p=trial.portfolio;
  if(!p.spent)h+='<p><strong>今回の仮定では購入配分なし（見送り）</strong></p>';
  else{h+='<ul>'+p.tickets.map(t=>'<li>'+esc(t.label)+'：<strong>'+t.amount+'円</strong> ／ 実オッズ '+price(t.requiredOdds)+'倍以上が採算目安</li>').join('')+'</ul><p>計 '+p.spent+'円、未使用 '+p.unspent+'円。仮定配当での推定回収率 '+p.scenarioReturnPercent.toFixed(1)+'%（実績ではありません）。仮定上の収支マイナス率 '+pct(p.scenarioLossProbability)+'。</p>';}
  h+='<p class="pa-muted">幅は過去の時系列予測誤差の10〜90%を使った参考シナリオで、保証区間ではありません。現行モデルのワイドは誤差倍率の中央値が約1.84倍。高配当域や観測範囲外は保留し、架空の高配当で候補を増やしません。実オッズが異なる場合、この配分の期待値も変わります。採算目安は個別馬券の損益分岐であり、この配分が実オッズでも最適という意味ではありません。</p></details>';
  return h;
 }
 function body(){
  const heading='<h3>馬券の買い方・配分（試算）</h3>';
  if(error&&!catalog)return heading+'<p role="status">学習済み資料を読み込めませんでした。ページを再読み込みしてください。</p>';
  if(!catalog)return heading+'<p role="status">学習済みの順位モデルを読み込み中…</p>';
  const r=window.TicketAdvisorModel.lookup(context,catalog);if(r.held)return heading+'<p role="status">'+esc(r.held)+'</p>';
  const known=r.runners.filter(h=>h.score!==null),sum=pct(r.winProbabilitySum);
  let html=heading+'<p class="pa-muted">印・上位5頭に限定せず、全出走馬のスコア構成から勝率を同時に推定しています。勝率合計 '+sum+'。実オッズは未取得なので、期待値の高さや最適な買い目はまだ確定していません。</p>';
  html+='<p class="pa-muted">'+r.modelRaces+'レースで学習したモデルの試算です。同じデータへの当てはまりであり、将来の的中率・利益を検証済みではありません。</p>';
  if(r.unknownWinProbability>0)html+='<p class="pa-muted">未評価馬にも学習した欠損群の勝率 '+pct(r.unknownWinProbability)+' を割り当て、評価済みの馬だけで100%にしません。未評価馬自体の買い目は表示しません。</p>';
  if(r.retrospective)html+='<p class="pa-muted">過去開催に最新モデルを当てた参考表示です。当時の発走前予想の成績には含めません。</p>';
  html+='<details><summary>全馬の推定勝率</summary><ul>'+r.runners.map(h=>'<li>'+esc(h.num==null?'未評価の出走馬':h.num+'番 '+(h.name||''))+'：'+pct(h.winProbability)+(h.score===null?'（スコア欠損群の推定）':' ／ '+h.score.toFixed(2)+'点')+'</li>').join('')+'</ul></details>';
  html+=payoutTrial(r);
  html+='<details><summary>モデルの前提</summary><p>保存スコアと欠損情報から学習した順位モデルです。全出走馬の相手関係から馬券の同時的中率を計算します。想定単勝オッズは、過去の的中配当とスコア構成から求めた中心推定で、実オッズではありません。資料は'+esc(catalog.dataThrough)+'まで。スコア・印は変更しません。</p></details>';
  return html;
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
 function refresh(){refreshWinOdds();const el=document.getElementById('ticketAdvisorPanel');if(el&&context){el.innerHTML=body();const select=document.getElementById('payoutScenarioMode');if(select)select.onchange=()=>{payoutMode=select.value;refresh();};}}
 function load(){if(pending||catalog&&Date.now()-loadedAt<6*60*60*1000)return;pending=(async()=>{try{const q=await fetch(new URL('ticket-advisor-catalog.json?v=20261228-whole1',document.baseURI),{cache:'no-store'});if(!q.ok)throw Error('catalog unavailable');const data=await q.json();if(data.schemaVersion!==4||!data.competitionModels)throw Error('invalid model');catalog=data;loadedAt=Date.now();error='';try{const p=await fetch(new URL('estimated-payout-catalog.json?v=20261229-est1',document.baseURI),{cache:'no-store'});if(p.ok)payoutCatalog=await p.json();}catch{payoutCatalog=null;}}catch(e){error=e.message;}finally{pending=null;refresh();}})();}
 window.TicketAdvisorUI={winOddsHTML,setPayoutStyle(style){if(['free','structure','with-trio'].includes(style)){payoutStyle=style;refresh();}},setPayoutMode(mode){if(['low','central'].includes(mode)){payoutMode=mode;refresh();}},html(input){context=input;if(!error)load();return '<section class="pa-panel" id="ticketAdvisorPanel">'+body()+'</section>';}};
})();
