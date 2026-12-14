import crypto from 'node:crypto';
export const collections=['horses','raceDays','predictions','raceResults','raceReviews'];
export const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
export function decode(v){
 if('nullValue'in v)return null;
 if('mapValue'in v)return Object.fromEntries(Object.entries(v.mapValue.fields||{}).map(([k,x])=>[k,decode(x)]));
 if('arrayValue'in v)return(v.arrayValue.values||[]).map(decode);
 if('integerValue'in v)return Number(v.integerValue);
 for(const k of ['doubleValue','stringValue','timestampValue','booleanValue'])if(k in v)return v[k];
 throw Error('Unsupported Firestore value');
}
export const document=d=>({...Object.fromEntries(Object.entries(d.fields||{}).map(([k,v])=>[k,decode(v)])),_docId:d.name.split('/').at(-1)});
export const id=(name,d)=>d._docId||(name==='horses'?d.name:d.id||d.predictionId||d.raceId);
export function merge(name,base,delta,deletions=[]){
 const map=new Map(base.map(d=>[id(name,d),d]));
 for(const d of delta){const key=id(name,d);if(!key)throw Error('Missing document ID');map.set(key,d);}
 for(const d of deletions)if(d.collection===name){const old=map.get(d.id);if(old&&Date.parse(old.archiveUpdatedAt||0)<=Date.parse(d.deletedAt))map.delete(d.id);}
 return [...map.values()];
}
export function deltaQuery(name,since,cursor=null,pageSize=300){
 const q={from:[{collectionId:name}],where:{fieldFilter:{field:{fieldPath:'archiveUpdatedAt'},op:'GREATER_THAN_OR_EQUAL',value:{timestampValue:new Date(Date.parse(since)-60000).toISOString()}}},orderBy:[{field:{fieldPath:'archiveUpdatedAt'},direction:'ASCENDING'},{field:{fieldPath:'__name__'},direction:'ASCENDING'}],limit:pageSize};
 if(cursor)q.startAt={values:[cursor.fields.archiveUpdatedAt,{referenceValue:cursor.name}],before:false};
 return {structuredQuery:q};
}
// These are observed responses, not a Firestore billing or remaining-quota meter.
export function meter(){return {requests:0,returnedDocuments:0,emptyQueries:0,missingDocuments:0,byCollection:{},record(name,n,{query=false,missing=false}={}){this.requests++;this.returnedDocuments+=n;if(query&&!n)this.emptyQueries++;if(missing)this.missingDocuments++;const c=this.byCollection[name]??={requests:0,returnedDocuments:0,emptyQueries:0};c.requests++;c.returnedDocuments+=n;if(query&&!n)c.emptyQueries++;}};}
