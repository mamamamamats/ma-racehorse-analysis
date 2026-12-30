/* Explicit admin action only: read race master, create immutable prediction snapshots and explicit standard revisions. */
(() => {
 'use strict';
 if(!isEditMode)return;
 const jobs=new Map(),states=new Map();
 const keys=['overall','venue','distance','condition','form','lap'];
 function standard(p,going,engineVersion){return p.engineVersion===engineVersion&&keys.every(k=>Number(p.weights?.[k])===3)&&p.targetGoing===going&&(p.lapClass||'auto')==='auto'&&!p.surfaceFilterEnabled;}
 const revision=p=>p.method?.source==='day-bulk-standard'?Number(p.standardRevision)||0:0;
 const signature=p=>JSON.stringify(Object.fromEntries(['schemaVersion','engineVersion','scoringVersion','selectionVersion','weights','targetGoing','conditionMode','lapClass','surfaceFilterEnabled','raceId','raceRef','raceSnapshot','horses','top5','lapSelection','weightResearch'].map(k=>[k,p[k]])),(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
 async function digest(value){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(value)))].map(b=>b.toString(16).padStart(2,'0')).join('');}
 function eligible(r){const raw=String(r.grade||r.raceClass||r.class||'').toLowerCase().replace(/[\s　_-]/g,'');const normal=window.RaceLapMetrics?.grade(raw)||raw;return /^(1s|2s|3s|op|l|g[123]|jg[123]|[123]勝(?:クラス)?|オープン|リステッド)$/.test(normal);}
 window.dayStandardEligible=eligible;
 function controls(day){
  const state=states.get(day.id),busy=jobs.has(day.id);
  return `<div class="day-standard-controls" onclick="event.stopPropagation()"><button type="button" class="review-ai-btn secondary day-going-button" data-day-going-button="${aiEsc(day.id)}" onclick="event.stopPropagation();openDayGoingSettings(this.dataset.dayGoingButton)">🌦 馬場を登録・変更</button><button type="button" class="edit-btn-save" data-day-prediction-button="${aiEsc(day.id)}" onclick="event.stopPropagation();registerDayStandardPredictions(this.dataset.dayPredictionButton)" ${busy?'disabled':''}>${busy?'⏳ 登録中…':'💾 この日の標準予想を登録'}</button><button type="button" class="review-ai-btn secondary" data-day-summary="${aiEsc(day.id)}" onclick="event.stopPropagation();DailyPredictionShare.open(this.dataset.daySummary,this)">🖼 この日の本命一覧画像</button><small>新馬・未勝利を除く／重みは全項目3／馬場はレース設定（不明なら良）・芝ダート除外OFF。印・スコア等に変更があれば更新版を登録し、集計に使用します。元の予想は履歴に保持し、同じ内容は追加保存しません。出走馬・評価不足はスキップして件数表示します。</small><div role="status" aria-live="polite" data-day-prediction-status="${aiEsc(day.id)}">${aiEsc(state||'')}</div></div>`;
 }
 window.renderDayStandardControls=controls;
 function update(dayId,text){states.set(dayId,text);for(const el of document.querySelectorAll('[data-day-prediction-status]'))if(el.dataset.dayPredictionStatus===dayId)el.textContent=text;for(const el of document.querySelectorAll('[data-day-prediction-button]'))if(el.dataset.dayPredictionButton===dayId){el.disabled=jobs.has(dayId);el.textContent=jobs.has(dayId)?'⏳ 登録中…':'💾 この日の標準予想を登録';}}
 function build(day,venue,race){
  const previousWeights=aiCustomWeights,previousMode=aiConditionMode,previousFilter=aiSurfaceFilterEnabled,previousGoing=window.aiSelectedGoing,previousClass=window.aiLapClass;
  try{aiCustomWeights={overall:3,venue:3,distance:3,condition:3,form:3,lap:3};window.aiSelectedGoing=window.SharedPredictionRuntime.goingFor(race);aiConditionMode=window.SharedPredictionEngine.mode(window.aiSelectedGoing);window.aiLapClass='auto';aiSurfaceFilterEnabled=false;return aiBuildPredictionRecord(day,venue,race);}
  finally{aiCustomWeights=previousWeights;aiConditionMode=previousMode;aiSurfaceFilterEnabled=previousFilter;window.aiSelectedGoing=previousGoing;window.aiLapClass=previousClass;}
 }
 async function run(dayId){
  let saved=0,revised=0,existing=0,excluded=0,unready=0,failed=0;const errors=[];
  try{
   const local=(raceDays||[]).find(d=>d.id===dayId);if(!local)throw Error('対象日が端末にありません');
   if(!(await waitForFirebase(5000)))throw Error('Firebaseに接続できませんでした');
   const {doc,getDoc,collection,query,where,getDocs,runTransaction,serverTimestamp}=window._fbFns;
   await window.SharedPredictionRuntime.ensure();
   const remote=await getDoc(doc(window._fbDb,'raceDays',dayId));
   const day=JSON.parse(JSON.stringify(remote.exists()?remote.data():local));
   if(day.id!==dayId)throw Error('保存された開催日のIDが一致しません。データを確認してください');
   const snapshot=await getDocs(query(collection(window._fbDb,'predictions'),where('raceRef.dayId','==',dayId)));
   const old=snapshot.docs.map(d=>({...d.data(),_docId:d.id}));
   const engine=window.SharedPredictionEngine;
   const engineVersion=engine.versionForDate?.(day.date||day.id)||engine.VERSION;
   const tasks=[];const seen=new Set();
   for(const venue of day.venues||[])for(const race of venue.races||[]){const key=venue.name+'|'+race.r;if(seen.has(key))continue;seen.add(key);if(!eligible(race)){excluded++;continue;}tasks.push({venue,race});}
   for(let i=0;i<tasks.length;i++){
    const {venue,race}=tasks[i],label=venue.name+' '+race.r+'R';
    update(dayId,`${i+1}/${tasks.length}レース処理中：${label}／成功${saved}・登録済み${existing}・失敗${failed}`);
    try{
     const raceId=ensureRaceId(day,venue,race);
     const previous=old.filter(p=>standard(p,window.SharedPredictionRuntime.goingFor(race),engineVersion)&&(p.raceId===raceId||(p.raceRef?.dayId===dayId&&p.raceRef?.venue===venue.name&&Number(p.raceRef?.raceNumber)===Number(race.r)))).sort((a,b)=>revision(b)-revision(a)||String(a.createdAt||'9999').localeCompare(String(b.createdAt||'9999'))||String(a._docId).localeCompare(String(b._docId)))[0];
     if(!(race.horses||[]).length){unready++;continue;}
     const record=build(day,venue,race);if(!record.horses.some(h=>h.score!=null&&Number.isFinite(h.score))){unready++;continue;}
     const content=signature(record);if(previous&&signature(previous)===content){existing++;continue;}
     const baseId=(record.engineVersion==='shared-six-race-level-v3'?'daystd_race_level_v3_':'daystd_v2_')+encodeURIComponent(raceId)+'_'+encodeURIComponent(record.targetGoing);
     const nextRevision=previous?revision(previous)+1:0;
     const targetId=previous?baseId+'_r'+nextRevision+'_'+await digest(content):baseId;
     record.predictionId=targetId;record.method={type:'custom',source:'day-bulk-standard',version:2};record.standardRevision=nextRevision;
     if(previous){record.standardRevisionOf=previous._docId;record.standardRootId=previous.standardRootId||previous._docId;}
     await window.TicketAdvisorUI?.attach?.(record);
     record.createdAtServer=serverTimestamp();
     const created=await runTransaction(window._fbDb,async tx=>{const target=doc(window._fbDb,'predictions',targetId),snap=await tx.get(target);if(snap.exists())return false;tx.set(target,record);return true;});
     if(created){if(previous)revised++;else saved++;}else existing++;
    }catch(e){failed++;errors.push(label+'：'+(e.code||e.message));}
    await new Promise(r=>setTimeout(r,0));
   }
   if(saved||revised){analysisPredictionCache=[];analysisAllHistoryLoaded=false;analysisHistoryCursor=null;analysisHistoryHasMore=false;analysisRaceDataRefreshed=false;}
   return `完了：新規登録 ${saved}件／更新登録 ${revised}件／登録済み ${existing}件／対象外・クラス不明 ${excluded}件／出走馬・評価不足 ${unready}件／失敗 ${failed}件。${errors.length?'\n失敗分は同じボタンで再試行できます。\n'+errors.join('\n'):''}`;
  }catch(e){return '⚠ 登録できませんでした：'+(e.code||e.message)+'。通信・権限を確認して再試行してください。';}
 }
 window.registerDayStandardPredictions=dayId=>{
  if(jobs.has(dayId))return jobs.get(dayId);
  // Defer work until the lock is visible, including synchronous validation errors.
  const job=Promise.resolve().then(()=>run(dayId)).then(message=>{jobs.delete(dayId);update(dayId,message);return message;},error=>{jobs.delete(dayId);update(dayId,'⚠ '+error.message);});
  jobs.set(dayId,job);update(dayId,'登録の準備中…');return job;
 };
 const oldWeek=renderWeek;
 renderWeek=()=>{oldWeek();const root=document.getElementById('weekContent');if(!root||selectedDate)return;const dates=getThisWeekDates(),days=(raceDays||[]).filter(d=>dates.includes(d.date)).sort((a,b)=>dateToNum(a.date)-dateToNum(b.date));const cards=root.querySelectorAll('.history-card');days.forEach((day,i)=>cards[i]?.insertAdjacentHTML('beforeend',controls(day)));};
 const oldContent=renderWeekContent;
 renderWeekContent=day=>{oldContent(day);const header=document.querySelector('#weekContent .fade-in > div > div');if(header){header.classList.add('day-standard-header');header.insertAdjacentHTML('beforeend',controls(day));}};
})();
