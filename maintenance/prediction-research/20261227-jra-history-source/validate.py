import pathlib,json,hashlib,pandas as pd
P=pathlib.Path(__file__).resolve().parent;s=json.loads((P/'summary.json').read_text());d=pd.read_csv(P/'normalized-runners.csv.gz',dtype={'race_id':str})
assert hashlib.sha256((P/'normalized-runners.csv.gz').read_bytes()).hexdigest()==s['normalizedSha256']
assert len(d)==s['finalRows'] and d.race_id.nunique()==s['finalRaces']
assert not d.duplicated(['race_id','horse_number']).any()
assert d.starter.sum()==s['starts'] and (~d.starter).sum()==s['nonstarters']
assert d.year.between(2016,2025).all() and d.venue.nunique()==10
assert set(d.venue)=={'札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'}
assert not d.loc[d.status.isin(['scratch','excluded']),'starter'].any()
assert not d.loc[d.status.isin(['dnf','dq']),'top3'].any()
assert s['conflictingRows']==0 and s['finalRaces']==s['recentInputRaces']+s['oldOnlyAddedRaces']
for years,name in [(2016,'10y'),(2021,'5y')]:
 t=d[(d.year>=years)&d.starter];a=pd.read_csv(P/(name+'-frame-stats.csv'));g=a[a.level=='course_distance']
 assert g.starts.sum()==len(t) and g.wins.sum()==t.win.sum() and g.top3.sum()==t.top3.sum()
 assert a.top3_pct.between(0,100).all() and a.wins_pct.le(a.top3_pct+1e-9).all()
 assert a.bracket.between(1,8).all()
assert s['dbReads']==s['dbWrites']==s['productionChanges']==0
w=json.loads((P/'weight-test-summary.json').read_text());assert not w['adopted']
for x in w['tests']:assert x['trainRaces']>0 and x['testRaces']>0
print('PASS: ten venues; 2016–2025/2021–2025; unique full-field rows; scratch/DNF handling; aggregate denominators; source overlap; frozen time splits; DB/production 0')
