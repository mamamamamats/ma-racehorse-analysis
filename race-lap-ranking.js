/* Retrospective rankings from the complete race laps in whole-race reviews. */
(function(root,factory){
  if(typeof module==='object'&&module.exports) module.exports=factory(require('./pace-model.js'));
  else root.RaceLapRanking=factory(root.PaceModel);
})(globalThis,pace=>{
  'use strict';
  const metrics=['total','front','back','load'];
  const goingOrder=['良','稍重','重','不良'];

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
    if(percent<=10)return 'S';
    if(percent<=20)return 'A';
    if(percent>=95)return 'D';
    if(percent>=80)return 'C';
    return '';
  }

  function build(records,{refOf=record=>record.raceRef||{}}={}){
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
        total:Number((front+back).toFixed(6)),front,back,interpolated:split.interpolated,ranks:{}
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

  return {build,identity,loadGrade,metrics};
});
