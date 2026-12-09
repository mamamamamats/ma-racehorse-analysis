/* Shared data loading and adapters. No automatic writes. */
(() => {
 'use strict';
 const E=window.SharedPredictionEngine,LM=window.RaceLapMetrics,L=window.HorseReviewLink,R=window.RaceLapRanking;
 let loadSource=null;const loadByDate=new Map();
 let reviews=null,loading=null,lastResult=null;window.addEventListener('prediction-data-changed',event=>{if(event.detail?.collection==='raceReviews'){reviews=null;loadSource=null;loadByDate.clear();}});
 async function ensure({publicOnly=false}={}){if(reviews)return reviews;if(publicOnly){if(!window.DataArchive?.publicBaseline)throw Error('公開JSONを利用できません');reviews=await window.DataArchive.publicBaseline('raceReviews');return reviews;}if(loading)return loading;loading=(async()=>{if(window.DataArchive){reviews=await window.DataArchive.read('raceReviews');return reviews;}if(!(await waitForFirebase(5000)))throw Error('共通採点用のラップデータを読み込めませんでした');const {collection,query,orderBy,limit,startAfter,getDocs}=window._fbFns;const all=[];let cursor=null;while(true){const cs=[orderBy('__name__'),limit(100)];if(cursor)cs.push(startAfter(cursor));const snap=await getDocs(query(collection(window._fbDb,'raceReviews'),...cs));all.push(...snap.docs.map(d=>({...d.data(),_docId:d.id})));if(snap.docs.length<100)break;cursor=snap.docs.at(-1);}reviews=all;return all;})();try{return await loading;}finally{loading=null;}}
 function context(day,venue,race,going,lapClass='auto'){return {date:E.dateKey(day.date||day.id),venue:venue.name,surface:aiExtractSurface(race.track),distance:Number(aiExtractDistance(race.track))||0,grade:race.grade||race.raceClass||race.class||'',going,lapClass};}
 function calculate(day,venue,race,{weights,going,surfaceFilter=false,lapClass='auto',engineVersion,reviewRecords,includeHorseHistory=false}={}){
  const sourceReviews=reviewRecords??reviews;
  if(!sourceReviews)throw Error('共通採点データを読み込み中です。完了後に再試行してください');
  const scoringContext=context(day,venue,race,going,lapClass);
  const pastReviews=scoringContext.date?sourceReviews.filter(r=>{
    const date=E.dateKey(r.raceRef?.date);return date&&date<scoringContext.date;
  }):[];
  const linkIndex=L.index(pastReviews,{days:raceDays});
  let raceLevel,loads;
  const scoringRuns=new Map();
  const activeVersion=[E.VERSION,E.LEGACY_VERSION].includes(engineVersion)?engineVersion:E.versionForDate(scoringContext.date);
  if(activeVersion===E.VERSION||includeHorseHistory){
    if(loadSource!==sourceReviews){loadSource=sourceReviews;loadByDate.clear();}
    if(!loadByDate.has(scoringContext.date)){
      if(loadByDate.size>=12)loadByDate.delete(loadByDate.keys().next().value);
      loadByDate.set(scoringContext.date,R.loadIndex(pastReviews));
    }
    loads=loadByDate.get(scoringContext.date);
    if(activeVersion===E.VERSION)raceLevel=horse=>{
      const result=R.horseLevel(horse,run=>L.resolve(run,linkIndex,{horseName:horse.name}).record,loads,{includeRuns:includeHorseHistory});
      if(includeHorseHistory)scoringRuns.set(horse.name,result.runs);
      return result;
    };
  }
  lastResult=E.calculate({horses,raceLevel,days:raceDays,entries:race.horses||[],reviews:sourceReviews,context:scoringContext,weights,surfaceFilter},{LM,evalScore:aiEvalScore,trackStats:aiTrackStats,conditionStats:aiConditionStats,formAvg:aptAvg,extractSurface:aiExtractSurface});const meta=window.RunningStyleModel.metadata(raceDays,sourceReviews),byName=new Map(horses.map(h=>[h.name,h])),targetRaceId=ensureRaceId(day,venue,race);for(const row of lastResult.rows)row.runningStyle=window.RunningStyleModel.profile(byName.get(row.name),{meta,before:lastResult.context.date,targetRaceId});
  const pattern=r=>LM.recordPattern(r,E.parseLap),evidence=[];
  for(const row of lastResult.rows){
    const history=new Map();
    for(const run of byName.get(row.name)?.races||[]){
      const record=L.resolve(run,linkIndex,{horseName:row.name}).record;
      if(includeHorseHistory){
        const date=E.dateKey(record?.raceRef?.date)||L.runDate(run);
        if(date&&date<scoringContext.date){
          const name=record?.raceRef?.raceName||record?.raceRef?.name||run.name||'レース名未登録';
          const id=record?R.identity(record):JSON.stringify([date,name,run.track]);
          const percent=record?loads?.get(id):undefined;
          const ref=record?.raceRef;
          const course=L.course(run);
          const distance=Number(ref?.distance)||course.distance;
          const going=ref?.trackCondition||String(run.track||'').match(/不良|稍重|重|良/)?.[0];
          const conditions=[ref?.venue||course.venue,ref?.surface||course.surface,distance?distance+'m':'',going].filter(Boolean).join('・')||run.track;
          if(!history.has(id))history.set(id,{date,name,conditions,evaluation:run.eval,comment:run.comment,level:R.loadGrade(percent),percent});
          else if(history.get(id).evaluation!==run.eval)history.get(id).evaluation=null;
        }
      }
      if(!record||record.raceRef?.surface!==lastResult.context.surface)continue;
      const value=aiEvalScore(run.eval);
      if(value==null||!Number.isFinite(value))continue;
      evidence.push({num:row.num,raceId:record.raceId||record._docId,pattern:pattern(record),value,date:record.raceRef.date,raceName:record.raceRef.raceName||record.raceRef.name||run.name,eval:run.eval});
    }
    if(includeHorseHistory){
      const runs=[...history.values()];
      row.recentReviews=runs.slice().sort((a,b)=>b.date.localeCompare(a.date)).slice(0,3);
      row.raceLevelHighlights=(scoringRuns.get(row.name)||[]).filter(run=>run.points>0)
        .map(({id,points})=>({...history.get(id),points}))
        .sort((a,b)=>b.points-a.points||a.percent-b.percent||b.date.localeCompare(a.date)).slice(0,3);
      const comparable=runs.filter(run=>Number.isFinite(run.percent)&&['S','A','B','C','D','good','mid','bad'].includes(run.evaluation));
      row.raceLevelSummary=comparable.length?{
        count:comparable.length,
        percent:comparable.reduce((sum,run)=>sum+run.percent,0)/comparable.length,
        review:comparable.reduce((sum,run)=>sum+aiEvalScore(run.evaluation),0)/comparable.length
      }:null;
    }
  }
  lastResult.selection=window.PacePredictionModel.select({result:lastResult,evidence,cohort:lastResult.basis.rows.map(r=>({raceId:r.raceId||r._docId,pattern:pattern(r)}))});
  return lastResult;
 }
 const goingFor=race=>race.trackCondition||(/不良|稍重|重|良/.test(race.track||'')?aiGetTrackCondition(race.track):'良');
 window.SharedPredictionRuntime={ensure,calculate,goingFor,get reviews(){return reviews;},get lastResult(){return lastResult;},version:E.VERSION};
 aiCustomWeights.lap=3;
 window.aiLapClass='auto';window.aiSelectedGoing='良';
 aiBuildRaceData=(day,venue,race)=>calculate(day,venue,race,{weights:aiCustomWeights,going:E.mode(window.aiSelectedGoing)===aiConditionMode?window.aiSelectedGoing:aiConditionMode==='yielding'?'稍重':aiConditionMode==='heavy'?'重':'良',surfaceFilter:aiSurfaceFilterEnabled,lapClass:window.aiLapClass}).ranked;
 const oldFactor=aiPredictionFactorSnapshot;
 aiPredictionFactorSnapshot=c=>({...oldFactor(c),lap:c.factors?.lap??null});
 const oldRecord=aiBuildPredictionRecord;
 aiBuildPredictionRecord=(day,venue,race)=>{const record=oldRecord(day,venue,race);record.engineVersion=lastResult.engineVersion;record.weights={...lastResult.weights};record.conditionMode=E.mode(lastResult.context.going);record.lapClass=lastResult.context.lapClass;record.targetGoing=lastResult.context.going;record.lapBasis={choice:lastResult.basis.choice,profile:lastResult.basis.profile,referenceRaceIds:lastResult.basis.rows.map(r=>r.raceId||r._docId)};record.inputFingerprint=lastResult.fingerprint;if(window.WeightResearchModel)record.weightResearch=window.WeightResearchModel.capture(lastResult);record.horses=record.horses.map(h=>{const row=lastResult.rows.find(x=>String(x.num)===String(h.num));return {...h,baseScore:row?.baseScore??null,bonusScore:row?.bonusScore??0,raceLevelPoint:row?.raceLevelPoint??null,raceLevelCount:row?.raceLevelCount??0,raceLevelBonus:row?.raceLevelBonus??0,runningStyle:window.RunningStyleModel.compact(row?.runningStyle)}});record.selectionVersion=lastResult.selection.version;record.lapSelection=lastResult.selection;
  const pickByNum=new Map(lastResult.selection.picks.map(p=>[String(p.num),p]));
  record.horses=record.horses.map(h=>{const pick=pickByNum.get(String(h.num));const rest=lastResult.ranked.filter(r=>!pickByNum.has(String(r.num)));return {...h,scoreRank:h.rank,rank:h.score==null?null:(pick?.rank||lastResult.selection.picks.length+rest.findIndex(r=>String(r.num)===String(h.num))+1),mark:pick?.mark||'',selected:!!pick,selectionReason:pick?.reason||'',selectionScore:pick?.selectionScore??h.score};});
  record.top5=lastResult.selection.picks.map(p=>({num:p.num,name:p.name,rank:p.rank,mark:p.mark,score:p.originalScore,selectionScore:p.selectionScore,reason:p.reason}));return record;};
 const oldOpen=openAIPredictor;
 openAIPredictor=async(dayId,venueName,rNum)=>{try{await ensure();const d=raceDays.find(d=>d.id===dayId),r=d?.venues?.find(v=>v.name===venueName)?.races?.find(r=>Number(r.r)===Number(rNum));if(r){window.aiSelectedGoing=goingFor(r);aiConditionMode=E.mode(window.aiSelectedGoing);}window.aiLapClass='auto';oldOpen(dayId,venueName,rNum);}catch(e){showToast('⚠ '+e.message,true)}};
 const oldSave=saveCurrentPrediction;
 saveCurrentPrediction=async()=>{try{await ensure();await oldSave();}catch(e){showToast('⚠ '+e.message,true)}};
 const previousModeSetter=aiSetConditionMode;aiSetConditionMode=mode=>{window.aiSelectedGoing=mode==='good'?'良':mode==='yielding'?'稍重':window.aiSelectedGoing==='不良'?'不良':'重';previousModeSetter(mode)};
 aiMakePrediction=(day,venue,race)=>{aiBuildRaceData(day,venue,race);return aiWeightPanel()+window.renderPacePrediction(lastResult.selection,{...lastResult.context,date:day.date,venue:venue.name,raceNumber:race.r,raceName:race.name,profile:lastResult.basis.profile,weights:{...lastResult.weights},scoreRows:lastResult.ranked.map(h=>({num:h.num,baseScore:h.baseScore,bonusScore:h.bonusScore,raceLevelBonus:lastResult.engineVersion===E.VERSION?h.raceLevelBonus:undefined,score:h.score})),lapClass:lastResult.basis.choice,settingsLabel:Object.values(lastResult.weights).every(w=>w===3)&&!aiSurfaceFilterEnabled&&(window.aiLapClass||'auto')==='auto'?'標準設定':'カスタム設定'})+`<details class="ai-predict-note"><summary>スコアランキング（印とは別）</summary>${lastResult.ranked.map((h,i)=>`${i+1}位 ${aiEsc(h.name)}：${h.score==null?'未評価':h.score.toFixed(2)}点`).join('<br>')}</details>`+reviewAITrendContextHTML(day,venue,race);};
 window.resetSharedPredictionDefaults=()=>{aiCustomWeights=Object.fromEntries(E.KEYS.map(k=>[k,3]));window.aiSelectedGoing=goingFor(aiPredictionContext?.[2]||{});aiConditionMode=E.mode(window.aiSelectedGoing);aiSurfaceFilterEnabled=false;window.aiLapClass='auto';aiRenderPredictionBody();};
 const oldPanel=aiWeightPanel;
 aiWeightPanel=()=>oldPanel()+`<div class="ai-style-panel"><button type="button" class="ai-style-btn" onclick="resetSharedPredictionDefaults()">一般モードの初期設定に合わせる</button><label>ラップ適性の重み（0〜6）：<b id="aiLapWeight">${aiCustomWeights.lap??3}</b><input aria-label="編集のラップ適性の重み" type="range" min="0" max="6" value="${aiCustomWeights.lap??3}" oninput="aiSetCustomWeight('lap',this.value)"></label><label>採点する馬場<select aria-label="編集の採点馬場" onchange="window.aiSelectedGoing=this.value;aiConditionMode=window.SharedPredictionEngine.mode(this.value);aiRenderPredictionBody()">${['良','稍重','重','不良'].map(g=>`<option ${g===window.aiSelectedGoing?'selected':''}>${g}</option>`).join('')}</select></label><label>ラップ比較クラス<select aria-label="編集のラップ比較クラス" onchange="window.aiLapClass=this.value;aiRenderPredictionBody()">${LM.classOptions.map(([k,l])=>`<option value="${k}" ${window.aiLapClass===k?'selected':''}>${aiEsc(l)}</option>`).join('')}</select></label><small>表示・個別登録・日付一括登録は共通6項目エンジン。データ・設定が同じ場合に点数・順位が一致します。</small></div>`;
})();
