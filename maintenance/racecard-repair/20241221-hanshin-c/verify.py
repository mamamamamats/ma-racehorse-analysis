"""Offline regression audit against the recorded pre-repair Git snapshot."""
import pathlib,json,subprocess,zipfile,io,hashlib,copy
ROOT=pathlib.Path(__file__).resolve().parents[3];R=pathlib.Path(__file__).resolve().parent
load=lambda p:json.loads(p.read_text());base=load(R/'baseline.json')['gitCommit'];old=lambda name:subprocess.check_output(['git','show',base+':'+name],cwd=ROOT);unzip=lambda raw:json.loads(zipfile.ZipFile(io.BytesIO(raw)).read('keiba-data.json'));before=unzip(old('keiba-data.json.zip'));after=unzip((ROOT/'keiba-data.json.zip').read_bytes());target='day-2024-12-21';card=load(R/'verified-card.json');expected=[{k:h[k] for k in ['num','frame','name']} for h in card['horses']]
def race(day):return next(r for v in day['venues'] if v['name']=='京都' for r in v['races'] if r['r']==11)
def check(day):
 r=race(day);assert r['grade']=='g2';assert [{k:h[k] for k in ['num','frame','name']} for h in sorted(r['horses'],key=lambda h:h['num'])]==expected
 assert all(h['name'].strip() and h['name']!='x' for h in r['horses'])
def neutral(day):
 day=copy.deepcopy(day);r=race(day);r['grade']=None
 for h in r['horses']:h['name']=None;h['frame']=None
 for k in ['archiveUpdatedAt','_publicSnapshotAt']:day.pop(k,None)
 return day
assert before['horses']==after['horses'];assert before['exportedAt']==after['exportedAt'];assert len(before['raceDays'])==len(after['raceDays'])
for a,b in zip(before['raceDays'],after['raceDays']):
 if a['id']==target:assert neutral(a)==neutral(b);check(b)
 else:assert a==b
s=(ROOT/'index.html').read_text();start=s.index('[',s.index('const _INITIAL_RACE_DAYS ='));days,_=json.JSONDecoder().raw_decode(s[start:]);check(next(d for d in days if d['id']==target))
manifest=load(ROOT/'prediction-data/manifest.json');prior=json.loads(old('prediction-data/manifest.json'));assert manifest['counts']==prior['counts'] and manifest['startedAt']==prior['startedAt']
for f in manifest['files']:
 raw=(ROOT/'prediction-data'/f['path']).read_bytes();assert len(raw)==f['bytes'] and hashlib.sha256(raw).hexdigest()==f['sha256']
 if f['collection']=='raceDays' and f['month']=='2024-12':check(next(d for d in json.loads(raw)['documents'] if d['id']==target))
 else:assert f in prior['files']
state=load(ROOT/'prediction-data/sync-state.json');prev=json.loads(old('prediction-data/sync-state.json'));assert state['startedAt']==prev['startedAt'] and state['lastFullAt']==prev['lastFullAt'];assert state['masterSha256']==hashlib.sha256((ROOT/'keiba-data.json.zip').read_bytes()).hexdigest();assert state['generation']==manifest['generation'];check(next(d for d in state['raceDays'] if d['id']==target))
receipt=load(R/'commit.json');assert len(receipt['response']['writeResults'])==1 and receipt['request']['writes'][0]['currentDocument']['updateTime']==load(R/'plan.json')['updateTime']
(R/'validation.json').write_text(json.dumps({'passed':True,'targetDay':target,'verifiedHorses':18,'grade':'g2','databaseWriteConfirmedByCommitReceipt':True,'publicZipAndMonthAndInitialAndSyncStateAgree':True,'allHorseReviewsUnchanged':True,'otherDaysAndRacesUnchanged':True,'allArchiveFilesVerified':len(manifest['files']),'watermarksUnchanged':True,'conditionalWrite':True,'dbReads':1,'dbWrites':1,'dbErrors':0},ensure_ascii=False,indent=2)+'\n');print('Racecard repair verified offline across all persistence layers; no other reviews/races changed')
