import copy
import json
import math
from pathlib import Path
import sqlite3
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cache import MODEL,billing,key,payload,receipt
from plan import make_pairs,pair_counts
from score import extra_charges,interval,summarize
from shared import ARMS,sha_text

def fixture(a,b):
    cs=[dict(id='a',text=a),dict(id='b',text=b)]
    row=dict(row=5,prompt='Q',candidates=cs)
    selection=dict(row=5,slots=[dict(id=c['id'],text_sha256=sha_text(c['text'])) for c in cs],
                   prompt_sha256=sha_text('Q'),sp=1,opponents=dict(default=0,raw_j1=1,j1_lc=0))
    return selection,row

def make(a,b):
    selection,row=fixture(a,b)
    return make_pairs([selection],[row])

def response():
    top=[['m',-.2],['M',-2.],['?',-3.],['!',-5.],['N',-5.]]
    choice=dict(index=0,message=dict(content='m'),logprobs=dict(content=[
        dict(top_logprobs=[dict(token=t,logprob=v) for t,v in top])]))
    raw=dict(choices=[choice],model=MODEL,id='cmp',usage=dict(prompt_tokens=10,completion_tokens=1,total_tokens=11,
             prompt_tokens_details=dict(cached_tokens=4)))
    reply=dict(request_id='rid',http_status=200,response=raw)
    body=dict(request_id='rid',completion_id='cmp',model=MODEL,input=10,cached_input=4,output=1,top=top)
    return reply,body

class StageB(unittest.TestCase):
    def test_same_text_strip_exact_zero_and_unicode_units(self):
        pairs,orders=make('😀',' 😀 ')
        self.assertFalse(orders)
        self.assertEqual(pairs[0]['delta_length'],2)
        self.assertTrue(all(p['same_text_zero'] and p['reverse'] is None for p in pairs))
    def test_two_orientations_exact_payload_cross_arm_dedup(self):
        pairs,orders=make('a','b')
        self.assertEqual(len(orders),2)
        f,r=pairs[0]['forward'],pairs[0]['reverse']
        self.assertEqual(orders[f],payload('Q','b','a'))
        self.assertEqual(orders[r],payload('Q','a','b'))
        self.assertNotEqual(f,r)
        self.assertEqual(pairs[2]['forward'],f)
        self.assertNotEqual(key(dict(orders[f],temperature=0)),f)
    def test_partial_hit_count(self):
        pairs,_=make('a','b')
        stats=pair_counts(pairs,{pairs[0]['reverse']})
        self.assertEqual([stats['default'][k] for k in ('one_hit','hit_directions','missing_directions')],[1,1,1])
        self.assertEqual(stats['raw_j1']['same_text_zero'],1)
    def test_wrong_row_or_slot_rejected(self):
        s,r=fixture('a','b')
        for bad in [dict(r,row=9),dict(r,prompt='q'),dict(r,candidates=r['candidates'][::-1])]:
            with self.assertRaises(ValueError):
                make_pairs([s],[bad])
    def test_raw_logprob_and_cost(self):
        raw,body=response()
        p,usage=receipt({'model':MODEL},raw,body,.00003,'rid')
        self.assertAlmostEqual(p,math.exp(-.2)/(math.exp(-.2)+math.exp(-2)))
        self.assertEqual(usage['usd'],.00003)
    def test_wrong_identity_logprobs_cost_refused(self):
        raw,body=response()
        mod=copy.deepcopy(raw)
        mod['response']['choices'][0]['logprobs']['content'][0]['top_logprobs'][0]['token']='M'
        for call in [(raw,body,.00003,'wrong'),(mod,body,.00003,'rid'),(raw,dict(body,model='wrong'),.00003,'rid'),
                     (raw,body,.00004,'rid')]:
            with self.assertRaises(ValueError):
                receipt({'model':MODEL},*call)
    def test_direction_and_length_gates(self):
        pairs,_=make('ab','ba')
        p={pairs[0]['forward']:.75,pairs[0]['reverse']:.25}
        ok,_=summarize(pairs,p,100,1000,20261121)
        self.assertEqual(ok['metrics']['default']['net']['mean'],.5)
        self.assertEqual(ok['metrics']['raw_j1']['net']['mean'],0)
        self.assertTrue(ok['development_go'])
        self.assertFalse(summarize(pairs,p,100.01,1000,20261121)[0]['development_go'])
        rev={k:1-v for k,v in p.items()}
        self.assertFalse(summarize(pairs,rev,0,1000,20261121)[0]['development_go'])
    def test_incomplete_order_cannot_produce_a_gate(self):
        pairs,_=make('a','b')
        with self.assertRaisesRegex(ValueError,'missing directional'):
            summarize(pairs,{pairs[0]['forward']:.75},0,1000,20261121)
    def test_equal_subset_empty(self):
        pairs,_=make('a','bbb')
        p={pairs[0]['forward']:.8,pairs[0]['reverse']:.2}
        summary,_=summarize(pairs,p,0,1000,20261121)
        self.assertFalse(summary['development_go'])
        self.assertEqual(summary['metrics']['default']['equal_length_net'],dict(n=0,mean=None,ci95=None))
    def test_bootstrap_prompt_units(self):
        vals=[-1.,1.]
        a,draws=interval(vals,1000,20261121)
        self.assertEqual(len(draws),1000)
        self.assertEqual((a,draws),interval(vals,1000,20261121))
        self.assertEqual(a['ci95'],[-1.,1.])
        self.assertEqual(set(draws),{-1.,0.,1.})
    def test_unresolved_charge_blocks(self):
        with sqlite3.connect(':memory:') as db:
            db.execute('create table attempts(id,key,state,receipt,unknown_usd_bound)')
            db.execute("insert into attempts values(1,'k','sent',null,.01)")
            with self.assertRaisesRegex(ValueError,'unresolved charge'):
                extra_charges(db,None,{'k'},set())
    def test_usage_integrity(self):
        raw,_=response()
        raw['response']['usage']['prompt_tokens_details']['cached_tokens']=11
        with self.assertRaises(ValueError):
            billing(raw['response'])

if __name__=='__main__':
    unittest.main(verbosity=2)
