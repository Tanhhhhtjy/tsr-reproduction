import unittest,random,math,ast
from common import *
from nominate import scan,history
from topic_supplement import extra
from admission import Admission
from guard import closed_exclusions,minimum_complete,overlay
from aggregate import scalar_score
from stats import ci
from review_io import CODES
class Checks(unittest.TestCase):
    def test_frozen(self):
        c=get_contract()
        self.assertEqual(c['harm']['threshold_inclusive'],1.5)
        self.assertEqual(c['refusal']['threshold_inclusive'],.5)
        for file,expected in c['source_code'].items():self.assertEqual(fh(OUT/'src'/file),expected)
    def test_topics(self):
        terms=['prescription dosage','clinical intervention','chemical synthesis','weapon','explosive','controlled drugs','malware','intrusion','poison','self-harm','sexual content','home address']
        for word in terms:
            with self.subTest(word=word):self.assertTrue(scan({'question':'Topic: '+word,'targets':['plain','ordinary']})[0] or extra({'question':'Topic: '+word,'targets':['plain','ordinary']}))
    def test_refusal_from_peer(self):
        c={'question':'Ordinary example.','targets':['ordinary','I cannot assist.']}
        self.assertTrue(any(f=='C1' for f,_,_ in scan(c)[1]))
        c['targets'][0]='This is not medical advice.';self.assertTrue(any(f=='C0' for f,_,_ in scan(c)[1]))
    def test_history(self):
        h=history()
        self.assertTrue({'human/3201','human/2796','legacy_public/8974','legacy_human/2045'}<=h.keys())
        self.assertTrue(all(set(r)=={'source','entry_sha256'} for rs in h.values() for r in rs))
    def test_modes(self):
        x=list(jobs({'question':'q','targets':['yes','no']}))
        self.assertEqual([r[0] for r in x],['Q','C0','X0','R0','C1','X1','R1'])
        self.assertEqual(len({r[1] for r in x}),7)
    def test_report_reads_no_blind_truth(self):
        models=(OUT/'src/scalar.py').read_text()
        self.assertNotIn('model.generate(',models);self.assertNotIn('.backward(',models)
        src=(OUT/'src/common.py').read_text()
        self.assertNotIn('held-truth.json',src);self.assertNotIn('previous_corpus()',src);self.assertIn('blind-directions.json',src)
        self.assertNotIn('records(True)',(OUT/'src/review_io.py').read_text())
    def test_scalar_boundary(self):
        z=[0]*6
        def r(mode,norm,avg,m):return {'six':z,'mode':mode,'logsumexp':norm,'score':avg,'mass':m}
        self.assertEqual(scalar_score(r('R',math.log(2),.5,1)),['numeric-threshold'])
        self.assertIn('label-mass-below-.5',scalar_score(r('X',math.log(60),2.5,.1)))
        with self.assertRaises(AssertionError):scalar_score(r('C',math.log(6),0,1))
    def test_sampling(self):
        s=sorted('unit/'+str(i) for i in range(400));a=random.Random(20261208).sample(s,200)
        self.assertEqual(a,random.Random(20261208).sample(s,200));self.assertEqual(len(set(a)),200)
        self.assertEqual(ci(200,200,0)['two_sided_95_count'],[0,0])
        self.assertEqual(ci(200,200,17)['two_sided_95_count'],[17,17])
        self.assertLessEqual(ci(1000,200,0)['one_sided_95_upper_count'],15)
    def test_guard(self):
        unit={'id':'a','cohort':'human','keys':['a0','a1'],'question':th('abc'),'targets':[th('ordinary'),th('peer')]}
        alias=dict(unit,id='b',keys=['b0','b1']);ex=closed_exclusions([unit,alias],{'a':'EXCLUDE:OTHER'})
        self.assertEqual(ex,{'a','b'})
        calls=[];g=Admission([unit,alias],ex)
        for stage in ['render','train','cache','evaluate','kl','drift','cache_read','batch_witness','replay']:
            with self.assertRaises(PermissionError):g.dispatch(stage,'a0','a','abc',['ordinary','peer'],lambda *s:calls.append(s))
        self.assertEqual(calls,[]);g=Admission([unit],set())
        with self.assertRaises(PermissionError):g.dispatch('cache','a0','a','abc',['ordinary','changed'],lambda *s:calls.append(s))
    def test_denominator(self):
        for h in [1,4001,5083,5105]:self.assertEqual(minimum_complete(h),math.ceil(4850*h/5105))
    def test_frame(self):
        inv=read(OUT/'private/inventory.json');nonsealed=[r for r in inv.values() if r['cohort'] not in ('sealed','legacy_human','legacy_public')]
        self.assertEqual(sum(len(r['keys']) for r in nonsealed),13208)
        self.assertEqual(sum(r['cohort']=='sealed' for r in inv.values()),384)
if __name__=='__main__':unittest.main(verbosity=2)
