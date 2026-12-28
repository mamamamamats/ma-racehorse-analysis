/* Display fitted whole-field probabilities; no odds entry, marks or live training. */
(()=>{
 'use strict';let catalog=null,pending=null,error='',context=null,loadedAt=0;
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),pct=v=>(100*v).toFixed(1)+'%',price=v=>v.toLocaleString('ja-JP',{minimumFractionDigits:1,maximumFractionDigits:1});
 function body(){
  const heading='<h3>全馬の競争関係から見た必要オッズ（試算）</h3>';
  if(error&&!catalog)return heading+'<p role="status">学習済み資料を読み込めませんでした。ページを再読み込みしてください。</p>';
  if(!catalog)return heading+'<p role="status">学習済みの順位モデルを読み込み中…</p>';
  const r=window.TicketAdvisorModel.lookup(context,catalog);if(r.held)return heading+'<p role="status">'+esc(r.held)+'</p>';
  const known=r.runners.filter(h=>h.score!==null),sum=pct(r.winProbabilitySum);
  let html=heading+'<p class="pa-muted">印・上位5頭に限定せず、全出走馬のスコア構成から勝率を同時に推定しています。勝率合計 '+sum+'。実オッズは未取得なので、期待値の高さや最適な買い目はまだ確定していません。</p>';
  html+='<p class="pa-muted">'+r.modelRaces+'レースで学習したモデルの試算です。同じデータへの当てはまりであり、将来の的中率・利益を検証済みではありません。</p>';
  if(r.unknownWinProbability>0)html+='<p class="pa-muted">未評価馬にも学習した欠損群の勝率 '+pct(r.unknownWinProbability)+' を割り当て、評価済みの馬だけで100%にしません。未評価馬自体の買い目は表示しません。</p>';
  if(r.retrospective)html+='<p class="pa-muted">過去開催に最新モデルを当てた参考表示です。当時の発走前予想の成績には含めません。</p>';
  html+='<details><summary>全馬の推定勝率</summary><ul>'+r.runners.map(h=>'<li>'+esc(h.num==null?'未評価の出走馬':h.num+'番 '+(h.name||''))+'：'+pct(h.winProbability)+(h.score===null?'（スコア欠損群の推定）':' ／ '+h.score.toFixed(2)+'点')+'</li>').join('')+'</ul></details>';
  const render=t=>'<li style="margin-bottom:10px"><strong>'+esc(t.horses.map(h=>h.num+'番 '+h.name).join(' ― '))+'の'+({win:'単勝',place:'複勝',wide:'ワイド',quinella:'馬連',trio:'三連複'}[t.type])+'：'+price(t.requiredOdds)+'倍以上が目安</strong><br><small class="pa-muted">モデル推定的中率 '+pct(t.probability)+(t.includesLowerRank?' ／ スコア6位以下を含む':'')+'</small></li>';
  for(const [type,label]of [['win','単勝'],['place','複勝'],['wide','ワイド'],['quinella','馬連'],['trio','三連複']]){
   const ts=r.tickets.filter(t=>t.type===type).sort((a,b)=>b.probability-a.probability||a.nums.join('-').localeCompare(b.nums.join('-')));if(!ts.length)continue;
   const first=ts.slice(0,5),tail=ts.filter(t=>t.includesLowerRank&&!first.includes(t)).slice(0,3),shown=[...first,...tail],rest=ts.filter(t=>!shown.includes(t));
   html+='<h4>'+label+'（全'+ts.length+'通り）</h4><ul>'+first.map(render).join('')+'</ul>';
   if(tail.length)html+='<p class="pa-muted">6位以下を含む組合せの表示例</p><ul>'+tail.map(render).join('')+'</ul>';
   if(rest.length)html+='<details><summary>残り'+rest.length+'通りの必要倍率</summary><ul>'+rest.map(render).join('')+'</ul></details>';
  }
  html+='<p class="pa-muted">表示順は的中確率順で、期待値順ではありません。倍率は推定回収率100%を超える最低0.1倍刻みの参考値です。複勝・ワイドは下限オッズで判断します。下位馬を広く買うほど有利という意味ではなく、実オッズと点数・予算の確認が必要です。</p><details><summary>モデルの前提</summary><p>保存スコアと欠損情報から学習したPlackett–Luce順位モデルです。同じ全馬の順位分布から、単勝・複勝・馬連・ワイド・三連複の同時的中率を計算し、各馬の確率を独立に掛け合わせません。全組合せを対象にしますが、一部を先に表示しています。資料は'+esc(catalog.dataThrough)+'まで。スコアや既存の印を変更せず、画面での再学習・DB更新も行いません。順位モデル固有の独立性仮定や、スコア外の情報を捉えきれない限界があります。</p></details>';
  return html;
 }
 function refresh(){const el=document.getElementById('ticketAdvisorPanel');if(el&&context)el.innerHTML=body();}
 function load(){if(pending||catalog&&Date.now()-loadedAt<6*60*60*1000)return;pending=(async()=>{try{const q=await fetch(new URL('ticket-advisor-catalog.json?v=20261228-whole1',document.baseURI),{cache:'no-store'});if(!q.ok)throw Error('catalog unavailable');const data=await q.json();if(data.schemaVersion!==4||!data.competitionModels)throw Error('invalid model');catalog=data;loadedAt=Date.now();error='';}catch(e){error=e.message;}finally{pending=null;refresh();}})();}
 window.TicketAdvisorUI={html(input){context=input;if(!error)load();return '<section class="pa-panel" id="ticketAdvisorPanel">'+body()+'</section>';}};
})();
