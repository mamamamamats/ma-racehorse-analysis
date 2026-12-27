import pathlib,json,hashlib
import pandas as pd,numpy as np
P=pathlib.Path(__file__).resolve().parent;R=P.parents[2];load=lambda n:json.loads((P/n).read_text());prov=load('source-provenance.json');events=load('favorite-return-events.json');results=load('results.json');status=pd.read_csv(P/'unknown-level-status.csv.gz');old=json.loads((P.parent/'20261227-race-level-min-cohort/metrics.json').read_text())
for f in prov['inputs']:assert hashlib.sha256((R/f['path']).read_bytes()).hexdigest()==f['sha256']
for x in results:
 ref=next(r for r in old if r['period']==x['period'] and r['method']==x['method']);base=next(r for r in old if r['period']==x['period'] and r['method']=='baseline');assert x['races']==ref['races'];assert x['changedFavorites']==ref['changedFavorites']
 ee=[e for e in events if e['period']==x['period'] and e['method']==x['method']];assert len(ee)==x['changedFavorites']
 for kind in ['win','place']:
  a=x[kind];assert abs(a['trialROI']-ref[kind+'ROI'])<1e-10;assert abs(a['baselineROI']-base[kind+'ROI'])<1e-10
  assert a['returnDifferenceYen']==sum(e[kind+'Delta'] for e in ee);assert a['trialHits']-a['baselineHits']==a['rescuedMisses']-a['lostHits'];assert a['investmentYen']==100*x['races']
  assert a['trialNetYen']==a['trialReturnYen']-a['investmentYen'];assert a['returnDifferenceYen']==a['positiveContributionYen']+a['negativeContributionYen']
  assert a['rescuedMisses']==sum(e[kind+'RescuedMiss'] for e in ee);assert a['lostHits']==sum(e[kind+'LostHit'] for e in ee)
unknown=status[status.qualifiedRuns==0];known=status[status.qualifiedRuns>0];assert unknown.raceLevelPoint.isna().all() and unknown.computedBonus.isna().all();assert unknown.raceLevelStatus.eq('unknown').all();assert unknown.arithmeticScoreContribution.eq(0).all();assert known.raceLevelStatus.eq('known').all();assert np.allclose(known.raceLevelPoint*.75,known.computedBonus)
assert prov['newRacesAdded']==0 and prov['dbReads']==prov['dbWrites']==prov['productionChanges']==0
report={'status':'PASS','settlementReturnCases':len(events),'thresholdVariants':2,'unknownLevelHorseRows':len(unknown),'otherLevelHorseRows':len(known),'sourceMetricsMatch':True,'unknownIsNullNotZeroRating':True,'dbReads':0,'dbWrites':0,'productionChanges':0};(P/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
