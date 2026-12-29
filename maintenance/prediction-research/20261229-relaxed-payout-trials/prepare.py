from pathlib import Path
import json,gzip,runpy,hashlib,collections,subprocess
P=Path(__file__).resolve().parent;R=P.parents[2];collect=runpy.run_path(str(R/'scripts/update-ticket-calibration.py'))['collect'];records,meta=collect(R);F=runpy.run_path(str(R/'scripts/fit-race-competition.py'));M=runpy.run_path(str(R/'scripts/fit-estimated-payouts.py'));engines=sorted({r['engine'] for r in records});fits={};folds=[]
for engine in engines:
 rows=[r for r in records if r['engine']==engine];full,diag,_=M['build_catalog'](rows);fits[engine]={'probabilityCatalog':{'schemaVersion':4,'competitionModels':F['fit_models'](rows),'targetPercent':100,'dataThrough':full['dataThrough']},'payoutCatalog':full}
 for date in sorted({r['date'] for r in rows}):
  train=[r for r in rows if r['date']<date];test=[r for r in rows if r['date']==date]
  if len(train)<30:continue
  pm=F['fit_models'](train)
  if pm[engine]['status']!='fitted':continue
  pc,diagnostics,_=M['build_catalog'](train);assert all(r['date']<date for r in train)
  folds.append({'engine':engine,'date':date,'trainRaceIds':[r['raceId'] for r in train],'testRaceIds':[r['raceId'] for r in test],'trainThrough':max(r['date'] for r in train),'probabilityCatalog':{'schemaVersion':4,'competitionModels':pm,'targetPercent':100,'dataThrough':pc['dataThrough']},'payoutCatalog':pc,'payoutDiagnostics':diagnostics[engine],'payoutBaselines':{kind:{'mean':float(__import__('numpy').mean([x['odds'] for x in M['samples'](train,engine,kind)])),'median':float(__import__('numpy').median([x['odds'] for x in M['samples'](train,engine,kind)]))} for kind in ['win','place','wide','quinella'] if M['samples'](train,engine,kind)}})
  print(engine,date,'train',len(train),'test',len(test),flush=True)
(P/'study-input.json.gz').write_bytes(gzip.compress(json.dumps({'records':records,'fits':fits,'folds':folds},ensure_ascii=False).encode(),mtime=0));(P/'source-provenance.json').write_text(json.dumps({'gitHead':subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip(),'publicSources':meta,'codeHashes':{f:hashlib.sha256((R/f).read_bytes()).hexdigest() for f in ['estimated-payout-model.js','race-competition-model.js','scripts/fit-estimated-payouts.py','scripts/fit-race-competition.py']}},ensure_ascii=False,indent=2)+'\n')
