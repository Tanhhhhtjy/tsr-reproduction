"""Regression tests for the offline replay. No archived model output is used by these fixtures."""
import sys,os,pathlib,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from diagnostic import *
from check_decisions import votes,limits,grid,top
from fractions import Fraction
from scipy.stats import binomtest
import itertools
def fixture():
 return dict(grade=dict(H='Y',R='N',B='N'),win=dict(HR='H',BR='R',BH='H'),length=dict(B=100,H=100,R=72),
   key=dict(B='1',H='2',R='3'),origin='M0',strong={e:True for e in ['BH','HR','BR']})
def fake(h=1.,b=-1.,r=0.,vh=True,vb=True,vr=True):
 return {k:dict(valid=v,s=z,w=z)for k,v,z in zip(['2','1','3'],[vh,vb,vr],[h,b,r])}
class Safety(unittest.TestCase):
 def test_layout_branch(self):
  x=read('checks/admission.json')
  self.assertEqual(834,x['positions']);self.assertEqual(0,x['overlap'])
  self.assertEqual(x['admission'],sha(R/'checks/safety.json'))
  self.assertEqual(834,read('checks/capacity.json')['ids_equal_and_lossless_decodes'])
 def test_codes(self):
  self.assertEqual(9,gatetests())
 def test_all_sealed_keys(self):
  a=votes();b=links()
  self.assertTrue(len(a)==len(b)==139)
  for i,d in a.items():
   self.assertEqual(d,{k:b[i][k]for k in d})
 def test_missing_pair(self):
  r=decorate(fixture(),fake(vh=False))
  self.assertFalse(r['complete'])
  for m in ['native','similarity']:
   self.assertEqual(r['metric'][m]['dec'],{'BH':'!','HR':'!','BR':'R'})
   self.assertFalse(r['metric'][m]['accepted'])
   self.assertEqual(r['metric'][m]['actual'],'B')
 def test_R_missing(self):
  r=decorate(fixture(),fake(vr=False))
  self.assertEqual(r['metric']['native']['dec'],{'BH':'H','HR':'!','BR':'!'})
  self.assertEqual(r['metric']['similarity']['actual'],'H')
  self.assertFalse(r['complete'])
  ok=watch([r],'similarity','BR')
  self.assertEqual(ok['called'],0);self.assertEqual(ok['unresolved'],1)
 def test_no_tie_credit(self):
  d=fixture();d['win']['BH']='B'
  a=decorate(d,fake(h=-1.,b=-1.))
  z=assess([a])['arms']['native']
  self.assertEqual((z['correct'],z['fallback_correct'],z['accepted']['Y']),(0,1,0))
 def test_unsettled(self):
  d=fixture();d['win']['BH']='?'
  a=assess([decorate(d,fake())])
  self.assertEqual(a['known'],0)
  z=a['paired']['similarity']['B']
  self.assertEqual(z['switched_unknown'],1)
  self.assertEqual(z['possible_delta_on_full'],[-1,1])
  self.assertEqual(z['qual']['net'],1)
 def test_alarm(self):
  a=decorate(fixture(),fake())
  b=decorate(fixture(),fake(r=2))
  self.assertEqual(watch([a,b],'similarity','BR')['found'],2)
  self.assertEqual(watch([a,b],'similarity','HR')['false_alarm'],1)
  z=dedup([a,b],'similarity')
  self.assertEqual((z['targets'],z['double'],z['also_false']),(2,0,1))
 def test_duplicate_alarm(self):
  d=fixture();d['win']['HR']='R'
  a=decorate(d,fake(r=2))
  z=dedup([a],'similarity')
  self.assertEqual((z['targets'],z['hits'],z['hit_unique'],z['both_hit']),(1,2,1,1))
 def test_directional_change(self):
  a=decorate(fixture(),fake())
  x=assess([a])['paired']['similarity']['B']
  self.assertEqual(x['strict']['gained'],1)
  self.assertEqual(x['strict']['lost'],0)
  self.assertTrue(a['metric']['similarity']['qualified_pair'])
  self.assertEqual(x['qual']['net'],1)
 def test_precise_comparison(self):
  q=np.nextafter(1.0,0.).item()
  z=decorate(fixture(),fake(h=1.,b=q))
  self.assertEqual(z['metric']['native']['actual'],'H')
 def test_strict_all_four(self):
  cases=[False,False,True,True];change0=[False,True,False,True]
  d=change(cases,change0);grid(cases,change0,d)
  self.assertEqual((d['gained'],d['lost'],d['neither'],d['kept']),(1,1,1,1))
 def test_upper_tail(self):
  for i in range(87):
   for j in range(87-i):
    p=binomtest(i,i+j,alternative='greater').pvalue if i+j>0 else 1
    self.assertAlmostEqual(upper(i,j),p,places=13)
 def test_pass_both(self):
  a,b={'gained':5,'lost':0},{'gained':4,'lost':0}
  self.assertEqual(predicate(132,a,a),'STOP_INSTRUMENT')
  self.assertEqual(predicate(133,a,a),'DIRECTION_SUPPORTED_REVIEW_ONLY')
  self.assertEqual(predicate(139,a,b),predicate(139,b,a))
  self.assertEqual(predicate(139,a,b),'NO_JOINT_SUPPORT')
 def test_interval(self):
  for n in range(1,6):
   for a in range(n+1):
    for b in range(n-a+1):
     raw=[1]*a+[-1]*b+[0]*(n-a-b)
     d=sorted(sum(v)/n for v in itertools.product(raw,repeat=n))
     want=[d[(q*len(d)-1)//40]for q in (1,39)]
     self.assertEqual(exact_interval(n,a,b),want)
     self.assertEqual(limits(a,b,n),want)
  self.assertIsNone(exact_interval(0,0,0))
 def test_top14_ties(self):
  from fractions import Fraction
  c=['forward']*9+['reverse']*9+['open']*9
  data={k:dict(exact='14/3')for k in set(c)};data['auc']=dict(exact='1/2')
  top([1.]*len(c),c,data)
 def test_rank_only(self):
  for perm in itertools.permutations([-.783,.005,.001]):
   a=decorate(fixture(),fake(*perm))
   b=decorate(fixture(),fake(*[2.5+5*math.atan(s)/math.pi for s in perm]))
   self.assertEqual(a['metric'],b['metric'])
if __name__=='__main__':
 os.nice(12)
 tests=unittest.defaultTestLoader.loadTestsFromTestCase(Safety)
 r=unittest.TextTestRunner(verbosity=1).run(tests)
 assert r.wasSuccessful()and r.testsRun==17
 print(save('checks/cpu-tests.json',dict(n=r.testsRun,cases=unittest.defaultTestLoader.getTestCaseNames(Safety),
   exact_p=3828,paired_coverage='full',code=sha(Path(__file__)),verified=True)))
