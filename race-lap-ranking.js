/* Retrospective rankings from the complete race laps in whole-race reviews. */
(function(root,factory){
  if(typeof module==='object'&&module.exports) module.exports=factory(require('./pace-model.js'));
  else root.RaceLapRanking=factory(root.PaceModel);
})(globalThis,pace=>{
  'use strict';
  const metrics=['total','front','back','load'];
  const goingOrder=['良','稍重','重','不良'];
  const LEVEL_POINTS=Object.freeze({S:6,A:4,B:3,C:0,D:0});
  const REVIEW_COEFFICIENT=Object.freeze({S:1,A:0.8,B:0.6,C:0.4,D:0,good:0.8,mid:0.6,bad:0.4});
  const BONUS_WEIGHT=0.75;

  function condition(ref){
    const track=String(ref.track||'');
    if(/障害/.test(track)||ref.surface==='障害')return null;
    const venue=String(ref.venue||'').trim();
    const surface=ref.surface==='ダ'?'ダート':ref.surface||(/ダート|ダ\s*\d/.test(track)?'ダート':/芝/.test(track)?'芝':'');
    const distance=Number(ref.distance||track.match(/(?:芝|ダート|ダ)\s*(\d{3,4})/)?.[1]);
    const trackCondition=String(ref.trackCondition||track.match(/不良|稍重|重|良/)?.[0]||'').trim();
    if(!venue||!['芝','ダート'].includes(surface)||!Number.isInteger(distance)||distance<1000||!goingOrder.includes(trackCondition))return null;
    return {venue,surface,distance,trackCondition};
  }

  function rank(rows,metric,value){
    const sorted=rows.slice().sort((a,b)=>value(a)-value(b));
    for(let start=0;start<sorted.length;){
      let end=start+1;
      while(end<sorted.length&&value(sorted[start])===value(sorted[end]))end++;
      // Shared placing for ties, with the tied block's midpoint as its percentile.
      const percent=sorted.length>1?50*(start+end)/sorted.length:null;
      for(let i=start;i<end;i++)sorted[i].ranks[metric]={place:start+1,percent};
      start=end;
    }
  }

  function identity(record,ref=record.raceRef||{}){
    const venue=String(ref.venue||'').trim();
    const date=pace.dateKey(ref.date),number=Number(ref.raceNumber||ref.r);
    return date&&venue&&Number.isInteger(number)&&number>0
      ? JSON.stringify([date,venue,number])
      : record.raceId||record._docId;
  }

  function loadGrade(percent){
    if(!Number.isFinite(percent)||percent<0||percent>100)return '';
    if(percent<=7.5)return 'S';
    if(percent<=15)return 'A';
    if(percent<70)return 'B';
    if(percent<95)return 'C';
    return 'D';
  }

  function build(records,{refOf=record=>record.raceRef||{},includeLaps=false}={}){
    const unique=new Map(),groups=new Map();
    for(const record of records){
      const ref=refOf(record);
      const docId=record.raceId||record._docId;
      const id=identity(record,ref);
      if(!id)continue;
      const stamp=String(record.updatedAt||'');
      const previous=unique.get(id);
      if(!previous||stamp>previous.stamp||(stamp===previous.stamp&&docId>previous.docId)){
        unique.set(id,{id,docId,stamp,record,ref});
      }
    }
    for(const {id,record,ref} of unique.values()){
      const course=condition(ref);
      if(!course)continue;
      const parsed=pace.parse({...record,raceRef:{...ref,distance:course.distance}});
      const split=pace.halves(parsed);
      if(!split)continue;
      const key=JSON.stringify(Object.values(course));
      if(!groups.has(key))groups.set(key,{key,condition:course,rows:[]});
      const front=split.frontTime,back=split.backTime;
      groups.get(key).rows.push({
        id,date:pace.dateKey(ref.date),number:Number(ref.raceNumber||ref.r),name:ref.raceName||ref.name||'',
        total:Number((front+back).toFixed(6)),front,back,interpolated:split.interpolated,ranks:{},
        ...(includeLaps?{laps:parsed.laps,segments:parsed.segments}:{})
      });
    }
    for(const {rows} of groups.values()){
      for(const metric of ['total','front','back'])rank(rows,metric,row=>row[metric]);
      // Percentiles share a denominator in each group. Using their integer
      // numerators for the average preserves exact ties between rank sums.
      for(const row of rows){
        const {front,back}=row.ranks;
        row.load=rows.length>1?(front.percent+back.percent)/2:null;
      }
      rank(rows,'load',row=>Math.round((row.load||0)*4*rows.length/100));
    }
    return [...groups.values()].sort((a,b)=>b.rows.length-a.rows.length||a.key.localeCompare(b.key,'ja'));
  }

  function loadIndex(records,{timings}={}){
    const index=new Map();
    for(const {rows} of build(records,{includeLaps:!!timings})){
      for(const row of rows){
        if(rows.length>=5)index.set(row.id,row.ranks.load.percent);
        timings?.set(row.id,{total:row.total,laps:row.laps,segments:row.segments,rank:row.ranks.total,front:row.front,back:row.back,frontRank:row.ranks.front,backRank:row.ranks.back,loadRank:row.ranks.load,count:rows.length});
      }
    }
    return index;
  }

  function horseLevel(horse,resolve,loads,{includeRuns=false}={}){
    const scores=new Map(),conflicts=new Set();
    for(const run of horse?.races||[]){
      const coefficient=Object.hasOwn(REVIEW_COEFFICIENT,run.eval)?REVIEW_COEFFICIENT[run.eval]:null;
      if(coefficient===null&&run.eval!=='F')continue;
      const record=resolve(run);
      if(!record)continue;
      const id=identity(record);
      const grade=loadGrade(loads.get(id));
      if(!grade)continue;
      const points=coefficient===null?null:LEVEL_POINTS[grade]*coefficient;
      if(scores.has(id)&&scores.get(id).coefficient!==coefficient)conflicts.add(id);
      else scores.set(id,{points,coefficient});
    }
    const valid=[...scores].filter(([id,score])=>score.points!==null&&!conflicts.has(id));
    const count=valid.length;
    const points=count?valid.reduce((sum,[,value])=>sum+value.points,0)/count:null;
    return {points,count,bonus:points===null?0:points*BONUS_WEIGHT,...(includeRuns?{runs:valid.map(([id,value])=>({id,points:value.points}))}:{})};
  }

  return {build,identity,loadGrade,loadIndex,horseLevel,metrics,LEVEL_POINTS,BONUS_WEIGHT};
});
