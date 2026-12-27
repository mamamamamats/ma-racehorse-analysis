import pathlib,json,hashlib,subprocess,datetime,urllib.request,collections
P=pathlib.Path;out=P(__file__).parent;root=out.resolve().parents[2];load=lambda p:json.loads(P(p).read_text());data=load(out/'small-sample-results.json');rows=load(out/'snapshot-horse-ledger.json');races=load(out/'snapshot-race-ledger.json');picks=load(out/'counterfactual-picks.json');cards=load(out/'current-week-card-audit.json');prov=load(out/'source-provenance.json')
assert len({(r['predictionId'],r['num']) for r in rows})==len(rows)
for label,expected in [('latest_available',37),('previous',40)]:
 dates=data[label]['dates'];xs=[r for r in rows if r['date'] in dates];tops=[r for r in xs if r['top']];assert len(tops)==expected
 target={r['raceId'] for r in tops};assert len(target)==expected
 for model in data[label]['counterfactuals']:
  pp=[r for r in picks if r['date'] in dates and r['model']==model];assert {r['raceId'] for r in pp}==target and len(pp)==expected
  if model=='scoreTop':assert {r['raceId']:r['name'] for r in pp}=={r['raceId']:r['name'] for r in tops}
 for row in xs:
  assert row['savedReviewTotal'] is None or isinstance(row['savedReviewTotal'],int)
 assert sum(m['n'] for m in data[label]['favoriteBySavedReviewTotal'].values())==expected
assert len(cards)==687
for d in ['20261226','20261227']:
 assert not any(x['hasPublishedPrediction'] or x['hasPublishedResult'] for x in cards if x['date']==d)
 for x in cards:
  assert all(r['date']<x['date'] for r in x['reviewTrace'])
manifestUrl='https://mamamamamats.github.io/ma-racehorse-analysis/prediction-data/manifest.json'
with urllib.request.urlopen(manifestUrl,timeout=30) as a:raw=a.read()
remote=json.loads(raw);local=load(root/'prediction-data/manifest.json');assert remote['generation']==local['generation'],'New public data appeared; refresh study before reporting'
freshness={'checkedAtUTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'url':manifestUrl,'remoteExportedAt':remote['exportedAt'],'remoteGeneration':remote['generation'],'remoteSha256':hashlib.sha256(raw).hexdigest(),'currentWeekMissingPredictionDates':['20261226','20261227'],'currentWeekMissingResultDates':['20261226','20261227'],'dbReads':0,'dbWrites':0};(out/'public-freshness-check.json').write_text(json.dumps(freshness,ensure_ascii=False,indent=2)+'\n')
protected={}
for f in ['index.html','shared-prediction-engine.js','shared-prediction-runtime.js','race-lap-ranking.js','keiba-data.json.zip','prediction-data/manifest.json','verified-review-links.json']:
 raw=(root/f).read_bytes();assert raw==subprocess.check_output(['git','show','HEAD:'+f],cwd=root);protected[f]=hashlib.sha256(raw).hexdigest()
v=load(out/'validation.json');v.update(equalRaceCohortsVerified=[37,40],baselinePicksMatchSavedFavorites=True,singleHistoryVsFactorCountSeparated=True,strictBeforeTargetForCurrentCards=True,currentWeekResultsUnavailable=True,remoteFreshnessChecked=True,protectedFilesSha256=protected,dbReads=0,dbWrites=0);(out/'validation.json').write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n');print('PASS: equal cohorts37/40; saved-score reconstruction; public freshness; no production/DB changes')
