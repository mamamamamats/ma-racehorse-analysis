import unittest,importlib.util,pathlib,tempfile,json,hashlib
p=pathlib.Path(__file__).resolve().parents[1]/'scripts/update-ticket-calibration.py';spec=importlib.util.spec_from_file_location('calibration',p);C=importlib.util.module_from_spec(spec);spec.loader.exec_module(C)
class CalibrationTests(unittest.TestCase):
 def fixtures(self,root,count=1,missing=False,duplicate=False,cancel=False):
  path=root/'prediction-data';path.mkdir(exist_ok=True);pred=[];results=[];days=[]
  for i in range(count):
   rid='race'+str(i);hs=[{'num':n,'name':'horse'+str(n),'score':7-n*.5} for n in range(1,5)];race={'raceId':rid,'r':1,'name':'test','track':'芝1600','trackCondition':'良','horses':hs};days.append({'id':'day'+str(i),'date':'2026/12/1','venues':[{'name':'東京','races':[race]}]});snapshot={'_docId':'p'+str(i),'raceId':rid,'raceRef':{'date':'2026/12/01','venue':'東京'},'targetGoing':'良','weights':dict.fromkeys(['overall','venue','distance','condition','form','lap'],3),'engineVersion':'test','horses':hs,'createdAt':'2026-12-01T00:00:00Z'};pred.append(snapshot)
   if duplicate:pred.append(dict(snapshot,_docId='duplicate'+str(i),createdAt='2026-12-01T01:00:00Z'))
   if not missing:results.append({'raceId':rid,'result':{'horses':[{'num':n,'finish':n,'status':'取消' if cancel and n==4 else ''} for n in range(1,5)]}})
  files=[]
  for kind,data in [('predictions',pred),('raceResults',results),('raceDays',days)]:
   f=path/(kind+'.json');f.write_text(json.dumps({'documents':data}));files.append({'path':f.name,'collection':kind,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
  (path/'manifest.json').write_text(json.dumps({'exportedAt':'2026-12-02T00:00:00Z','files':files}))
 def test_weekly_growth_and_duplicates_preserve_saved_scores(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp);self.fixtures(root,duplicate=True);a,m=C.collect(root);self.assertEqual(len(a),1);self.assertEqual(a[0]['horses'][0]['score'],6.5);self.assertEqual(a[0]['duplicatesRemoved'],1)
   self.fixtures(root,count=2,duplicate=True);b,_=C.collect(root);self.assertEqual(len(b),2);self.assertEqual(b[0]['horses'],a[0]['horses'])
 def test_missing_results_not_losses_and_cancellations_not_starts(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp);self.fixtures(root,missing=True);a,m=C.collect(root);self.assertEqual(a,[]);self.assertTrue(m['held']);self.fixtures(root,cancel=True);a,m=C.collect(root);self.assertEqual(a[0]['fieldSize'],3);self.assertEqual(len(a[0]['horses']),3)
 def test_manifest_corruption_stops(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp);self.fixtures(root);(root/'prediction-data/predictions.json').write_text('{}')
   with self.assertRaises(AssertionError):C.collect(root)
 def test_aggregations_count_races_separately_from_horses_and_use_joint_pairs(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp);self.fixtures(root,count=35);r,m=C.collect(root);c,_=C.aggregate(r,m);g=c['engines']['test']['groups'];one=g[json.dumps(['win','score','6'],separators=(',',':'))];self.assertEqual(one['n'],70);self.assertEqual(one['races'],35);self.assertEqual(one['hits'],35);pair=g[json.dumps(['wide','ranks','1:2'],separators=(',',':'))];self.assertEqual(pair['hits'],35);self.assertEqual(pair['requiredOdds'],1.1)
 def test_cli_new_results_update_catalog_and_completed_reports_are_not_reused(self):
  from unittest.mock import patch
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp);self.fixtures(root);first='maintenance/prediction-research/run1'
   with patch.object(C,'ROOT',root),patch('sys.argv',['update','--report-dir',first,'--publish']):C.main()
   before=(root/first/'summary.json').read_bytes()
   with patch.object(C,'ROOT',root),patch('sys.argv',['update','--report-dir',first,'--publish']):
    with self.assertRaises(RuntimeError):C.main()
   self.assertEqual((root/first/'summary.json').read_bytes(),before)
   self.fixtures(root,count=2);second='maintenance/prediction-research/run2'
   with patch.object(C,'ROOT',root),patch('sys.argv',['update','--report-dir',second,'--publish']):C.main()
   result=json.loads((root/second/'summary.json').read_text());self.assertEqual(result['newRaces'],1);self.assertTrue(result['published']);self.assertTrue((root/second/'previous-catalog.json.gz').exists())
 def test_pointer_failure_restores_previous_public_catalog(self):
  from unittest.mock import patch
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp);self.fixtures(root)
   with patch.object(C,'ROOT',root),patch('sys.argv',['update','--report-dir','maintenance/prediction-research/first','--publish']):C.main()
   before=(root/'ticket-advisor-catalog.json').read_bytes();self.fixtures(root,count=2);native=C.atomic_bytes
   def fail(p,data):
    if p.name=='ticket-calibration-latest.json':raise OSError('simulated pointer failure')
    native(p,data)
   with patch.object(C,'ROOT',root),patch.object(C,'atomic_bytes',side_effect=fail),patch('sys.argv',['update','--report-dir','maintenance/prediction-research/failure','--publish']):
    with self.assertRaises(OSError):C.main()
   self.assertEqual((root/'ticket-advisor-catalog.json').read_bytes(),before)
 def test_whole_field_fit_keeps_missing_runners_and_excludes_top_three_ties(self):
  import runpy
  fitter=runpy.run_path(str(pathlib.Path(C.__file__).with_name('fit-race-competition.py')))
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp);self.fixtures(root,count=40);records,_=C.collect(root)
   for i,r in enumerate(records):
    if i%5==0:r['runners'][-1]['score']=None
   records[0]['runners'][2]['finish']=2
   m=fitter['fit_models'](records)['test'];self.assertEqual(m['status'],'fitted');self.assertEqual(m['races'],39);self.assertEqual(len(m['excluded']),1);self.assertGreater(m['cohorts']['partial_scores'],0);self.assertFalse(m['oddsUsed']);self.assertFalse(m['productionEVValidated'])
 def test_date_and_tie_rank_bins(self):
  self.assertEqual(C.date('2026/1/4'),'20260104');self.assertEqual(C.date('20261227'),'20261227');self.assertEqual(C.rankbin(5),'4-5');self.assertEqual(C.gapbin(0),'0')
if __name__=='__main__':unittest.main()
