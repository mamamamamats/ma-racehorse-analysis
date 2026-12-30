/* Public presentation and read-only research. No Firebase writes or migrations. */
(() => {
  'use strict';
  if (isEditMode) return;
  const LM=window.RaceLapMetrics;
  const SI=window.RaceScoreInterpretation;
  const snapshotKeys=Object.keys(publicLabels);
  publicLabels.lap='ラップ適性';publicDraftWeights.lap=3;publicAppliedWeights.lap=3;
  const E = value => publicEscape(value ?? '');
  const PA = window.PA = {};
  const state = {reviews:null,reviewPromise:null,reviewError:'',predictions:null,results:null,verifyPromise:null,verifyError:'',scope:'week',date:'',going:'',research:{venue:'',surface:'',distance:'',trackCondition:'',grade:'',year:'',month:'',lapClass:''},lapId:'',verifyMode:'dated',researchLimit:20};
  state.conditionData=null;state.conditionPromise=null;state.conditionError='';
  const mint='#79edc9', gold='#efd18b', violet='#b6a1ff';
  const num = (v,d=1) => Number.isFinite(v)?v.toFixed(d):'—';
  const pct = (v,n) => n?num(100*v/n)+'%':'—';
  const median = values => {const s=[...values].sort((a,b)=>a-b),i=Math.floor(s.length/2);return s.length?(s.length%2?s[i]:(s[i-1]+s[i])/2):null;};
  const hero = (eyebrow,title,sub) => `<div class="pa-hero"><div class="pa-eyebrow">${E(eyebrow)}</div><h2>${E(title)}</h2><p class="pa-muted">${E(sub)}</p></div>`;
  const panel = (title,body) => `<section class="pa-panel"><h3>${title}</h3>${body}</section>`;
  const note = text => `<div class="pa-note">${E(text)}</div>`;
  const btn = (label,action,secondary=false,disabled=false) => `<button type="button" class="pa-btn${secondary?' secondary':''}" onclick="${E(action)}" ${disabled?'disabled':''}>${label}</button>`;
  const empty = text => `<div class="pa-empty">${E(text)}</div>`;
  const stat = (label,value,unit='') => `<div class="pa-stat">${E(label)}<b>${E(value)}<small>${E(unit)}</small></b></div>`;
  const dateKey = publicDateKey;
  const ref = r => r.raceRef || {};
  function raceIdentity(p){const r=p.raceRef||{},s=p.raceSnapshot||{};return r.dayId&&r.venue&&r.raceNumber?[r.dayId,r.venue,r.raceNumber].join('|'):p.raceId||p.raceKey||p._docId;}
  function resultIdentity(r){return [r.dayId,r.venueName,r.raceNumber].join('|');}
  const reviewIdentity = r => r.raceId || r._docId;
  const reviewTitle = r => {const x=ref(r);return `${x.date||''} ${x.venue||''} ${x.raceNumber||x.r||''}R ${x.raceName||x.name||''}`;};
  async function readCollection(name){
    if(window.DataArchive)return window.DataArchive.read(name);
    if(!(await waitForFirebase(5000)))throw Error('接続できませんでした。時間を置いて再試行してください。');
    const {collection,query,orderBy,limit,startAfter,getDocs}=window._fbFns;
    const items=[];let cursor=null;
    do {
      const constraints=[orderBy('__name__'),limit(100)];if(cursor)constraints.push(startAfter(cursor));
      const snap=await getDocs(query(collection(window._fbDb,name),...constraints));
      items.push(...snap.docs.map(d=>({...d.data(),_docId:d.id})));
      if(snap.docs.length<100)break;
      cursor=snap.docs[snap.docs.length-1];
      await new Promise(r=>setTimeout(r,0));
    }while(cursor);
    return items;
  }
  PA.loadReviews = async () => {
    if(state.reviews)return;
    if(state.reviewPromise)return state.reviewPromise;
    state.reviewError='';
    state.reviewPromise=(async()=>{try{state.reviews=await window.SharedPredictionRuntime.ensure();wholeReviewRankingRecords=state.reviews;wholeReviewRankingLoaded=true;}catch(e){state.reviewError=e.message;}finally{state.reviewPromise=null;refreshCurrent();}})();
    refreshCurrent();return state.reviewPromise;
  };
  PA.loadVerification = async () => {
    if(state.verifyPromise)return state.verifyPromise;
    state.verifyError='';
    state.verifyPromise=(async()=>{try{const [ps,rs,days]=await Promise.all([readCollection('predictions'),readCollection('raceResults'),readCollection('raceDays')]);state.predictions=ps;state.results=rs;state.verifyDays=days;const positions=await window.loadRunningStyleIndex({predictions:ps,results:rs,days});state.verifyStyles=positions.index;}catch(e){state.verifyError=e.message;}finally{state.verifyPromise=null;if(currentView==='publicResults')renderPublicResults();}})();
    if(currentView==='publicResults')renderPublicResults();return state.verifyPromise;
  };
  function loadReviewsUI(){
    if(state.reviewPromise)return '<div role="status" class="pa-muted">採点に必要な回顧を読み込み中…</div><progress aria-label="採点用回顧の読み込み" style="width:100%;accent-color:#79edc9"></progress>';
    return `<p class="pa-muted">保存された回顧から、展開とラップの比較材料を読み込みます。</p>${btn('回顧データを読み込む','PA.loadReviews()')}${state.reviewError?`<p role="alert" class="pa-inline-error">${E(state.reviewError)}</p>`:''}`;}
  function refreshCurrent(){if(currentView==='publicPredict')renderPublicPredict();if(currentView==='publicResearch')renderResearch();}
  PA.researchFilter=(k,v)=>{if(Object.hasOwn(state.research,k))state.research[k]=v;if(k==='lapClass')state.research.grade='';if(k==='grade')state.research.lapClass='';state.lapId='';state.researchLimit=20;renderResearch();};
  PA.resetResearch=()=>{Object.keys(state.research).forEach(k=>state.research[k]='');state.lapId='';state.researchLimit=20;renderResearch();};
  PA.pickLap=id=>{state.lapId=id;renderResearch();};
  PA.moreResearch=()=>{state.researchLimit+=20;const y=scrollY;renderResearch();window.scrollTo(0,y);};
  function matchingReviews(filters=state.research,before=''){
    return (state.reviews||[]).filter(r=>{
      const x=ref(r),d=dateKey(x.date),grade=publicReviewClass(r);
      if(before&&(!d||d>=before))return false;
      return Object.entries(filters).every(([k,v])=>k==='lapClass'?LM.matchesClass(x.grade,v):!v||String(k==='grade'?grade:k==='year'?d.slice(0,4):k==='month'?Number(d.slice(4,6)):x[k]??'')===String(v));
    });
  }
  function optionSelect(key,label,values,current,action){return `<label>${E(label)}<select aria-label="${E(label)}" onchange="${action}"><option value="">すべて</option>${values.map(v=>`<option value="${E(v)}" ${String(current)===String(v)?'selected':''}>${E(v)}</option>`).join('')}</select></label>`;}
  function researchFilters(){
    const rows=state.reviews||[],keys=[['venue','競馬場'],['surface','芝・ダート'],['distance','距離（m）'],['trackCondition','馬場状態'],['grade','クラス個別'],['lapClass','クラス群'],['year','年'],['month','月']];
    return `<div class="pa-filters">${keys.map(([k,l])=>{if(k==='lapClass')return `<label>クラス群<select aria-label="研究のクラス群" onchange="PA.researchFilter('lapClass',this.value)"><option value="">全クラス</option>${LM.classOptions.filter(([v])=>['un','winplus','graded'].includes(v)).map(([v,l])=>`<option value="${v}" ${state.research.lapClass===v?'selected':''}>${E(l)}</option>`).join('')}</select></label>`;const vs=[...new Set(rows.map(r=>k==='grade'?publicReviewClass(r):k==='year'?dateKey(ref(r).date).slice(0,4):k==='month'?Number(dateKey(ref(r).date).slice(4,6)):ref(r)[k]).filter(Boolean))].sort((a,b)=>k==='distance'||k==='month'?a-b:String(a).localeCompare(String(b),'ja'));return optionSelect(k,l,vs,state.research[k],`PA.researchFilter('${k}',this.value)`);}).join('')}</div>${btn('条件をリセット','PA.resetResearch()',true)}`;
  }
  function bars(groups){return groups.map(g=>`<div class="pa-bar"><span>${E(g.label)}</span><div class="pa-bar-track"><div class="pa-bar-fill" style="width:${g.n?Math.min(100,100*g.hit/g.n):0}%"></div></div><small>${pct(g.hit,g.n)} · ${g.hit}/${g.n}</small></div>`).join('');}
  function eventCards(rows,positions=true){
    return `<div class="pa-grid">${SIMPLE_REVIEW_FIELDS.slice(0,3).map(f=>{
      const known=rows.filter(r=>simpleReviewLabels(f,simpleReviewEvents(r)).length),counts=new Map();
      for(const r of known)for(const v of simpleReviewLabels(f,simpleReviewEvents(r)))counts.set(v,(counts.get(v)||0)+1);
      const groups=[...counts].sort((a,b)=>b[1]-a[1]).map(([v,n])=>({label:f.key==='topFinishFrame'?({inner:'内枠中心',outer:'外枠中心',balanced:'内外混在'}[v]||f.options[v]):f.options[v],hit:n,n:known.length}));
      return panel(E(f.label),groups.length?bars(groups)+`<p class="pa-muted">判定済み ${known.length}件／不明・未記録 ${rows.length-known.length}件${f.multiple?' · 複数分類のため合計は100%を超える場合があります':''}</p>`:empty('この条件では分類データがありません。'));
    }).join('')}</div>${note('保存済み分類と、実数ラップから補完したペース・ラップ構成の傾向です。枠・不利は記録のある情報だけを使用します。上位馬の枠の分類は、枠別の出走頭数を分母にした好走率とは異なります。')}${positions?positionCharts(rows):''}`;
  }
  function positionCharts(rows,{localOnly=false}={}){
    if(!window.RaceConditionSummary)return '';
    const waiting=!state.conditionData&&!state.conditionError;
    if(!localOnly&&waiting&&!state.conditionPromise)Promise.resolve().then(()=>PA.loadConditionStats());
    if(waiting)return panel('好走馬の位置取り',empty('位置取りを読み込み中…'));
    if(state.conditionError)return panel('好走馬の位置取り',empty('取得できません：'+state.conditionError)+btn('位置取りデータを再取得','PA.loadConditionStats(true)',true));
    const stats=RaceConditionSummary.summarize(rows,state.conditionData||{});
    const cohort=(key,title)=>{const g=stats[key],known=g.relativeCount,relative=g.relativeAverage;
      return '<article class="pa-position-cohort"><h4>'+title+'</h4><div class="pa-position-average">'+(relative==null?'平均相対位置 —':'平均相対位置 <b>前から '+num(relative,1)+'%</b>')+'</div>'+(relative==null?empty('数値の最終角順位と頭数が揃うと表示します。'):'<div class="pa-position-line"><i style="left:'+Math.max(0,Math.min(100,relative))+'%"></i></div><div class="pa-position-ends"><span>先頭 0%</span><span>最後方 100%</span></div>'+bars(g.distribution.map((hit,i)=>({label:['先頭','前方','中団','後方'][i],hit,n:known}))))+'<p class="pa-muted">相対位置を確認 '+known+'／対象 '+g.targetCount+'頭（未集計 '+(g.targetCount-known)+'頭）<br>最終角の数値順位あり '+g.count+'頭／平均 '+num(g.average,1)+'番手</p></article>';};
    return panel('好走馬の位置取り', '<div class="pa-position-grid">'+cohort('winners','勝ち馬（1着）')+cohort('podium','3着以内馬')+'</div>'+note('実際の最終コーナー位置の分布で、位置取り別の好走率ではありません。相対位置＝（順位−1）÷（頭数−1）×100。先頭を分け、それ以外は前方（33.3%以下）・中団（66.7%以下）・後方に分類。数値順位・頭数の不足、範囲表記や文章だけの「中団」は相対位置に含めません。回顧Fも実際の位置として集計し、同じレースは1回だけ数えます。結果がないレースは対象頭数にも含みません。'));
  }
  // Extract candidates from the existing prose; never persist or replace the original review.
  function parseLap(r){
    const text=String(r.review||''),m=text.match(/ラップ(?:タイム)?(?:は|[:：])?\s*([0-9]+\.[0-9]+(?:\s*[-－―–→,、]\s*[0-9]+\.[0-9]+){2,})/);
    if(!m)return null;
    const laps=(m[1].match(/\d+\.\d+/g)||[]).map(Number),distance=Number(ref(r).distance);
    if(!distance||distance%100||laps.length!==Math.ceil(distance/200)||laps.some(x=>!Number.isFinite(x)||x<4||x>35))return null;
    const first=distance%200||200,segments=laps.map((_,i)=>i?200:first);
    const total=laps.reduce((a,b)=>a+b,0),time=text.match(/(\d+)分(\d{1,2})秒(\d)?/);
    const winnerTime=time?Number(time[1])*60+Number(time[2])+(Number(time[3])||0)/10:null;
    if(winnerTime!=null&&Math.abs(total-winnerTime)>1.0)return null;
    const front=first===200&&distance>=1200?laps.slice(0,3).reduce((a,b)=>a+b,0):null;
    const back=distance>=1200?laps.slice(-3).reduce((a,b)=>a+b,0):null;
    return {record:r,laps,segments,distance,total,front,back};
  }
  const lapCache=new WeakMap();
  function lapOf(r){if(!lapCache.has(r))lapCache.set(r,parseLap(r));return lapCache.get(r);}
  function cohortOf(chosen,rows){const x=ref(chosen.record),day=dateKey(x.date);return rows.map(lapOf).filter(Boolean).filter(l=>reviewIdentity(l.record)!==reviewIdentity(chosen.record)&&dateKey(ref(l.record).date)<day&&['venue','surface','distance','trackCondition'].every(k=>String(ref(l.record)[k])===String(x[k])));}
  function lapChart(chosen,cohort){
    const W=700,H=290,L=49,R=20,T=24,B=40,series=[chosen,...cohort];
    const vals=series.flatMap(l=>l.laps.map((v,i)=>v*200/l.segments[i]));const lo=Math.floor(Math.min(...vals)*2)/2-.3,hi=Math.ceil(Math.max(...vals)*2)/2+.3;
    const x=i=>L+i*(W-L-R)/Math.max(1,chosen.laps.length-1),y=v=>T+(v-lo)*(H-T-B)/(hi-lo);
    const poly=l=>l.laps.map((v,i)=>`${x(i)},${y(v*200/l.segments[i])}`).join(' ');
    const base=cohort.length?chosen.laps.map((_,i)=>median(cohort.map(l=>l.laps[i]*200/l.segments[i]))):null;
    let grid='';for(let i=0;i<=4;i++){const v=lo+(hi-lo)*i/4;grid+=`<line class="pa-tick" x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L-8}" y="${y(v)+4}" text-anchor="end">${num(v)}</text>`;}
    let dist=0;const ticks=chosen.segments.map((s,i)=>{dist+=s;return `<text x="${x(i)}" y="${H-12}" text-anchor="middle">${dist}</text>`;}).join('');
    return `<div class="pa-chart-wrap"><svg class="pa-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="対象レースと同条件の過去ラップ比較。下ほど速い。縦軸は200m換算秒、横軸は通過距離メートル"><text x="${L}" y="13">200m換算・秒 / 下ほど速い</text>${grid}${cohort.map(l=>`<polyline points="${poly(l)}" fill="none" stroke="${violet}" stroke-opacity=".18" stroke-width="1.5"/>`).join('')}${base?`<polyline points="${base.map((v,i)=>`${x(i)},${y(v)}`).join(' ')}" fill="none" stroke="${violet}" stroke-width="2.5" stroke-dasharray="6 5"/>`:''}<polyline points="${poly(chosen)}" fill="none" stroke="${mint}" stroke-width="3"/>${chosen.laps.map((v,i)=>`<circle cx="${x(i)}" cy="${y(v*200/chosen.segments[i])}" r="4" fill="${mint}"><title>${chosen.segments.slice(0,i+1).reduce((a,b)=>a+b,0)}m：${v}秒 / 区間${chosen.segments[i]}m</title></circle>`).join('')}${ticks}</svg></div><div class="pa-legend"><span><i style="background:${mint}"></i>対象レース</span><span><i style="background:${violet}"></i>同条件・過去${cohort.length}件の中央値</span></div>`;
  }
  function scatter(laps){
    const valid=laps.filter(l=>l.front!=null&&l.back!=null);const groups=new Map();for(const l of valid){const x=ref(l.record),k=[x.venue,x.surface,x.distance,x.trackCondition].join('|');if(!groups.has(k))groups.set(k,[]);groups.get(k).push(l);}
    // Each scatter compares one course/distance/going, never raw times across different courses.
    const group=[...groups.values()].sort((a,b)=>b.length-a.length)[0]||[];if(group.length<2)return empty('同じ競馬場・距離・馬場で比較できる前後半ラップが2件以上になると表示します。');
    const f=group.map(l=>l.front),b=group.map(l=>l.back),minF=Math.min(...f)-.5,maxF=Math.max(...f)+.5,minB=Math.min(...b)-.5,maxB=Math.max(...b)+.5,W=650,H=290,L=60,T=25;
    const x=v=>L+(v-minF)*(W-L-20)/(maxF-minF),y=v=>T+(v-minB)*(H-T-45)/(maxB-minB);
    let grid='';for(let i=0;i<5;i++){const fv=minF+(maxF-minF)*i/4,bv=minB+(maxB-minB)*i/4;grid+=`<line class="pa-tick" x1="${x(fv)}" x2="${x(fv)}" y1="${T}" y2="${H-45}"/><line class="pa-tick" x1="${L}" x2="${W-20}" y1="${y(bv)}" y2="${y(bv)}"/><text x="${x(fv)}" y="${H-25}" text-anchor="middle">${num(fv)}</text><text x="${L-8}" y="${y(bv)+3}" text-anchor="end">${num(bv)}</text>`;}
    const r=ref(group[0].record);return `<p class="pa-muted">${E(r.venue)} ${E(r.surface)}${E(r.distance)}m・${E(r.trackCondition)}／${group.length}件。左ほど前半が速く、下ほど後半が速い。同条件の記述比較です。</p><div class="pa-chart-wrap"><svg class="pa-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="同条件の前半600mと後半600mの散布図">${grid}${group.map(l=>`<circle cx="${x(l.front)}" cy="${y(l.back)}" r="6" fill="${mint}" fill-opacity=".65" stroke="${mint}"><title>${E(reviewTitle(l.record))} 前半${num(l.front)}秒・後半${num(l.back)}秒</title></circle>`).join('')}<text x="${W/2}" y="${H-3}" text-anchor="middle">前半600m（秒）</text><text x="${L}" y="13">後半600m（秒）</text></svg></div>`;
  }
  function renderResearch(){
    const el=document.getElementById('publicResearchMain');if(!el)return;
    let body=hero('COURSE & LAP LAB','レース研究','展開を分解して、レースの中身を比較する。');
    if(!state.reviews){el.innerHTML=`<div class="pa">${body}${panel('回顧から分析を始める',loadReviewsUI())}</div>`;return;}
    const rows=matchingReviews(),laps=rows.map(lapOf).filter(Boolean).sort((a,b)=>dateKey(ref(b.record).date).localeCompare(dateKey(ref(a.record).date))),chosen=laps.find(l=>reviewIdentity(l.record)===state.lapId)||laps[0];
    const cohort=chosen?cohortOf(chosen,rows):[];
    const {venue,surface,distance,trackCondition}=state.research;
    const lapRanking=reviewLapRankingHTML(state.reviews,{venue,surface,distance,trackCondition});
    body+=panel('比較する条件',researchFilters())+lapRanking+`<div class="pa-stats">${stat('条件に一致する回顧',rows.length,'レース')}${stat('実数ラップ抽出候補',laps.length,'レース')}${stat('展開が判定済み',rows.filter(r=>['high','middle','slow','mid'].includes(simpleReviewEvents(r)?.pace)).length,'レース')}</div>`+eventCards(rows);
    if(chosen){const options=laps.map(l=>`<option value="${E(reviewIdentity(l.record))}" ${l===chosen?'selected':''}>${E(reviewTitle(l.record))}</option>`).join('');
      body+=panel('区間ラップを比較',`<label class="pa-muted">対象レース<select class="pa-select" aria-label="ラップ比較の対象レース" onchange="PA.pickLap(this.value)">${options}</select></label>${lapChart(chosen,cohort)}<div class="pa-stats">${stat('走破ラップ合計',num(chosen.total),'秒')}${stat('前半600m',num(chosen.front),'秒')}${stat('後半600m',num(chosen.back),'秒')}</div>${note(`本文からの自動抽出候補です。元資料との照合は未実施。比較対象は同競馬場・芝ダート・距離・馬場状態かつ対象日より前の${cohort.length}件（クラス混在）。件数が少ない場合は標準値と断定しません。100m区間は200m換算して描画します。レースラップは各馬自身のラップではありません。`)}<details><summary>元の回顧と区間値を見る</summary><p class="pa-muted">${E(chosen.record.review)}</p><div class="pa-scroll"><table class="pa-table"><thead><tr><th>区間</th><th>距離</th><th>秒</th></tr></thead><tbody>${chosen.laps.map((v,i)=>`<tr><td>${i+1}</td><td>${chosen.segments[i]}m</td><td>${num(v)}</td></tr>`).join('')}</tbody></table></div></details>`);
    }else body+=panel('区間ラップを比較',empty('この条件では、距離・区間数を確認できるラップ列が見つかりません。条件を広げてください。'));
    body+=panel('前半の負荷 × 後半の速さ',scatter(laps))+panel('条件に一致する回顧',rows.length?rows.slice(0,state.researchLimit).map(r=>`<details style="padding:10px 0;border-top:1px solid var(--pa-line)"><summary>${E(reviewTitle(r))} <span class="pa-tag">${E(publicReviewClass(r))}</span></summary><p class="pa-muted">${E(r.review)}</p><p class="pa-muted">${E(r.analysis)}</p></details>`).join('')+(rows.length>state.researchLimit?btn('さらに20件表示','PA.moreResearch()',true):''):empty('条件に一致する回顧がありません。'));
    el.innerHTML=`<div class="pa">${body}</div>`;
    renderReviewLapRankingTable();
  }
  let radarSequence=0;
  publicRadar = h => {
    const gradientId="paRadarGlow"+(++radarSequence);
    const keys=Object.keys(publicLabels),short=['総合','競馬場','距離','馬場','調子','ラップ'],C=150,R=91,xy=(i,v)=>{const a=-Math.PI/2+i*Math.PI*2/keys.length;return [C+Math.cos(a)*R*v/6,C+Math.sin(a)*R*v/6];},points=v=>keys.map((_,i)=>xy(i,v).join(',')).join(' ');
    const vals=keys.map(k=>h.factors?.[k]!=null&&Number.isFinite(Number(h.factors[k]))?Math.max(0,Math.min(6,Number(h.factors[k]))):null),poly=vals.map((v,i)=>xy(i,v??0).join(',')).join(' ');
    return `<svg class="pa-radar" viewBox="0 0 300 300" role="img" aria-label="${E(h.name)}の6項目評価。各軸0から6、欠測は点線表示"><defs><radialGradient id="${gradientId}"><stop stop-color="#79edc9" stop-opacity=".32"/><stop offset="1" stop-color="#79edc9" stop-opacity=".04"/></radialGradient></defs><circle cx="150" cy="150" r="110" fill="url(#${gradientId})"/>${[1,2,3,4,5,6].map(v=>`<polygon points="${points(v)}" fill="none" stroke="#9bbed4" stroke-opacity="${v===6?.3:.12}" stroke-width="${v===6?1.4:1}"/>`).join('')}${keys.map((_,i)=>{const [x,y]=xy(i,6);return `<line x1="150" y1="150" x2="${x}" y2="${y}" stroke="#9bbed4" stroke-opacity=".15"/>`;}).join('')}<polygon data-score points="${poly}" fill="#79edc92b" stroke="${mint}" stroke-width="2.4" ${vals.includes(null)?'stroke-dasharray="5 3"':''}/>${vals.map((v,i)=>{if(v==null)return '';const [x,y]=xy(i,v);return `<circle cx="${x}" cy="${y}" r="4" fill="${mint}" stroke="#173c3a" stroke-width="2"/>`;}).join('')}${keys.map((k,i)=>{const [x,y]=xy(i,8);return `<text x="${x}" y="${y}" fill="#c4d3e3" font-size="11" text-anchor="middle" dominant-baseline="middle">${short[i]}<tspan x="${x}" dy="16" fill="${vals[i]==null?'#8290a4':mint}" font-size="14" font-weight="700">${vals[i]==null?'未評価':num(vals[i])}</tspan></text>`;}).join('')}</svg>`;
  };
  function historyDate(date){
    return date.replace(/^(\d{4})(\d{2})(\d{2})$/,'$1/$2/$3');
  }
  function reviewRun(run){
    const evaluation=['S','A','B','C','D','F','good','mid','bad'].includes(run.evaluation)?aiNormEval(run.evaluation):null;
    const comment=String(run.comment||'').trim();
    const timing=run.timing;
    const halfLoad=timing?.frontRank?.percent==null||timing?.backRank?.percent==null?'未確認':`前半 上位${num(timing.frontRank.percent)}% ／ 後半 上位${num(timing.backRank.percent)}%`;
    const load=run.percent==null?'未確認':`上位${num(run.percent)}%${timing?.loadRank?`（${timing.loadRank.place}位／${timing.count}件）`:''}`;
    const laps=timing?.laps.map((seconds,index)=>`${timing.segments[index]===200?'':timing.segments[index]+'m '}${num(seconds)}`).join(' − ');
    return `<details class="pa-run-review"><summary>
      <span class="pa-recent-race"><strong>${E(run.name)}</strong><small>${E(historyDate(run.date))}${run.conditions?' · '+E(run.conditions):''}</small><small>決着時計 ${timing?RaceConditionSummary.formatTime(timing.total):'未確認'}</small><small>前後半負荷 ${halfLoad}</small><small>同条件での負荷 ${load}</small></span>
      <span class="pa-recent-grades">
        ${run.level?`<span class="pa-history-grade pa-history-level" data-grade="${E(run.level)}">レースレベル ${E(run.level)}</span>`:''}
        <span class="pa-history-grade" data-grade="${E(evaluation)}">馬の回顧 ${evaluation||'—'}</span>
      </span>
    </summary>${laps?`<p class="pa-muted">区間ラップ（秒） ${laps}</p>`:'<p class="pa-muted">区間ラップ未確認</p>'}<p class="pa-run-comment">${comment?E(comment):'回顧コメントは未登録です。'}</p></details>`;
  }
  function horseFoot(h){
    const bonuses=Object.entries(h.aptitudeBonuses||{}).filter(([,value])=>value>0);
    const strengths=bonuses.length?`<ul class="pa-aptitude-bonuses">${bonuses.map(([key,value])=>
      `<li><span>${E(publicLabels[key])} <small>${h[key+'Stats'].count}走</small></span><b>+${num(value,2)}</b></li>`
    ).join('')}</ul>`:'<p class="pa-muted">適性加点なし</p>';
    const scoredRuns=h.raceLevelHighlights||[];
    const raceBasis=h.raceLevelCount
      ? `採点対象${h.raceLevelCount}走のうち、プラス点が付いたのは${h.raceLevelPositiveCount||0}走です。`
      : 'この予想でのレース加点はありません。';
    const levelSummary=scoredRuns.length
      ? `<p class="pa-level-highlights-title">プラス点が高かったレース</p><ul class="pa-recent-reviews">${scoredRuns.map(run=>`<li>${reviewRun(run)}</li>`).join('')}</ul>`
      : '';
    const recent=h.recentReviews||[];
    return `<div class="pa-horse-evidence">
      <section><h4>評価の強み</h4>${strengths}</section>
      <section><h4>過去走のレースレベル</h4>
        ${h.customScore!=null&&h.raceLevelBonus>0?`<ul class="pa-aptitude-bonuses"><li><span>レース加点</span><b>+${num(h.raceLevelBonus,2)}</b></li></ul>`:''}
        <p class="pa-muted">レースレベルは、同じ競馬場・芝ダート・距離・馬場で、前半と後半のラップの速さを合わせて判定します。レースレベルが高く、そのレースでの馬の回顧評価も高いほど、プラス点が大きくなります。</p>
        <p class="pa-muted">${raceBasis}</p>${levelSummary}
      </section>
      <section><h4>直近の回顧</h4>
        ${recent.length?`<ol class="pa-recent-reviews">${recent.map(run=>`<li>${reviewRun(run)}</li>`).join('')}</ol>`:'<p class="pa-muted">開催日を確認できる過去走がありません</p>'}
      </section>
      ${h.known?btn('この馬の過去走を見る',`PA.openHorse(${JSON.stringify(h.name)})`,true):''}
    </div>`;
  }
  PA.openHorse=name=>jumpToHorse(name);
  window.addEventListener('public-schedule-ready',refreshCurrent);
  window.addEventListener('public-app-ready',refreshCurrent);
  document.getElementById('publicPredictMain')?.addEventListener('toggle',event=>{
    const details=event.target;
    if(details.id!=='paPredictionAnalysis')return;
    if(details.dataset.skipInitialOpen==='true'){delete details.dataset.skipInitialOpen;return;}
    if(details.open&&!state.conditionData&&!state.conditionPromise&&!state.conditionError)PA.loadConditionStats();
  },true);
  PA.setScope=scope=>{state.scope=scope;state.date='';state.scenario='';state.lapClass='auto';publicSelectedRaceKey='';renderPublicPredict();};
  const archiveModels=[
    ['', '開催日で自動選択'],
    [window.SharedPredictionEngine.LEGACY_VERSION,'旧モデル（レース加点なし）'],
    [window.SharedPredictionEngine.VERSION,'新モデル（レース加点あり）']
  ];
  let archiveModel='';
  PA.setArchiveModel=value=>{
    if(state.scope!=='archive'||!state.reviews||!archiveModels.some(([version])=>version===value))return;
    archiveModel=value;
    renderPublicPredict({localOnly:true});
    document.getElementById('paArchiveModel')?.focus({preventScroll:true});
  };
  PA.setDate=date=>{state.date=date;publicSelectedRaceKey='';renderPublicPredict();};
  PA.setGoing=value=>{state.going=value;renderPublicPredict();};
  const originalChoose=publicChooseRace;
  publicChooseRace=key=>{state.going='';state.scenario='';originalChoose(key);};
  function allRaceRows(scope=state.scope){
    const days=window.publicStartingDays?(scope==='week'?window.publicStartingDays:[]):raceDays||[];
    const week=new Set(window.WeeklyPublicationModel.scheduleDates(Date.now(),days.map(d=>d.date)).map(dateKey)),rows=[];
    for(const d of days){const date=dateKey(d.date||d.id);if(scope==='week'&&!week.has(date))continue;
      for(const v of d.venues||[])for(const r of v.races||[]){const track=String(r.track||'');rows.push({date,dayId:d.id,venue:v.name,raceNumber:r.r,raceName:r.name,surface:aiExtractSurface(track),distance:Number(aiExtractDistance(track)),trackCondition:r.trackCondition||(/不良|稍重|重|良/.test(track)?aiGetTrackCondition(track):''),track,sourceRace:r});}
    }
    return rows.sort((a,b)=>b.date.localeCompare(a.date)||a.venue.localeCompare(b.venue,'ja')||a.raceNumber-b.raceNumber);
  }
  function displayDate(date){
    const y=Number(date.slice(0,4)),m=Number(date.slice(4,6)),d=Number(date.slice(6,8));
    return `${m}/${d}（${['日','月','火','水','木','金','土'][new Date(y,m-1,d).getDay()]}）`;
  }
  PA.pickMain=key=>{
    const row=allRaceRows('week').find(r=>publicRaceKey(r)===key);if(!row)return;
    state.scope='week';state.date=row.date;state.going='';state.scenario='';state.lapClass='auto';publicSelectedRaceKey=key;renderPublicPredict();
    requestAnimationFrame(()=>document.getElementById('paSelectedRace')?.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'}));
  };
  function mainRaceCards(selected){
    const unique=new Map();for(const r of allRaceRows('week'))if(Number(r.raceNumber)===11)unique.set([r.date,r.venue,r.raceNumber].join('|'),r);
    const mains=[...unique.values()].sort((a,b)=>a.date.localeCompare(b.date)||a.venue.localeCompare(b.venue,'ja'));
    return `<div class="pa-main-pickup"><div class="pa-eyebrow">THIS WEEK / MAIN RACE</div><h3>今週のメインレース <span class="pa-tag gold">各場11R</span></h3><p class="pa-muted">開催日を切り替えず、カードから直接予想へ進めます。</p>${mains.length?`<div class="pa-main-grid">${mains.map(r=>{const key=publicRaceKey(r),active=selected&&publicRaceKey(selected)===key;return `<button type="button" class="pa-main-race${active?' selected':''}" aria-pressed="${!!active}" onclick="${E('PA.pickMain('+JSON.stringify(key)+')')}"><span class="pa-main-date">${E(displayDate(r.date))} · ${E(r.venue)} 11R</span><strong>${E(r.raceName)}</strong><span class="pa-muted">${E(r.surface)}${E(r.distance)}m <span class="pa-tag">${E(publicReviewClass({raceRef:{venue:r.venue,grade:r.sourceRace.grade}}))}</span></span><span class="pa-main-arrow">予想を見る →</span></button>`;}).join('')}</div>`:empty('今週の11Rはまだ登録されていません。開催データを読み込むと、ここに表示します。')}</div>`;
  }
  function predictionHorseList(ranked,selection,openHorses,advisorInput){
    const analysis=SI.analyse(ranked),marks=new Map((selection?.picks||[]).map(h=>[String(h.num),h]));
    const extras=new Set((selection?.extraCandidates||[]).map(h=>String(h.num)));
    const scoreMax=window.ScoreDisplayScale.maximum(publicAppliedWeights);
    const list=ranked.map(h=>{
      const id=String(h.num),pick=marks.get(id),scored=h.customScore!=null;
      const tag=pick?E(pick.mark):extras.has(id)?'紐候補':'';
      const key=E(id);
      const partsText=`基礎 ${num(h.baseScore,2)} / 適性 ${scored?num(h.bonusScore,2):'—'} / レース ${h.raceLevelPoint==null?'—':num(h.raceLevelBonus,2)}`;
      let remaining=scoreMax;
      const segments=[['base',h.baseScore],['aptitude',h.bonusScore],['race',h.raceLevelBonus]].map(([part,value])=>{
        const shown=scored&&Number.isFinite(value)?Math.min(remaining,Math.max(0,value)):0;
        remaining-=shown;
        return `<i class="pa-prediction-segment ${part}" style="width:${100*shown/scoreMax}%"></i>`;
      }).join('');
      const bar=`<span class="pa-prediction-bar" data-score-max="${scoreMax}"><span class="pa-prediction-track" role="img" aria-label="${E(scored?partsText+`。バー上限${scoreMax}点`:'未評価')}" title="${E(scored?partsText:'未評価')}">${segments}</span><small class="pa-prediction-bar-values">${E(partsText)}</small></span>`;
      return `<details data-horse-number="${key}" ${openHorses.has(id)?'open':''}>
        <summary class="pa-prediction-row"><span class="pa-prediction-mark" data-value-race="${E(advisorInput.raceId)}" data-value-num="${key}">${tag}</span><span class="pa-prediction-horse"><strong>${key}番 ${E(h.name)}</strong>${h.runningStyle?.label?`<span class="pa-prediction-style">${E(h.runningStyle.label)}</span>`:''}${window.TicketAdvisorUI?window.TicketAdvisorUI.winOddsHTML(advisorInput,Number(h.num)):''}</span>${bar}<span class="pa-prediction-points"><b>${num(h.customScore,2)}</b><small>${E(partsText)}</small></span></summary>
        <div class="pa-horse-body">${publicRadar(h)}${horseFoot(h)}</div>
      </details>`;
    }).join('');
    const basis=selection?.mainPattern?PacePredictionModel.labels[selection.mainPattern]+'想定':'スコア順を参考';
    return panel('予想・全頭評価ランキング',`<div class="pa-prediction-controls"><span class="pa-muted" data-value-race="${E(advisorInput.raceId)}">参考印（${E(basis)}）</span><span class="pa-prediction-bar-legend"><span><i class="base"></i>基礎点</span><span><i class="aptitude"></i>適性加点</span><span><i class="race"></i>レースレベル加点</span><small>バー上限 ${scoreMax}点</small></span></div>
      ${analysis.allBelow?note('評価できた馬の基礎点はいずれも3.0未満です。'):''}
      <div class="pa-list" id="paHorseList">${list}</div>${list?'':empty('出走馬が登録されていません。')}`);
  }
  PA.researchFromRace=()=>{
    const selected=allRaceRows().find(r=>publicRaceKey(r)===publicSelectedRaceKey);if(selected){state.research={venue:selected.venue,surface:selected.surface,distance:String(selected.distance||''),trackCondition:state.going||selected.trackCondition,grade:'',year:'',month:'',lapClass:''};state.lapId='';}
    switchView('publicResearch');
  };

  state.scenario='';state.lapClass='auto';
  PA.setScenario=value=>{state.scenario=['high','middle','slow'].includes(value)?value:'';renderPublicPredict();};
  PA.setLapClass=value=>{state.lapClass=value;renderPublicPredict();};
  let lapContextCache=null;
  function lapContext(selected){
    const going=selected.trackCondition||'良',grade=selected.sourceRace?.grade||selected.sourceRace?.raceClass||selected.sourceRace?.class||'',choice=LM.resolveClass(state.lapClass,grade);
    const cacheKey=[selected.date,selected.venue,selected.surface,selected.distance,going,choice].join('|');
    if(lapContextCache?.key===cacheKey&&lapContextCache.reviews===state.reviews)return lapContextCache;
    const basis=window.SharedPredictionEngine.profile({date:selected.date,venue:selected.venue,surface:selected.surface,distance:selected.distance,going,grade,lapClass:state.lapClass||'auto'},state.reviews||[],LM);
    return lapContextCache={key:cacheKey,reviews:state.reviews,choice:basis.choice,rows:basis.rows,parsed:basis.rows.map(lapOf).filter(Boolean),profile:basis.profile};
  }
  publicRaceRanking=selected=>{
    const day={date:selected.date},venue={name:selected.venue},race={...selected.sourceRace,track:selected.track||selected.sourceRace?.track||String(selected.surface||'')+String(selected.distance||'')};
    const result=window.SharedPredictionRuntime.calculate(day,venue,race,{weights:publicAppliedWeights,going:selected.trackCondition||'良',surfaceFilter:false,lapClass:state.lapClass||'auto',reviewRecords:state.reviews,includeHorseHistory:true,engineVersion:state.scope==='archive'?archiveModel:undefined});
    state.inputFingerprint=result.fingerprint;state.predictionEngine=result.engineVersion;state.lapSelection=result.selection;return result.ranked;
  };
  function averageLapChart(profile){
    if(!profile)return '';
    const W=680,H=220,L=42,T=25,B=35,values=profile.laps.map((v,i)=>v*200/profile.segments[i]),lo=Math.min(...values)-.4,hi=Math.max(...values)+.4;
    const x=i=>L+i*(W-L-15)/Math.max(1,values.length-1),y=v=>T+(v-lo)*(H-T-B)/(hi-lo);
    let distance=0;return `<div class="pa-chart-wrap"><svg class="pa-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="指定クラス群の平均ラップ。下ほど速い">${[0,1,2,3].map(i=>{const v=lo+(hi-lo)*i/3;return `<line class="pa-tick" x1="${L}" x2="${W-15}" y1="${y(v)}" y2="${y(v)}"/><text x="${L-5}" y="${y(v)+4}" text-anchor="end">${num(v)}</text>`;}).join('')}<polyline points="${values.map((v,i)=>`${x(i)},${y(v)}`).join(' ')}" fill="none" stroke="${mint}" stroke-width="3"/>${values.map((v,i)=>{distance+=profile.segments[i];return `<circle cx="${x(i)}" cy="${y(v)}" r="3" fill="${mint}"><title>${distance}m / 元区間平均${num(profile.laps[i],2)}秒</title></circle><text x="${x(i)}" y="${H-10}" text-anchor="middle">${distance}</text>`;}).join('')}<text x="${L}" y="14">200m換算秒 / 下ほど速い</text></svg></div>`;
  }
  PA.loadConditionStats=async(force=false)=>{if(state.conditionPromise)return state.conditionPromise;if(force){state.conditionData=null;state.conditionError='';for(const name of ['raceResults','raceDays','horses'])window.DataArchive?.invalidate(name);}if(state.conditionData)return state.conditionData;state.conditionError='';state.conditionPromise=(async()=>{try{const [results,days]=await Promise.all([readCollection('raceResults'),readCollection('raceDays')]);const positions=await window.loadRunningStyleIndex({predictions:[],results,days});state.conditionData={results,days,index:positions.index,failed:positions.failed};}catch(e){state.conditionError=e.message;}finally{state.conditionPromise=null;refreshCurrent();}})();return state.conditionPromise;};
  let conditionSummaryCache=null;
  function conditionSummary(context){if(conditionSummaryCache?.context===context&&conditionSummaryCache.data===state.conditionData)return conditionSummaryCache.value;const value=window.RaceConditionSummary.summarize(context.rows,state.conditionData||{});conditionSummaryCache={context,data:state.conditionData,value};return value;}
  function lapBriefing(records,selected,going,{localOnly=false}={}){
    const context=lapContext({...selected,trackCondition:going}),profile=context.profile;
    const labels=LM.classOptions.find(([k])=>k===context.choice)?.[1]||context.choice;
    let html=`<div class="pa-filters"><label>平均ラップの比較クラス<select aria-label="平均ラップの比較クラス" onchange="PA.setLapClass(this.value)">${LM.classOptions.map(([k,l])=>`<option value="${k}" ${state.lapClass===k?'selected':''}>${E(l)}</option>`).join('')}</select></label></div><p class="pa-muted">${E(selected.venue)} ${E(selected.surface)}${selected.distance}m・${E(going)}／${E(labels)}／対象日より前の回顧 ${context.rows.length}件。</p>`;
    html+=`<div class="pa-stats">${stat('平均ラップから見た傾向',profile?LM.LABELS[profile.pattern]:'材料不足')}${stat('平均に使えた実数ラップ',profile?.count||0,'レース')}${stat('前後半の差',profile?num(profile.delta,2):'—','秒 / 200m換算')}</div>`;
    if(window.RaceConditionSummary){const observed=conditionSummary(context),waiting=!state.conditionData&&!state.conditionError;
    html+=`<div class="pa-stats" id="paConditionSummary">${stat('平均走破タイム',RaceConditionSummary.formatTime(observed.time.average),'実数ラップ '+observed.time.count+'R')}${stat('勝ち馬の平均位置取り',num(observed.winners.average,1),waiting?'読み込み中…':'最終角・番手 / '+observed.winners.count+'頭・'+observed.winners.races+'R')}${stat('3着以内馬の平均位置取り',num(observed.podium.average,1),waiting?'読み込み中…':'最終角・番手 / '+observed.podium.count+'頭・'+observed.podium.races+'R')}</div><p class="pa-muted">走破タイムは全区間が揃うレースラップ合計の平均（分:秒）。位置取りは実際の着順と最終コーナー順位を確認できた馬の平均です。勝ち馬は1着、3着以内は1〜3着。同着を含み、回顧評価による除外はしません。不明は0にせず、重複レースは1回だけ数えます。</p>${state.conditionError?`<p role="alert" class="pa-muted">位置取りの集計を取得できません：${E(state.conditionError)}</p>${btn('位置取りデータを再取得','PA.loadConditionStats(true)',true)}`:''}${state.conditionData?.failed?'<p class="pa-muted">一部の位置取りは最新差分を取得できていません。確認できた記録だけで集計しています。</p>':''}`;
    html+=positionCharts(context.rows,{localOnly});if(!localOnly&&waiting&&!state.conditionPromise)Promise.resolve().then(()=>PA.loadConditionStats());}
    html+=note('対象日より前の同競馬場・芝ダート・距離・馬場・指定クラスの区間秒を算術平均。前半と後半を距離の中点で分け、200m換算で後半が0.10秒超遅ければ前傾、逆なら後傾、それ以外は平均型とする暫定基準です。中点をまたぐ区間は一定速度を仮定して按分します。今回の確定的な展開予測ではありません。');
    if(profile)html+=`<details style="margin-top:12px"><summary>平均ラップと計算根拠を見る</summary>${averageLapChart(profile)}<p class="pa-muted">前半 ${num(profile.front200,2)}秒 / 後半 ${num(profile.back200,2)}秒（200m換算）。元回顧からの抽出候補です。ラップ適性は、この平均から求めた型に該当する各馬の過去評価の平均です。</p></details>`;
    else html+=note('実数ラップが不足しているため、ラップ適性は未評価です。0点として計算せず、重みの分母からも除きます。クラス条件を広げると比較材料が増える場合があります。');
    html+=`<details style="margin-top:12px"><summary>自分の展開想定をメモする</summary><label class="pa-muted">今回のペース<select class="pa-select" aria-label="今回の展開想定" onchange="PA.setScenario(this.value)"><option value="">まだ決めない</option>${[['high','ハイペース'],['middle','ミドルペース'],['slow','スローペース']].map(([k,l])=>`<option value="${k}" ${state.scenario===k?'selected':''}>${l}想定</option>`).join('')}</select></label><p class="pa-muted">ペースの高低と前傾・後傾は別の指標です。このメモでは平均ラップ型や点数は変更しません。</p></details>`;
    html+=`<div class="pa-toolbar">${btn('条件を詳しく研究','PA.researchFromRace()',true)}</div><details style="margin-top:12px"><summary>回顧に記録された展開・枠の内訳</summary>${eventCards(context.rows,false)}</details>`;
    return html;
  }
  renderPublicPredict=({localOnly=false}={})=>{
    const el=document.getElementById('publicPredictMain');if(!el)return;
    const rows=allRaceRows(),dates=[...new Set(rows.map(r=>r.date))].sort((a,b)=>state.scope==='week'?a.localeCompare(b):b.localeCompare(a));if(!dates.includes(state.date)){const today=new Date(),todayKey=String(today.getFullYear())+String(today.getMonth()+1).padStart(2,'0')+String(today.getDate()).padStart(2,'0');state.date=(state.scope==='week'?dates.find(d=>d>=todayKey):null)||dates[0]||'';}
    const visible=rows.filter(r=>r.date===state.date),selected=visible.find(r=>publicRaceKey(r)===publicSelectedRaceKey)||null;
    let body=hero('RACE ASSISTANT','予想の根拠を、一頭ずつ。','条件の傾向、6つの評価、過去の裏付けを並べて考える。');
    const venueNames=[...new Set(visible.map(r=>r.venue))];
    body+=panel('レースを選ぶ',`<div class="pa-toolbar">${btn('今週のレース',"PA.setScope('week')",state.scope!=='week')}${btn('過去開催で振り返る',"PA.setScope('archive')",state.scope!=='archive')}</div>${visible.length?`<div class="pa-filters"><label>① 開催日<select class="pa-select" aria-label="開催日" onchange="PA.setDate(this.value)">${dates.map(d=>`<option value="${E(d)}" ${state.date===d?'selected':''}>${d.slice(0,4)}年 ${E(displayDate(d))}</option>`).join('')}</select></label><label style="grid-column:span 2">② 競馬場・レース<select class="pa-select" aria-label="予想するレース" onchange="publicChooseRace(this.value)"><option value="">競馬場・レースを選択してください</option>${venueNames.map(venue=>`<optgroup label="${E(venue)}">${visible.filter(r=>r.venue===venue).map(r=>`<option value="${E(publicRaceKey(r))}" ${selected===r?'selected':''}>${Number(r.raceNumber)===11?'★ ':''}${E(r.venue)} ${E(r.raceNumber)}R ${E(r.raceName)} · ${E(r.surface)}${E(r.distance)}m</option>`).join('')}</optgroup>`).join('')}</select></label></div>`:empty(!window.publicAppReady&&(!window.publicStartingDays||state.scope==='archive')?'開催データを読み込み中…':state.scope==='week'?'今週の開催データがまだありません。':'過去開催のデータがありません。')}${selected?`<details class="pa-main-alternatives"><summary>今週のメインレースから選ぶ</summary>${mainRaceCards(selected)}</details>`:mainRaceCards(selected)}`);
    if(!selected){el.innerHTML=`<div class="pa">${body}${panel('あなたの予想に、比較できる根拠を。',`<div class="pa-stats">${stat('評価の視点','6','項目')}${stat('比較するもの','展開','と適性')}${stat('判断の材料','実績','と件数')}</div><p class="pa-muted">レースを選ぶと印と全頭の評価が表示されます。過去の傾向を調べるなら「レース研究」へ。</p>${btn('レース研究を開く',"switchView('publicResearch')",true)}`)}</div>`;return;}
    if(window.publicStartingDays||!raceDays||!horses){
      const waiting=state.reviews
        ? '<div role="status" class="pa-muted">開催・出走馬データの照合中…</div><progress aria-label="出走馬データの照合" style="width:100%;accent-color:#79edc9"></progress>'
        : loadReviewsUI();
      el.innerHTML=`<div class="pa">${body}${panel('出走馬のデータを確認中',waiting)}</div>`;
      if(!state.reviews&&!state.reviewPromise&&!state.reviewError)Promise.resolve().then(()=>PA.loadReviews());
      return;
    }
    if(!state.reviews){el.innerHTML=`<div class="pa">${body}${panel('共通採点データを読み込み中',loadReviewsUI())}</div>`;if(!localOnly&&!state.reviewPromise&&!state.reviewError)Promise.resolve().then(()=>PA.loadReviews());return;}
    const going=state.going||selected.trackCondition||'良',working={...selected,trackCondition:going},ranked=publicRaceRanking(working),scored=ranked.filter(h=>h.customScore!=null),gap=scored.length>1?scored[0].customScore-scored[1].customScore:null;
    const sameRace=el.querySelector('#paSelectedRace')?.dataset.raceKey===publicRaceKey(selected);
    const openHorses=new Set(sameRace?[...el.querySelectorAll('#paHorseList > details[open]')].map(row=>row.dataset.horseNumber):[]);
    const analysisOpen=sameRace&&el.querySelector('#paPredictionAnalysis')?.open;
    const weightsOpen=sameRace&&el.querySelector('#paPredictionWeights')?.open;
    const modelControl=state.scope==='archive'?`<label class="pa-muted">予想モデル <select id="paArchiveModel" class="pa-select" style="width:auto" onchange="PA.setArchiveModel(this.value)">${archiveModels.map(([version,label])=>`<option value="${E(version)}" ${archiveModel===version?'selected':''}>${E(label)}</option>`).join('')}</select></label>`:'';
    body+=`<div id="paSelectedRace" data-race-key="${E(publicRaceKey(selected))}">`;
    body+=panel(`${E(selected.venue)} ${E(selected.raceNumber)}R · ${E(selected.raceName)}`,`<div><span class="pa-tag mint">${E(selected.surface)} ${E(selected.distance)}m</span><span class="pa-tag">${E(publicReviewClass({raceRef:{venue:selected.venue,grade:selected.sourceRace.grade}}))}</span><span class="pa-tag">${ranked.length}頭</span></div><div class="pa-toolbar"><label class="pa-muted">想定する馬場 <select class="pa-select" style="width:auto" aria-label="想定する馬場" onchange="PA.setGoing(this.value)">${['良','稍重','重','不良'].map(g=>`<option ${g===going?'selected':''}>${g}</option>`).join('')}</select></label><span class="pa-muted">${!selected.trackCondition&&!state.going?'馬場未登録のため「良」を仮設定。変更できます。':'馬場適性の評価に反映します。'}</span>${modelControl}</div>${state.scope==='archive'?note('過去開催の参考計算です。現在の馬の履歴を使うため、当時の発走前予想の再現・精度検証には使えません。保存済みスコアの検証は「予想の検証」で確認できます。'):''}<p class="pa-muted">評価済み ${scored.length}／${ranked.length}頭${gap==null?'':` · 1位と2位の差 ${num(gap,2)}点`}</p>${ranked.length&&scored.length*5<=ranked.length*4?'<p role="note" class="pa-coverage-warning">⚠️ 評価できている頭数が少ないため注意。未評価馬を含むため、印・順位は参考として確認してください。</p>':''}`);
    const advisorRows=ranked.filter(h=>!['取消','除外'].includes(selected.sourceRace?.horses?.find(e=>Number(e.num)===Number(h.num))?.status));
    const advisorInput={raceId:selected.raceId||publicRaceKey(selected),date:selected.date,engineVersion:state.predictionEngine,standard:Object.values(publicAppliedWeights).every(v=>Number(v)===3)&&(state.lapClass||'auto')==='auto',marks:state.lapSelection?.picks?.map(({num,mark})=>({num,mark})),fieldSize:advisorRows.length,horses:advisorRows.map(h=>({num:Number(h.num),name:h.name,score:h.customScore,recentReviews:h.recentReviews||[]}))};
    body+=predictionHorseList(ranked,state.lapSelection,openHorses,advisorInput)+'</div>';
    if(window.TicketAdvisorUI)body+=window.TicketAdvisorUI.html(advisorInput);
    const filters={venue:selected.venue,surface:selected.surface,distance:String(selected.distance),trackCondition:going};
    const records=matchingReviews(filters,selected.date);
    body+=`<details class="pa-panel" id="paPredictionAnalysis" ${localOnly&&analysisOpen?'data-skip-initial-open="true"':''} ${analysisOpen?'open':''}><summary>展開・ラップ分析と参考順位</summary>${window.renderPacePrediction(state.lapSelection,null,{summaryOnly:true})}${lapBriefing(records,selected,going,{localOnly:true})}<p class="pa-muted">共通採点 ${E(state.predictionEngine||window.SharedPredictionEngine.versionForDate(selected.date))}／入力識別 ${E(state.inputFingerprint)}</p></details>`;
    body+=`<details class="pa-panel pa-weight" id="paPredictionWeights" ${weightsOpen?'open':''}><summary>重視する項目を調整する</summary><p class="pa-muted">初期値は各3。重みを変更後に再計算してください。</p>${Object.entries(publicLabels).map(([k,l])=>`<label>${E(l)} <b id="pa-w-${k}">${publicDraftWeights[k]}</b><input aria-label="${E(l)}の重み" type="range" min="0" max="6" step="1" value="${publicDraftWeights[k]}" oninput="publicSetWeight('${k}',this.value);document.getElementById('pa-w-${k}').textContent=this.value"></label>`).join('')}${btn('この重みで再計算','publicRecalculate()')}</details>`;
    el.innerHTML=`<div class="pa">${body}</div>`;
  };

  function standardConfig(p){return ([window.SharedPredictionEngine.VERSION,window.SharedPredictionEngine.LEGACY_VERSION].includes(p.engineVersion)?window.SharedPredictionEngine.KEYS:snapshotKeys).every(k=>Number(p.weights?.[k])===3)&&!p.surfaceFilterEnabled&&(p.lapClass||'auto')==='auto';}
  state.verifyFrom='';state.verifyTo='';state.verifyAdvanced=false;state.verifyFilters={venue:'',surface:'',distance:'',grade:''};state.verifyPane='performance';state.verifyConfig='';state.verifyModel=window.SharedPredictionEngine.LEGACY_VERSION;state.verifyGoing='';
  PA.advanced=value=>{state.verifyAdvanced=value;};
  PA.verifySetting=(key,value)=>{if(key==='from')state.verifyFrom=value;if(key==='to')state.verifyTo=value;if(Object.hasOwn(state.verifyFilters,key))state.verifyFilters[key]=value;if(key==='config')state.verifyConfig=value;if(key==='model'){state.verifyModel=value;state.verifyConfig='';}if(key==='going')state.verifyGoing=value;if(key==='mode')state.verifyMode=value;renderPublicResults();};
  function verifyData(){
    const ps=state.predictions||[],rs=state.results||[],byid=new Map(rs.map(r=>[r.raceId,r])),byref=new Map(rs.map(r=>[resultIdentity(r),r]));
    let after=0,unknown=0,unmatched=0,incomplete=0,duplicates=0;const seen=new Set(),records=[];
    const AS=window.AnalysisSelection,models=[...new Set(ps.map(AS.engine))];if(!models.includes(state.verifyModel))state.verifyModel=models.includes('shared-six-v2')?'shared-six-v2':models.includes(window.SharedPredictionEngine.VERSION)?window.SharedPredictionEngine.VERSION:models[0]||'';const configs=[...new Map(ps.filter(p=>AS.engine(p)===state.verifyModel).map(p=>[AS.setting(p),p])).entries()];if(state.verifyConfig&&!configs.some(([k])=>k===state.verifyConfig))state.verifyConfig='';for(const key of Object.keys(state.verifyFilters))if(state.verifyFilters[key]&&!ps.filter(p=>AS.engine(p)===state.verifyModel).some(p=>String(AS.context(p)[key])===String(state.verifyFilters[key])))state.verifyFilters[key]='';const eligible=[];
    for(const p of [...ps].sort((a,b)=>String(a.createdAt||'').localeCompare(String(b.createdAt||'')))){
      const raceDate=dateKey(p.raceSnapshot?.date||p.raceRef?.date||(state.verifyDays||[]).find(d=>d.id===p.raceRef?.dayId)?.date),created=new Date(p.createdAt),stamp=Number.isFinite(created.getTime())?created.toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'}).replace(/-/g,''):'';
      const isAfter=!!(raceDate&&stamp&&stamp>raceDate);if(isAfter)after++;if(!raceDate||!stamp)unknown++;
      if(state.verifyMode==='dated'&&(!raceDate||!stamp||isAfter))continue;
      if(state.verifyMode==='retro'&&!isAfter)continue;
      if(state.verifyFrom&&(!raceDate||raceDate<dateKey(state.verifyFrom)))continue;if(state.verifyTo&&(!raceDate||raceDate>dateKey(state.verifyTo)))continue;
      eligible.push(p);
    }
    const selected=AS.select(eligible,{engineVersion:state.verifyModel,settingKey:state.verifyConfig,trackGoing:state.verifyGoing},state.verifyDays||[]).filter(p=>Object.entries(state.verifyFilters).every(([k,v])=>!v||String(AS.context(p)[k])===String(v)));duplicates=eligible.filter(p=>AS.engine(p)===state.verifyModel&&(!state.verifyConfig||AS.setting(p)===state.verifyConfig)&&(!state.verifyGoing||AS.actualGoing(p,state.verifyDays||[])===state.verifyGoing)&&Object.entries(state.verifyFilters).every(([k,v])=>!v||String(AS.context(p)[k])===String(v))).length-selected.length;
    for(const p of selected){
      const identity=raceIdentity(p);if(seen.has(identity)){duplicates++;continue;}seen.add(identity);
      const r=byid.get(p.raceId)||byref.get(identity);if(!r){unmatched++;continue;}
      const hs=r.result?.horses||[],valid=hs.length&&hs.every(h=>['取消','中止'].includes(h.status)||(Number(h.finish)>0&&Number.isFinite(Number(h.finish))));
      if(r.resultStatus!=='complete'||!valid){incomplete++;continue;}
      const rm=new Map(hs.map(h=>[String(h.num),h])),horses=(p.horses||[]).map(h=>{const result=rm.get(String(h.num));return {...h,finish:result?.finish,resultStatus:result?.status||'',excluded:result?.status==='取消'};}).filter(h=>!h.excluded&&h.score!=null&&Number.isFinite(Number(h.score))&&(h.resultStatus==='中止'||Number(h.finish)>0));
      // Preserve original #1; do not substitute another horse if its result is absent/cancelled.
      const top=horses.find(h=>Number(h.rank)===1),savedRanked=(p.horses||[]).filter(h=>h.score!=null&&Number.isFinite(Number(h.score))&&Number(h.rank)>0).sort((a,b)=>a.rank-b.rank);
      records.push({p,resultDoc:r,horses,top,gap:savedRanked.length>1?Number(savedRanked[0].score)-Number(savedRanked[1].score):null});
    }
    return {configs,models,contexts:ps.filter(p=>AS.engine(p)===state.verifyModel).map(AS.context),records,after,unknown,unmatched,incomplete,duplicates};
  }
  function wilson(hit,n){if(!n)return [0,0];const p=hit/n,z=1.96,den=1+z*z/n,c=(p+z*z/(2*n))/den,h=z*Math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den;return [Math.max(0,c-h),Math.min(1,c+h)];}
  function rateChart(groups,label){
    const W=640,L=95,R=80,T=24,row=48,H=T+groups.length*row+30,barW=W-L-R;
    const grid=[0,25,50,75,100].map(v=>`<line class="pa-tick" x1="${L+barW*v/100}" x2="${L+barW*v/100}" y1="${T-10}" y2="${H-25}"/><text x="${L+barW*v/100}" y="${H-6}" text-anchor="middle">${v}%</text>`).join('');
    return `<div class="pa-chart-wrap"><svg class="pa-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${E(label)}。横棒は3着内率、線は95パーセントWilson区間">${grid}${groups.map((g,i)=>{const y=T+i*row,[lo,hi]=wilson(g.hit,g.n),v=g.n?g.hit/g.n:0;return `<text x="${L-10}" y="${y+17}" text-anchor="end">${E(g.label)}</text><rect x="${L}" y="${y+6}" width="${barW*v}" height="18" rx="4" fill="${mint}" fill-opacity=".6"/>${g.n?`<line x1="${L+barW*lo}" x2="${L+barW*hi}" y1="${y+15}" y2="${y+15}" stroke="${gold}" stroke-width="2"/><line x1="${L+barW*lo}" x2="${L+barW*lo}" y1="${y+10}" y2="${y+20}" stroke="${gold}"/><line x1="${L+barW*hi}" x2="${L+barW*hi}" y1="${y+10}" y2="${y+20}" stroke="${gold}"/>`:''}<text x="${W-R+8}" y="${y+14}">${pct(g.hit,g.n)}</text><text x="${W-R+8}" y="${y+29}">${g.hit}/${g.n}件</text>`;}).join('')}</svg></div>`;
  }
  const originalHistory=renderPublicHistory;
  PA.traitData=()=>{if(!state.predictions)return null;const d=verifyData(),rows=d.records.map(r=>window.AnalysisArchiveModel.rawRow(r.p,[r.resultDoc],state.verifyDays||[],state.verifyStyles||new Map()));return window.PodiumTraitsModel.publication(rows,new Date().toISOString());};
  PA.showVerification=pane=>{state.verifyPane=pane;switchView('publicResults');};
  function resultTabs(active){return `<div class="pa pa-subnav"><div class="pa-toolbar">${btn('予想実績・スコア検証',"PA.showVerification('performance')",active!=='results'||state.verifyPane!=='performance')}${btn('好走馬の特徴',"PA.showVerification('profile')",active!=='results'||state.verifyPane!=='profile')}${btn('保存済み予想を見る',"switchView('publicHistory')",active!=='history')}</div></div>`;}
  function verificationPanel(){
    let body=hero('PREDICTION AUDIT','予想精度・実績','採点モデルごとに、当時のスコアと結果を比較。馬場はまとめて、必要な条件だけ絞り込む。');
    if(!state.predictions)return `<div class="pa">${body}${panel('保存済みスコアを検証',`<p class="pa-muted">保存済み予想と結果を読み込みます。採点モデルを選び、馬場をまとめた実績と好走馬の特徴を確認できます。</p>${btn(state.verifyPromise?'読み込み中…':'スコア検証データを読み込む','PA.loadVerification()',false,!!state.verifyPromise)}${state.verifyError?`<p role="alert" class="pa-inline-error">${E(state.verifyError)}</p>`:''}`)}</div>`;
    if(state.verifyError)body+=`<p role="alert" class="pa-inline-error">一部データを取得できません：${E(state.verifyError)}</p>`;
    const data=verifyData(),{records}=data,hs=records.flatMap(r=>r.horses),groups=Array.from({length:5},(_,i)=>({label:i===4?'8点以上':`${i*2}〜${i*2+2}点未満`,n:0,hit:0})),ranks=['1位','2位','3位','4〜5位','6位以下'].map(label=>({label,n:0,hit:0})),gaps=['0〜0.5未満','0.5〜1未満','1〜2未満','2点以上'].map(label=>({label,n:0,hit:0}));
    for(const h of hs){const idx=Math.max(0,Math.min(4,Math.floor(Number(h.score)/2))),g=groups[idx];g.n++;if(h.finish!=null&&Number(h.finish)<=3)g.hit++;const rank=Number(h.rank);if(rank>0){const x=ranks[rank<=3?rank-1:rank<=5?3:4];x.n++;if(h.finish!=null&&Number(h.finish)<=3)x.hit++;}}
    for(const r of records){if(!r.top||r.gap==null||r.gap<0)continue;const g=gaps[r.gap<.5?0:r.gap<1?1:r.gap<2?2:3];g.n++;if(r.top.finish!=null&&Number(r.top.finish)<=3)g.hit++;}
    const courseFilters=[['venue','競馬場'],['surface','コース'],['distance','距離'],['grade','クラス']].map(([k,label])=>`<label>${label}<select aria-label="検証の${label}" onchange="PA.verifySetting('${k}',this.value)"><option value="">すべて</option>${[...new Set(data.contexts.map(c=>c[k]).filter(Boolean))].sort((a,b)=>String(a).localeCompare(String(b),'ja',{numeric:true})).map(v=>`<option value="${E(v)}" ${String(state.verifyFilters[k])===String(v)?'selected':''}>${E(v)}${k==='distance'?'m':''}</option>`).join('')}</select></label>`).join('');
    body+=panel('比較する記録',`<div class="pa-filters"><label>保存タイミング<select aria-label="検証の保存タイミング" onchange="PA.verifySetting('mode',this.value)">${[['dated','開催日以前に保存（発走前未確認）'],['retro','開催日の翌日以降に保存'],['all','すべての保存記録']].map(([k,l])=>`<option value="${k}" ${state.verifyMode===k?'selected':''}>${l}</option>`).join('')}</select></label><label>採点モデル<select aria-label="検証の採点モデル" onchange="PA.verifySetting('model',this.value)">${data.models.map(m=>`<option value="${E(m)}" ${m===state.verifyModel?'selected':''}>${E(AnalysisSelection.modelLabel(m))}</option>`).join('')}</select></label><label>馬場<select aria-label="検証の馬場" onchange="PA.verifySetting('going',this.value)"><option value="">すべての馬場を合算</option>${['良','稍重','重','不良'].map(g=>`<option ${g===state.verifyGoing?'selected':''}>${g}</option>`).join('')}</select></label></div><details ${state.verifyAdvanced?'open':''} ontoggle="PA.advanced(this.open)"><summary>競馬場・期間・重みなどで絞る</summary><div class="pa-filters"><label style="grid-column:span 2">重み・詳細設定（任意）<select aria-label="スコア検証の計算設定" onchange="PA.verifySetting('config',this.value)"><option value="">すべての重み・詳細設定</option>${data.configs.map(([k,p])=>`<option value="${E(k)}" ${state.verifyConfig===k?'selected':''}>${standardConfig(p)?'標準設定 · ':''}総合${E(p.weights?.overall)} / 場${E(p.weights?.venue)} / 距離${E(p.weights?.distance)} / 馬場${E(p.weights?.condition)} / 調子${E(p.weights?.form)} / ラップ${E(p.weights?.lap??'旧版対象外')} · ${E(p.engineVersion)} · ラップ条件${E(p.lapClass||'旧版対象外')} · 芝ダート除外${p.surfaceFilterEnabled?'あり':'なし'}</option>`).join('')}</select></label>${courseFilters}<label>開始日<input type="date" aria-label="検証の開始日" value="${E(state.verifyFrom)}" onchange="PA.verifySetting('from',this.value)"></label><label>終了日<input type="date" aria-label="検証の終了日" value="${E(state.verifyTo)}" onchange="PA.verifySetting('to',this.value)"></label></div></details><div class="pa-stats">${stat('選択モデル・結果確定の対象',records.length,'レース')}${stat('スコアと着順が揃う',hs.length,'頭')}${stat('全保存記録',state.predictions.length,'件')}</div>${note(`モデルごとに1レース1予想。開催設定の馬場に合う保存を優先し、重複は最初の保存を採用。馬場・重みは初期表示で合算し、モデル間の点数は混ぜません。除外した重複${data.duplicates}件、結果未照合${data.unmatched}件、部分入力等${data.incomplete}件。全記録のうち翌日以降の保存${data.after}件、日付不明${data.unknown}件。取消は分母から除き、中止は不的中に含めます。同日保存は発走前か未確認で、予測精度の証明ではありません。`)}`);
    if(state.verifyPane==='profile')return `<div class="pa">${body}</div>`;
    const rows=records.map(r=>AnalysisArchiveModel.rawRow(r.p,[r.resultDoc],state.verifyDays||[],state.verifyStyles||new Map())),summary=WeeklyReviewModel.summarize(rows),marks=WeeklyReviewModel.markStats(rows);
    body+=panel('選択したモデルの予想実績',`<div class="pa-stats">${stat('結果確定・本命出走',summary.total,'レース')}${stat('◎1着率',pct(summary.wins,summary.total),'')}${stat('◎3着内率',pct(summary.places,summary.total),'')}</div><details><summary>印別成績と馬券回収率を見る</summary><div class="pa-scroll"><table class="pa-table"><thead><tr><th>印</th><th>対象</th><th>平均着順</th><th>1着率</th><th>3着内率</th></tr></thead><tbody>${marks.map(m=>`<tr><th>${m.mark}</th><td>${m.count}</td><td>${num(m.average,2)}</td><td>${pct(m.wins,m.count)}</td><td>${pct(m.places,m.count)}</td></tr>`).join('')}</tbody></table><table class="pa-table"><thead><tr><th>印5頭BOX・100円/点</th><th>集計R</th><th>回収率</th><th>結果・払戻不足</th></tr></thead><tbody>${RaceBettingModel.simulate(rows).map(b=>`<tr><th>${E(b.label)}</th><td>${b.races}</td><td>${b.roi==null?'—':num(b.roi)+'%'}</td><td>${b.missing}R</td></tr>`).join('')}</tbody></table></div><p class="pa-muted">確定払戻が揃うレースのみ。払戻未登録を外れとして数えません。本命取消・中止 ${summary.excluded}Rは率の分母から除外。</p></details>`);
    const saved=records.filter(r=>r.p.ticketStrategies?.version===1);
    if(window.TicketAdvisorUI?.summarize){
      const totals=window.TicketAdvisorUI.summarize(saved);
      const cards=Object.entries({balanced:'バランス型（推奨）',hit:'的中率重視',value:'期待値重視'}).map(([key,title])=>{
        const t=totals[key];
        return `<article class="ta-card"><strong>${title}</strong>
         <div class="ta-bar"><b>的中率 ${pct(t.hits,t.bought)}</b><b>回収率 ${pct(t.paid,t.stake)}</b></div>
         <p>的中 ${t.hits} / ${t.bought}戦 · 購入額回収確率 ${pct(t.recovered,t.bought)}<br>購入 ${t.stake.toLocaleString()}円 ／ 払戻 ${t.paid.toLocaleString()}円 ／ 収支 ${(t.paid-t.stake).toLocaleString()}円</p>
         <small>見送り ${t.skip}戦 · 払戻未確定・全額返還 ${t.unknown}戦</small></article>`;
      }).join('');
      body+=panel('推奨馬券の成績比較',note('標準予想と一緒に保存した3案のみ。保存済み '+saved.length+'戦 ／ 対象 '+records.length+'戦。発走前の保存は保証されません。')+(saved.length?cards+note('各案1,000円・目標120%。最低回収率は的中率重視100%、ほか300%。見送り・未確定・返還分は購入額から除外。'):''));
    }
    body+=panel('スコア帯別・3着内率',rateChart(groups,'スコア帯別の3着内率')+note('線は95% Wilson区間の参考表示です。少数例や同一レース内の相関、対象の偏りを考慮し、次走の的中確率としては扱いません。'));
    body+=`<div class="pa-grid">${panel('予想順位別・3着内率',rateChart(ranks,'順位別の3着内率'))}${panel('1位と2位の点差・本命3着内率',rateChart(gaps,'点差別の本命3着内率'))}</div>`;
    return `<div class="pa">${body}</div>`;
  }
  renderPublicResults=()=>{const el=document.getElementById('publicResultsMain');if(el){el.dataset.auditPane=state.verifyPane;el.innerHTML=`<div id="paVerification">${resultTabs('results')}${verificationPanel()}</div>${state.verifyPane==='profile'?'<div id="publicProfileSlot"></div>':''}`;}};
  renderPublicHistory=()=>{originalHistory();const el=document.getElementById('publicHistoryMain');if(el)el.insertAdjacentHTML('afterbegin',resultTabs('history')+'<div class="pa">'+(publicHistorySelected>=0?'<p class="pa-muted">採点版：'+E(publicHistoryItems[publicHistorySelected]?.engineVersion||'旧版')+'／入力識別：'+E(publicHistoryItems[publicHistorySelected]?.inputFingerprint||'旧版に記録なし')+'</p>':'')+note('ここは保存時点の予想スコア・順位・5項目を表示しています。現在の馬評価では再計算しません。表示する着順は後から保存された結果です。')+'</div>');};
  const originalHorseDetail=renderHorseDetail;
  renderHorseDetail=()=>{
    originalHorseDetail();
    const detail=document.querySelector('#horseDetailEl .horse-detail');
    if(!detail || !selectedHorse || selectedHorse.deleted)return;
    const memo=detail.querySelector('.memo-box');
    const results=detail.querySelector('.results-list');
    if(!memo || !results)return;
    const heading=memo.nextElementSibling;
    const runs=selectedHorse.races || [];
    if(runs.length && heading?.textContent.trim()==='分析'){
      heading.textContent='過去走の評価';
      const summary=heading.nextElementSibling;
      summary.classList.add('pa-summary');
      const linked=document.createElement('div');
      linked.className='pa-linked';
      linked.textContent='ID照合済み '+runs.filter(r=>r.raceId).length+'走';
      summary.lastElementChild.append(linked);
      for(const table of detail.querySelectorAll(':scope > div > table')){
        table.parentElement.classList.add('pa-breakdown');
      }
    }
    const research=document.createElement('button');
    research.type='button';
    research.className='pa-research';
    research.textContent='レース研究を見る →';
    research.onclick=()=>switchView('publicResearch');
    const recent=Array.from(detail.querySelectorAll(':scope > .section-lbl'))
      .find(label=>label.textContent.trim()==='近走評価');
    (recent || results).before(research);
    const memoTitle=memo.previousElementSibling;
    if(memoTitle?.textContent.trim()==='MEMO')memoTitle.remove();
    results.after(memo);
  };
  const nav=document.querySelector('.nav-tabs'),content=document.querySelector('.content');
  const research=document.createElement('div');research.className='view';research.id='view-publicResearch';research.innerHTML='<div class="public-dashboard" id="publicResearchMain"></div>';content.appendChild(research);
  const newNav=document.createElement('div');newNav.className='nav-tab';newNav.dataset.view='publicResearch';newNav.dataset.publicOnly='true';newNav.setAttribute('onclick',"switchView('publicResearch')");newNav.innerHTML='<span class="tab-icon">〰</span> レース研究';nav.appendChild(newNav);
  const names={home:'ホーム',publicPredict:'予想アシスト',publicResults:'予想精度・実績',publicResearch:'レース研究',horses:'全頭診断'},icons={home:'⌂',publicPredict:'◇',publicResearch:'〰',horses:'♞',publicResults:'▥'};
  for(const key of Object.keys(names)){const tab=nav.querySelector(`[data-view="${key}"]`);if(tab){tab.innerHTML=`<span class="tab-icon">${icons[key]}</span>${names[key]}`;nav.appendChild(tab);}}
  const historyTab=nav.querySelector('[data-view="publicHistory"]');if(historyTab)historyTab.style.setProperty('display','none','important');
  const oldSwitch=switchView;
  switchView=v=>{
    if(v==='publicResearch'){
      currentView=v;document.querySelectorAll('.view').forEach(el=>el.classList.toggle('active',el.id==='view-'+v));document.querySelectorAll('.nav-tab').forEach(el=>el.classList.toggle('active',el.dataset.view===v));renderResearch();updateBreadcrumb();
    }else oldSwitch(v);
    if(v==='publicHistory'){nav.querySelector('[data-view="publicHistory"]')?.classList.remove('active');nav.querySelector('[data-view="publicResults"]')?.classList.add('active');}
  };
  const oldBreadcrumb=updateBreadcrumb;
  updateBreadcrumb=()=>{oldBreadcrumb();if(currentView==='publicResearch'){const el=document.getElementById('breadcrumb');el.innerHTML='<span class="crumb" onclick="switchView(\'home\')">ホーム</span><span class="sep">/</span><span class="current">レース研究</span>';}else{const crumb=document.querySelector('#breadcrumb .current');if(crumb&&names[currentView])crumb.textContent=names[currentView];}};
  const home=document.querySelector('.home-cards');
  if(home){
    const links=[
      ['publicPredict','予想アシスト','6つの評価と条件傾向から候補を比較。'],
      ['horses','全頭診断','馬ごとの近走評価とメモを確認。','M4 20V4h13v16H4M7 8h7M7 12h5M20 6v12'],
      ['publicResearch','レース研究','展開と区間ラップを比較。','M2 16l6-8 5 6 8-10M2 20h20'],
      ['publicResults','予想精度・実績','条件別の成績と過去の予想を確認。','M4 20v-6h3v6zM11 20V4h3v16zM18 20V9h3v11z']
    ];
    const menu=document.createElement('div');
    menu.className='pa-menu';
    for(const [view,title,description,path] of links){
      const card=document.createElement('button');
      card.type='button';
      card.className=path?'pa-link':'pa-link pa-start';
      card.onclick=()=>switchView(view);
      card.innerHTML=(path
        ? '<svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"><path d="'+path+'"/></svg>'
        : '<span class="pa-week">今週のレース</span>')+
        '<strong>'+title+'</strong><span>'+description+'</span>'+
        (path?'<span class="pa-arrow" aria-hidden="true">→</span>':'<b>予想を始める　→</b>');
      if(view==='horses')card.append(document.getElementById('statHorses'));
      menu.append(card);
    }
    // Keep the admin counters mounted for updateHomeStats.
    home.before(menu);
    home.hidden=true;
  }
})();
