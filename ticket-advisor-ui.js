/* Automatic display of offline-analyzed purchase conditions. No odds inputs or live analysis. */
(()=>{
 'use strict';
 let catalog=null,pending=null,error='',context=null;
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const pct=v=>Number.isFinite(v)?(100*v).toFixed(1)+'%':'—';
 function body(){
  const heading='<h3>オッズ条件付きの購入候補</h3>';
  if(error)return heading+'<p role="status">購入条件の表示資料を読み込めませんでした。ページを再読み込みしてください。</p>';
  if(!catalog)return heading+'<p role="status">分析済みの購入条件を読み込み中…</p>';
  const result=window.TicketAdvisorModel.lookup(context,catalog);
  if(result.held)return heading+'<p role="status">'+esc(result.held)+'</p>';
  const groups=[['win','単勝'],['place','複勝'],['wide','ワイド'],['quinella','馬連']];
  let html=heading+'<p class="pa-muted">過去の分析済みパターンに照らした条件です。表示倍率以上なら購入候補、下回る場合は見送りです。現在オッズは未連携のため、実際の購入可否は未判定です。</p>';
  html+='<p class="pa-muted">現在の上位スコア '+context.horses.filter(h=>Number.isFinite(h.score)).sort((a,b)=>b.score-a.score).slice(0,5).map(h=>h.score.toFixed(2)).join(' → ')+'点 ／ 対応する分析の比較件数 '+result.sampleCount+'レース</p>';
  for(const [type,label]of groups){const tickets=result.tickets.filter(t=>t.type===type);if(!tickets.length)continue;html+='<h4>'+label+'</h4><ul>'+tickets.map(t=>{
   const horses=t.horses.map(h=>esc(h.num+'番 '+h.name)).join(' ― '),rateName=type==='win'?'推定勝率':'推定的中率';
   return '<li style="margin-bottom:12px"><strong>'+horses+'の'+label+'：'+t.requiredOdds.toFixed(1)+'倍以上なら購入候補</strong><br><small class="pa-muted">'+rateName+' '+pct(t.probability)+'（'+t.hits+'/'+t.total+'例） ／ '+t.horses.map(h=>h.num+'番 '+h.score.toFixed(2)+'点・首位差'+h.gap.toFixed(2)+'点').join('、')+'</small></li>';
  }).join('')+'</ul>';}
  html+='<p class="pa-muted">複勝・ワイドは下限オッズで判断します。倍率条件を満たす買い目が複数あれば併用候補ですが、オッズ未確認の買い目を足してBOXやセットにはしません。推定に基づく目安で、将来の利益を確認済みの推奨ではありません。</p><details><summary>表示の根拠</summary><p>すでに分析・保存したスコアと首位差のパターンから最も近いものを表示しています。この画面で勝率を学習・集計し直すことはありません。資料は'+esc(catalog.dataThrough)+'まで。同じ採点方式・頭数±2・採点割合±20ポイントの範囲で、上位スコアの並びが近いパターンだけに対応付けます。必要倍率は推定回収率100%を超える最低0.1倍刻み。事例不足・対応パターンなし・同点で順位不明の場合は候補を作りません。</p></details>';
  return html;
 }
 function refresh(){const el=document.getElementById('ticketAdvisorPanel');if(el&&context)el.innerHTML=body();}
 function load(){if(catalog||pending)return;pending=(async()=>{try{const r=await fetch(new URL('ticket-advisor-catalog.json?v=20261228-auto1',document.baseURI));if(!r.ok)throw Error('catalog unavailable');const data=await r.json();if(data.schemaVersion!==2||!Array.isArray(data.patterns))throw Error('invalid catalog');catalog=data;error='';}catch(e){error=e.message;}finally{pending=null;refresh();}})();}
 window.TicketAdvisorUI={html(input){context=input;if(!catalog&&!error)load();return '<section class="pa-panel" id="ticketAdvisorPanel">'+body()+'</section>';}};
})();
