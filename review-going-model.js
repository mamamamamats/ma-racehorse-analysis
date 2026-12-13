/* Reconcile an explicit race-condition header without interpreting narrative or rewriting prose. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.ReviewGoingModel=api;})(globalThis,()=>{
 'use strict';
 function headerGoing(text){
  const head=String(text||'').normalize('NFKC').trim().split(/[。\n\r]/)[0];
  const prefix=/^(?:(?:札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)\s*)?(?:芝|ダート|ダ|障害|障)\s*\d{3,4}\s*m?\s*[・、,／/:：-]*\s*/;
  const field=/^馬場(?:状態)?\s*[:：]\s*/;
  const rest=head.replace(prefix,'').replace(field,'');if(rest===head)return null;
  const values=[...rest.matchAll(/(?:^|[\s・、,／/:：-])(不良|稍重|重|良)(?=$|[\s・、,／/）)])/g)].map(m=>m[1]);
  return new Set(values).size===1?values[0]:null;
 }
 function normalize(record){
  if(!record||typeof record!=='object')return record;
  const going=headerGoing(record.review);if(!going)return record;
  const ref=record.raceRef||{},other=ref.otherConditions;
  const course=String(record.review||'').normalize('NFKC').trim().match(/^(?:(札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)\s*)?(芝|ダート|ダ|障害|障)\s*(\d{3,4})/);
  if(course){const surface=v=>/ダ/.test(v||'')?'ダート':/芝/.test(v||'')?'芝':/障/.test(v||'')?'障害':'';const distance=Number(ref.distance)||Number(String(ref.track||'').match(/(?:芝|ダ(?:ート)?|障(?:害)?)\s*(\d{3,4})/)?.[1]);const knownSurface=surface(ref.surface)||surface(ref.track);if(course[1]&&ref.venue&&course[1]!==ref.venue||knownSurface&&surface(course[2])!==knownSurface||distance&&Number(course[3])!==distance)return record;}

  const track=t=>String(t||'').replace(/(?:不良|稍重|重|良)\s*$/,'').trim()+going;
  if(ref.trackCondition===going&&(!ref.track||ref.track===track(ref.track))&&(!other||other.trackCondition===going&&(!other.track||other.track===track(other.track))))return record;
  return {...record,raceRef:{...ref,trackCondition:going,...(ref.track?{track:track(ref.track)}:{}),...(other?{otherConditions:{...other,trackCondition:going,...(other.track?{track:track(other.track)}:{})}}:{})}};
 }
 return {headerGoing,normalize};
});
