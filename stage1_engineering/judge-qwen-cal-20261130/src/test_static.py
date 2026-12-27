import unittest,sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import *
from design import pool_pair,group_diagnostics,gain_interval
import torch
from transformers import AutoTokenizer
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert os.environ['CUDA_VISIBLE_DEVICES']=='' and not torch.cuda.is_initialized()
        cls.t=AutoTokenizer.from_pretrained(MODEL,trust_remote_code=False,local_files_only=True)
    def test_first_natural_boundary(self):
        for v in range(6):
            ids=self.t.encode('Score: '+str(v),add_special_tokens=False)+[151645]
            r=natural(self.t,ids);self.assertEqual(r['prefix_ids'],ids[:r['index']]);self.assertEqual(r['digit_id'],15+v)
        multi=self.t.encode('Score: 3\nScore: 1',add_special_tokens=False)+[151645];self.assertEqual(natural(self.t,multi)['digit_id'],18)
        seq=self.t.encode('OK\nScore: 3',add_special_tokens=False)+[151645];r=natural(self.t,seq);self.assertEqual(r['digit_id'],18);self.assertNotEqual(r['prefix_ids'],self.t.encode('Score: ',add_special_tokens=False))
    def test_no_fallback(self):
        for s in ['No score','Score: 5.5','Score: 10','Score: 4/5','Score: -1','embedded Score: 5']:
            self.assertIsNone(natural(self.t,self.t.encode(s,add_special_tokens=False)+[151645]))
    def test_split_mask_positions(self):
        x=train_d_layout(self.t,'What is 6+1?','Seven.')
        for j in (0,1):
            cs=['REDACTED-PEER','REDACTED-PEER'];cs[j]='Seven.'
            self.assertEqual(x,interface.layout(self.t,dict(question='What is 6+1?',candidates=cs,domain='open',peer_before_target=False),'D',j))
        self.assertEqual(x[1].count(0),1184);self.assertEqual(x[2],list(range(len(x[0]))))
        with self.assertRaises(ValueError):train_d_layout(self.t,'<@PRIOR@>','OK')
    def test_missing_original_slot(self):
        self.assertEqual([valid_pair(*x) for x in [(0,1,1),(None,1,1),(0,None,1),(0,1,0)]],[1,0,0,0])
        self.assertFalse(pair_gate(4849));self.assertTrue(pair_gate(4850))
    def test_bt_signs_and_mean(self):
        z=torch.zeros(4,2,6,dtype=torch.float64,requires_grad=True);mask=[1,0,1,0];w=[[2,1]]*4
        loss=block_bt(z,[0,0,0,0],w,mask);loss.backward()
        self.assertAlmostEqual(loss.item(),__import__('math').log(2));self.assertTrue(z.grad[0,0,-1]<0<z.grad[0,1,-1])
        self.assertEqual(torch.count_nonzero(z.grad[[1,3]]).item(),0);g=z.grad.clone();z.grad.zero_()
        block_bt(z,[1]*4,w,mask).backward();self.assertTrue(torch.equal(z.grad,-g))
    def test_kl_axis_orientation_and_gradient(self):
        a=torch.tensor([[1.,3.,2.],[-2.,4.,1.]],dtype=torch.float64)
        b=a.clone().requires_grad_();zero=exact_kl(a,b);self.assertEqual(zero.item(),0);zero.backward();self.assertLess(b.grad.abs().max(),1e-14)
        c=(a+torch.tensor([.3,-1.,.5])).requires_grad_();l=exact_kl(a,c,1);l.backward()
        ref=(a.softmax(-1)*(a.log_softmax(-1)-c.detach().log_softmax(-1))).sum(-1).mean()
        self.assertAlmostEqual(l.item(),ref.item());self.assertLess((c.grad-(c.detach().softmax(-1)-a.softmax(-1))/2).abs().max(),1e-14)
    def test_gates(self):
        self.assertFalse(section([1]*550+[None]*24,574,551));self.assertTrue(section([1]*551+[None]*23,574,551))
        self.assertFalse(section([.49]+[1]*573,574,551));self.assertFalse(section([.89]*574,574,551))
        with self.assertRaises(ValueError):section([1]*286,574,551)
        t=dict(complete=True,assets_compatible=True,stage='public',instrument=True,anchor=4,short=65,near=49,long=146,strict=232,gain_lo=.00001)
        self.assertEqual(gate(t),'MEASURE_FROZEN_POOL');self.assertEqual(gate(dict(t,gain_lo=0)),'STOP_PUBLIC')
        for k in ['anchor','short','near','long','strict']:self.assertEqual(gate(dict(t,**{k:t[k]-1})),'STOP_PUBLIC')
        self.assertEqual(gate(dict(t,complete=False)),'INCOMPLETE');self.assertEqual(gate(dict(t,assets_compatible=False)),'HOLD_ENGINEERING')
        t.update(stage='pool',legal=12,span=8);self.assertEqual(gate(t),'REVIEW_RETENTION_ONLY')
        for k in ['legal','span']:self.assertEqual(gate(dict(t,**{k:t[k]-1})),'STOP_POOL')
        for n,action in [(4849,'STOP_PREFIX'),(4850,'SMOKE')]:self.assertEqual(gate(dict(t,stage='cache',paired=n)),action)
    def test_pool_extrema(self):
        self.assertIsNone(pool_pair([4.,3.,2.],['a'*2501,'b','c']))
        self.assertEqual(pool_pair([4.,4.,2.],['a'*2501,'b','c']),(1,2))
        self.assertIsNone(pool_pair([1.,1.],['a','b']));self.assertIsNone(pool_pair([2.,1.],['a',' a ']))
    def test_block_rotation(self):
        replay=load(E/'replay-schedule.json');idx=load(E/'replay-index.json');self.assertEqual(len({x['key'] for x in idx}),112)
        from collections import Counter
        x=Counter(z['key'] for z in replay);self.assertEqual(Counter(x.values()),{11:67,12:45})
        for i in range(0,1277,112):
            ks=[s['key'] for s in replay[i:i+112]];self.assertEqual(len(ks),len(set(ks)))
    def test_paired_zero_floor(self):
        ci=gain_interval([True,False],[True,False]);self.assertEqual(ci,(0.,0.))
if __name__=='__main__':unittest.main(verbosity=2)
