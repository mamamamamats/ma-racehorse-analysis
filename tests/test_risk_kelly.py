import unittest,pathlib,runpy
import numpy as np
R=runpy.run_path(str(pathlib.Path(__file__).resolve().parents[1]/'scripts/risk-adjusted-kelly.py'))
class RiskKellyTests(unittest.TestCase):
 def test_single_kelly_matches_formula_and_rounds_down(self):
  a=R['allocate_joint']([[1],[0]],[.25,.75],[5],10000)
  self.assertAlmostEqual(a['fullKellyStakes'][0],625,delta=.1);self.assertEqual(a['stakes'],[100.]);self.assertEqual(a['unspentRaceBudget'],900)
 def test_same_outcome_is_not_treated_as_two_independent_bets(self):
  a=R['allocate_joint']([[1,1],[0,0]],[.25,.75],[5,5],10000)
  self.assertAlmostEqual(sum(a['fullKellyStakes']),625,delta=.1)
 def test_uncertain_positive_mean_ev_is_rejected(self):
  a=R['gate']([.01]*30+[.025]*70,60)
  self.assertGreater(a['meanExpectedReturnPercent'],100);self.assertLess(a['lowerExpectedReturnPercent'],100);self.assertFalse(a['accepted']);self.assertTrue(R['gate']([.025]*100,60)['accepted']);self.assertFalse(R['gate']([.02]*100,50)['accepted'])
 def test_scenarios_and_joint_ticket_probabilities(self):
  runners=[{'num':i+1,'score':5} for i in range(4)];orders,P=R['scenarios'](runners,[[0,0,0]])
  T=[{'type':'win','numbers':[1]},{'type':'place','numbers':[1]},{'type':'wide','numbers':[1,2]},{'type':'quinella','numbers':[1,2]},{'type':'trio','numbers':[1,2,3]}];prob=(P@R['ticket_matrix'](orders,runners,T))[0];np.testing.assert_allclose(prob,[.25,.5,.5,1/6,.25]);self.assertAlmostEqual(P.sum(),1)
 def test_no_quotes_returns_no_allocation(self):
  self.assertEqual(R['plan']([],[],[],10000)['stakes'],[])
 def test_missing_odds_or_duplicate_quotes_are_not_invented(self):
  with self.assertRaises(ValueError):R['gate']([.2]*100,float('nan'))
  runners=[{'num':i+1,'score':5} for i in range(4)];t={'type':'win','numbers':[1],'odds':5}
  with self.assertRaises(ValueError):R['plan'](runners,[[0,0,0]],[t,t],10000)
 def test_gated_joint_plan_preserves_budget_and_nonnegative_wealth(self):
  runners=[{'num':i+1,'score':5} for i in range(4)];tickets=[{'type':'win','numbers':[1],'odds':8},{'type':'wide','numbers':[1,2],'odds':3}];a=R['plan'](runners,[[0,0,0]]*100,tickets,10000)['allocation'];self.assertLessEqual(a['spent'],1000);self.assertTrue(all(s%100==0 for s in a['stakes']));self.assertGreaterEqual(a['unspentRaceBudget'],0)
 def test_valid_one_times_odds_and_zero_estimated_probability_are_not_purchase_candidates(self):
  self.assertFalse(R['gate']([.2]*100,1)['accepted']);z=R['gate']([0.]*100,10);self.assertFalse(z['accepted']);self.assertIsNone(z['meanRequiredOdds'])
  with self.assertRaises(ValueError):R['allocate_joint']([[1],[0]],[.25,.75],[5],float('nan'))
 def test_bootstrap_reproducibility_and_model_parameters_only(self):
  cases=[]
  for i in range(32):cases.append({'raceId':str(i),'date':'202612'+str(1+i%4).zfill(2),'engine':'test','fieldSize':4,'runners':[{'num':n+1,'score':6-n,'finish':1+(n+i)%4} for n in range(4)]})
  a=R['bootstrap_coefficients'](cases,'test',repetitions=3,seed=7);b=R['bootstrap_coefficients'](cases,'test',repetitions=3,seed=7);self.assertEqual(a,b);self.assertTrue(a['parameterUncertaintyOnly'])
if __name__=='__main__':unittest.main()
