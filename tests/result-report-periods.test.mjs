import test from 'node:test';import assert from 'node:assert/strict';import vm from 'node:vm';import{readFileSync}from'node:fs';
import M from '../weekly-review-model.js';import BM from '../betting-results-model.js';import V from '../weekly-report-visuals.js';import P from '../weekly-publication-model.js';
const source=readFileSync(new URL('../race-review-tools.js',import.meta.url),'utf8');
function fixture(){
 const dates=['2025/12/31','2026/1/3','2026/1/4','2026/2/1'];const days=dates.map((date,i)=>({date,id:'d'+i,venues:[{name:'東京',races:[{r:1,name:'R',raceId:'r'+i,track:'芝1600',horses:[{num:1,name:'H'}]}]}]}));
 const predictions=days.map((d,i)=>({_docId:'p'+i,raceId:'r'+i,raceRef:{dayId:d.id},engineVersion:'shared-six-v2',weights:{overall:3,venue:3,distance:3,condition:3,form:3,lap:3},targetGoing:'良',lapClass:'auto',horses:[{num:1,name:'H',rank:1,mark:'◎'}]}));
 const results=days.map((d,i)=>({dayId:d.id,raceId:'r'+i,result:{horses:[{num:1,finish:1}],payouts:{types:{win:{confirmed:true,payouts:[{numbers:[1],yen:200+i*100}]}}}}}));const root={innerHTML:''},reads=[];
 const e={console,Map,Set,Promise,Date,Intl,isEditMode:true,currentView:'week',selectedDate:null,raceDays:days,escHtml:String,horseRaceRefreshEventBadges(){},renderWeek(){},renderWeekContent(){},getThisWeekDates:()=>['2026/1/3','2026/1/4'],dateToNum:d=>Number(P.day(d).replaceAll('-','')),ensureRaceId:(d,v,r)=>r.raceId,waitForFirebase:async()=>true,showToast(){},document:{getElementById:id=>id==='weeklySavedResults'?root:null,querySelectorAll:()=>[]}};
 e.window=e;Object.assign(e,{WeeklyReviewModel:M,RaceBettingModel:BM,WeeklyReportVisuals:V,WeeklyPublicationModel:P,SharedPredictionRuntime:{goingFor:()=> '良'},DataArchive:{invalidate(){},read:async(name,opts)=>{reads.push({name,...opts});return name==='predictions'?predictions:results;}}});vm.runInNewContext(source,e);return{e,root,reads};
}
const flush=async()=>{for(let i=0;i<10;i++)await new Promise(r=>setImmediate(r));};
test('week, calendar month and all time report identical saved payouts without duplicate reads',async()=>{
 const {e,root,reads}=fixture();e.refreshWeeklyPredictionResults();await flush();let card=e.RaceReviewUI.reportData();assert.equal(card.summary.total,2);assert.equal(card.scope,'week');assert.match(root.innerHTML,/集計期間/);
 e.setWeeklyResultPeriod('month');await flush();e.setWeeklyResultMonth('2026-01');await flush();card=e.RaceReviewUI.reportData();assert.equal(card.summary.total,2);assert.equal(card.dateLabel,'2026-01');assert.match(root.innerHTML,/対象月/);assert.doesNotMatch(root.innerHTML,/onclick="publishWeeklyResultCard/);
 e.setWeeklyResultPeriod('all');await flush();card=e.RaceReviewUI.reportData();assert.equal(card.summary.total,4);assert.equal(card.scope,'all');assert.match(root.innerHTML,/全期間の予想結果/);assert.equal(card.boxes.find(x=>x.type==='win')?.payout,1400);assert.match(V.svgReport(card),/ALL TIME RESULTS/);
 const count=reads.length;e.setWeeklyResultPeriod('month');await flush();e.setWeeklyResultMonth('2025-12');await flush();assert.equal(e.RaceReviewUI.reportData().summary.total,1);assert.equal(reads.length,count);assert.match(V.svgReport(e.RaceReviewUI.reportData()),/MONTHLY RESULTS/);
});
test('period change while loading cannot show results from the previous scope',async()=>{const {e}=fixture();e.refreshWeeklyPredictionResults();e.setWeeklyResultPeriod('all');await flush();assert.equal(e.RaceReviewUI.reportData().scope,'all');assert.equal(e.RaceReviewUI.reportData().summary.total,4);});
