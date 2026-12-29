#!/usr/bin/env python3
"""Rebuild derived ticket statistics from current public archives. No network or DB."""
import argparse,collections,datetime,gzip,hashlib,itertools,json,math,os,pathlib,re,subprocess,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
SINGLE=[('score_rank_gap','スコア帯・順位・首位差',['score','rank','behind']),('score_gap','スコア帯・首位差',['score','behind']),('score_rank','スコア帯・順位',['score','rank']),('score','スコア帯',['score']),('score_wide','広めのスコア帯',['scoreWide']),('rank_gap','順位・首位差',['rank','behind']),('rank','順位',['rank'])]
PAIR=[('rank_score_gap','両馬の順位・低い側のスコア帯・両馬の点差',['ranks','weakScore','between']),('rank_score','両馬の順位・低い側のスコア帯',['ranks','weakScore']),('rank_leadgap','両馬の順位・首位と次点の差',['ranks','leadgap']),('ranks','両馬の順位',['ranks']),('scores_gap','低い側のスコア帯・両馬の点差',['weakScore','between']),('scores','両馬のスコア帯',['strongScore','weakScore'])]
MIN_N,MIN_R,MIN_H=30,20,3

def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n')
def atomic_bytes(p,data):
 temp=p.with_suffix(p.suffix+'.tmp');temp.write_bytes(data);os.replace(temp,p)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def date(v):
 m=re.search(r'(20\d{2})\D*(\d{1,2})\D*(\d{1,2})',str(v or ''));return m[1]+m[2].zfill(2)+m[3].zfill(2) if m else ''
def numeric(v):return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
def scorebin(s,width=1):return str(math.floor(s/width)*width)
def rankbin(r):return str(r) if r<=3 else '4-5' if r<=5 else '6+'
def gapbin(g):return '0' if abs(g)<1e-8 else '<0.5' if g<.5 else '<1' if g<1 else '<2' if g<2 else '2+'
def features(score,rank,behind):return dict(score=scorebin(score),scoreWide=scorebin(score,2),rank=rankbin(rank),behind=gapbin(behind))
def standard(p):return all(p.get('weights',{}).get(k)==3 for k in ['overall','venue','distance','condition','form','lap']) and not p.get('surfaceFilterEnabled') and p.get('lapClass','auto')=='auto'
def wilson(k,n):
 z=1.959963984540054;a=1+z*z/n;c=(k/n+z*z/(2*n))/a;h=z*math.sqrt(k/n*(1-k/n)/n+z*z/(4*n*n))/a;return [max(0,c-h),min(1,c+h)]
def collect(root):
 manifest_path=root/'prediction-data/manifest.json';manifest=json.loads(manifest_path.read_text());sets=collections.defaultdict(list);sources=[{'path':str(manifest_path.relative_to(root)),'sha256':sha(manifest_path)}]
 for f in manifest['files']:
  if f['collection'] not in ['predictions','raceResults','raceDays']:continue
  p=root/'prediction-data'/f['path'];assert sha(p)==f['sha256'],'Public input hash mismatch: '+str(p)
  sources.append({'path':str(p.relative_to(root)),'sha256':sha(p)});sets[f['collection']]+=json.loads(p.read_text())['documents']
 days={d.get('id',d.get('_docId')):d for d in sets['raceDays']};zip_path=root/'keiba-data.json.zip'
 if zip_path.exists():
  with zipfile.ZipFile(zip_path) as z:master=json.loads(z.read(z.namelist()[0]))
  sources.append({'path':'keiba-data.json.zip','sha256':sha(zip_path)})
  for d in master.get('raceDays',[]):
   if d.get('id') not in days or master.get('exportedAt','')>=manifest.get('exportedAt',''):days[d['id']]=d
 cards={};conflicts=set()
 for d in days.values():
  for v in d.get('venues',[]):
   for r in v.get('races',[]):
    rid=r.get('raceId')
    if not rid:continue
    c=dict(r,date=date(d.get('date')),venue=v['name'])
    if rid in cards and cards[rid]!=c:conflicts.add(rid)
    else:cards[rid]=c
 results={}
 for r in sets['raceResults']:
  rid=r.get('raceId',r.get('_docId'));old=results.get(rid)
  if not old or str(r.get('updatedAt',''))>str(old.get('updatedAt','')):results[rid]=r
 groups=collections.defaultdict(list);held=[]
 for p in sets['predictions']:
  rid=p.get('raceId');ref=p.get('raceRef',{});snap=p.get('raceSnapshot',{})
  if not rid:
   candidates=[rid for rid,c in cards.items() if c['date']==date(snap.get('date',ref.get('date'))) and c['venue']==ref.get('venue',snap.get('venue')) and c.get('r')==ref.get('raceNumber',ref.get('r',snap.get('raceNumber'))) and all(any(e.get('num')==h.get('num') and e.get('name')==h.get('name') for e in c.get('horses',[])) for h in p.get('horses',[]))]
   if len(candidates)!=1:held.append({'prediction':p.get('_docId'),'reason':'ambiguous race identity'});continue
   rid=candidates[0]
  groups[rid].append(p)
 records=[];canonical=[]
 for rid,ps in sorted(groups.items()):
  card=cards.get(rid)
  if not card or rid in conflicts:held.append({'raceId':rid,'reason':'missing/conflicting card'});continue
  going=card.get('trackCondition') or next(iter(re.findall('不良|稍重|重|良',card.get('track',''))),'良')
  matching=[p for p in ps if (p.get('targetGoing') or p.get('raceSnapshot',{}).get('trackCondition') or p.get('raceRef',{}).get('trackCondition') or '良')==going]
  candidates=matching or ps;candidates.sort(key=lambda p:(not standard(p),-int(p.get('standardRevision',0) or 0),str(p.get('createdAt','')),str(p.get('_docId',''))));p=candidates[0];canonical.append({'raceId':rid,'predictionId':p.get('_docId'),'date':card['date']})
  if not standard(p):held.append({'raceId':rid,'reason':'nonstandard scoring configuration'});continue
  result=results.get(rid,{}).get('result',{});actual=result.get('horses',[]);entry={h.get('num'):h for h in card.get('horses',[])};rm={h.get('num'):h for h in actual}
  if not actual or len(actual)!=len(entry) or len(rm)!=len(entry) or set(rm)!=set(entry):held.append({'raceId':rid,'reason':'missing/incomplete result'});continue
  if date(p.get('raceRef',{}).get('date') or p.get('raceSnapshot',{}).get('date'))!=card['date'] or (p.get('raceRef',{}).get('venue') or p.get('raceSnapshot',{}).get('venue'))!=card['venue'] or any(entry.get(h.get('num'),{}).get('name')!=h.get('name') for h in p.get('horses',[])):held.append({'raceId':rid,'reason':'snapshot identity mismatch'});continue
  hs=p.get('horses',[])
  if len({h.get('num') for h in hs})!=len(hs):held.append({'raceId':rid,'reason':'duplicate horse number'});continue
  active=[a for a in actual if a.get('status') not in ['取消','除外']]
  if any(not (numeric(a.get('finish')) and a['finish']>=1) and a.get('status')!='中止' for a in active):held.append({'raceId':rid,'reason':'unresolved finishing order'});continue
  scores=[]
  for h in hs:
   a=rm.get(h.get('num'),{})
   if not numeric(h.get('score')) or a.get('status') in ['取消','除外']:continue
   scores.append({'num':h['num'],'name':h.get('name',''),'score':h['score'],'finish':a.get('finish') if a.get('status')!='中止' else 99})
  if not scores:continue
  scores.sort(key=lambda h:(-h['score'],h['num']));scored_by_num={h['num']:h['score'] for h in scores};runners=[{'num':a['num'],'name':entry[a['num']].get('name',''),'score':scored_by_num.get(a['num']),'finish':a.get('finish') if a.get('status')!='中止' else 99} for a in active];engine=p.get('engineVersion','legacy');records.append({'raceId':rid,'predictionId':p.get('_docId'),'date':card['date'],'engine':engine,'fieldSize':len(active),'horses':scores,'runners':runners,'payouts':result.get('payouts'),'createdAt':p.get('createdAt'),'duplicatesRemoved':len(ps)-1})
 return records,{'exportedAt':manifest.get('exportedAt'),'sources':sources,'canonical':canonical,'held':held,'publicPredictions':len(sets['predictions']),'publicResults':len(sets['raceResults'])}

def aggregate(records,meta):
 acc=collections.defaultdict(lambda:collections.defaultdict(lambda:[0,0,set()]));sizes=collections.defaultdict(lambda:[0,0]);ledger=[]
 def add(engine,kind,rules,f,hit,rid):
  for ident,_,fields in rules:
   key=json.dumps([kind,ident,*[f[x] for x in fields]],separators=(',',':'));v=acc[engine][key];v[0]+=1;v[1]+=int(hit);v[2].add(rid)
 for rec in records:
  hs=rec['horses'];top=hs[0]['score'];sizes[rec['engine']][0]+=1;sizes[rec['engine']][1]+=len(hs)
  for h in hs:h['rank']=1+sum(x['score']>h['score']+1e-8 for x in hs)
  for h in hs:
   f=features(h['score'],h['rank'],top-h['score']);add(rec['engine'],'win',SINGLE,f,h['finish']==1,rec['raceId']);add(rec['engine'],'place3' if rec['fieldSize']>=8 else 'place2',SINGLE,f,h['finish']<=(3 if rec['fieldSize']>=8 else 2),rec['raceId'])
  # Include all horses tied at the fifth position, rather than selecting one by horse number.
  cutoff=hs[min(4,len(hs)-1)]['score'];candidates=[h for h in hs if h['score']>=cutoff-1e-8];finishes=[h['finish'] for h in hs if h['finish']<=3];deadheat=len(finishes)!=len(set(finishes))
  if not deadheat:
   for a,b in itertools.combinations(candidates,2):
    ranks=sorted([a['rank'],b['rank']]);f={'ranks':':'.join(map(str,ranks)),'weakScore':scorebin(min(a['score'],b['score']),2),'strongScore':scorebin(max(a['score'],b['score']),2),'between':gapbin(abs(a['score']-b['score'])),'leadgap':gapbin(top-hs[1]['score']) if len(hs)>1 else '0'}
    add(rec['engine'],'wide',PAIR,f,a['finish']<=3 and b['finish']<=3,rec['raceId']);add(rec['engine'],'quinella',PAIR,f,a['finish']<=2 and b['finish']<=2 and min(a['finish'],b['finish'])==1,rec['raceId'])
  ledger.append(rec)
 engines={}
 for engine,groups in acc.items():
  out={}
  for key,(n,hits,races) in groups.items():
   p=hits/n;supported=n>=MIN_N and len(races)>=MIN_R and hits>=MIN_H
   out[key]={'n':n,'races':len(races),'hits':hits,'probability':p,'supported':supported,'requiredOdds':(math.floor(10/p+1e-8)+1)/10 if supported and p else None,'interval':wilson(hits,n)}
  engines[engine]={'races':sizes[engine][0],'starts':sizes[engine][1],'groups':out}
 return {'schemaVersion':3,'method':'hierarchical-saved-score-bands-v1','dataThrough':max((r['date'] for r in records),default=''),'targetPercent':100,'sourceExportedAt':meta['exportedAt'],'sourceSha256':hashlib.sha256(json.dumps(meta['sources'],sort_keys=True).encode()).hexdigest(),'settings':{'minStarts':MIN_N,'minRaces':MIN_R,'minHits':MIN_H,'maxHorses':5},'rules':{'single':[{'id':i,'label':l,'fields':f} for i,l,f in SINGLE],'pair':[{'id':i,'label':l,'fields':f} for i,l,f in PAIR]},'engines':engines},ledger

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--report-dir',required=True);ap.add_argument('--publish',action='store_true');args=ap.parse_args();report=(ROOT/args.report_dir).resolve();assert report.is_relative_to(ROOT/'maintenance/prediction-research'),'Keep reports in research folder';report.mkdir(parents=True,exist_ok=True)
 if (report/'summary.json').exists():raise RuntimeError('Use a new report-dir; completed run records must not be overwritten')
 records,meta=collect(ROOT);catalog,ledger=aggregate(records,meta);import runpy;fitter=runpy.run_path(str(pathlib.Path(__file__).with_name('fit-race-competition.py')));catalog['competitionModels']=fitter['fit_models'](records);catalog['schemaVersion']=4;catalog['method']='whole-field-competition-v1';assert records and catalog['engines'];dest=ROOT/'ticket-advisor-catalog.json';old=json.loads(dest.read_text()) if dest.exists() else {};old_counts={e:v['races'] for e,v in old.get('engines',{}).items()}
 if old.get('schemaVersion')==2:old_counts[old['engineVersion']]=len(old['patterns'])
 for e,n in old_counts.items():assert catalog['engines'].get(e,{}).get('races',0)>=.8*n,'Unexpected source shrink; preserve previous published catalog'
 old_ids=set()
 if (ROOT/'maintenance/prediction-research/ticket-calibration-latest.json').exists():
  prior=json.loads((ROOT/'maintenance/prediction-research/ticket-calibration-latest.json').read_text());old_ids=set(prior.get('raceIds',[]))
 dump(report/'catalog-candidate.json',catalog);dump(report/'source-provenance.json',meta)
 payout_fitter=runpy.run_path(str(pathlib.Path(__file__).with_name('fit-estimated-payouts.py')));payout_catalog,payout_diagnostics,_=payout_fitter['build_catalog'](records);payout_catalog['sourceSha256']=catalog['sourceSha256'];dump(report/'estimated-payout-candidate.json',payout_catalog);dump(report/'estimated-payout-diagnostics.json',payout_diagnostics)
 with gzip.GzipFile(str(report/'horse-ledger.json.gz'),'wb',mtime=0) as f:f.write(json.dumps(ledger,ensure_ascii=False,separators=(',',':')).encode())
 ids={r['raceId'] for r in records};summary={'schemaVersion':4,'sourceExportedAt':meta['exportedAt'],'dataThrough':catalog['dataThrough'],'races':len(records),'starts':sum(len(r['horses']) for r in records),'newRaces':len(ids-old_ids) if old_ids else None,'initialBaseline':not bool(old_ids),'engines':{e:{'races':v['races'],'starts':v['starts']} for e,v in catalog['engines'].items()},'held':len(meta['held']),'catalogSha256':sha(report/'catalog-candidate.json'),'published':False,'publicationRequested':args.publish,'dbReads':0,'dbWrites':0};dump(report/'summary.json',summary)
 if args.publish:
  payout_dest=ROOT/'estimated-payout-catalog.json';payout_before=payout_dest.read_bytes() if payout_dest.exists() else None
  before=dest.read_bytes() if dest.exists() else None;latest=ROOT/'maintenance/prediction-research/ticket-calibration-latest.json'
  if before is not None:
   with gzip.GzipFile(str(report/'previous-catalog.json.gz'),'wb',mtime=0) as f:f.write(before)
  if payout_before is not None:
   with gzip.GzipFile(str(report/'previous-estimated-payout-catalog.json.gz'),'wb',mtime=0) as f:f.write(payout_before)
  pointer={'estimatedPayoutSha256':sha(report/'estimated-payout-candidate.json'),'report':str(report.relative_to(ROOT)),'dataThrough':catalog['dataThrough'],'sourceExportedAt':meta['exportedAt'],'catalogSha256':sha(report/'catalog-candidate.json'),'raceIds':sorted(ids),'engines':summary['engines']}
  try:
   atomic_bytes(dest,(report/'catalog-candidate.json').read_bytes());atomic_bytes(payout_dest,(report/'estimated-payout-candidate.json').read_bytes());atomic_bytes(latest,(json.dumps(pointer,ensure_ascii=False,separators=(',',':'))+'\n').encode())
  except Exception:
   if payout_before is not None:atomic_bytes(payout_dest,payout_before)
   elif payout_dest.exists():payout_dest.unlink()
   if before is not None:atomic_bytes(dest,before)
   elif dest.exists():dest.unlink()
   raise
  summary['published']=True;dump(report/'summary.json',summary)
 print(json.dumps(summary,ensure_ascii=False))
if __name__=='__main__':
 import sys
 try:main()
 except Exception as e:
  if '--report-dir' in sys.argv:
   report=(ROOT/sys.argv[sys.argv.index('--report-dir')+1]).resolve()
   if report.is_relative_to(ROOT/'maintenance/prediction-research') and not (report/'failure.json').exists() and not (report/'summary.json').exists():
    report.mkdir(parents=True,exist_ok=True);dump(report/'failure.json',{'error':str(e),'dbReads':0,'dbWrites':0,'published':False})
  raise
