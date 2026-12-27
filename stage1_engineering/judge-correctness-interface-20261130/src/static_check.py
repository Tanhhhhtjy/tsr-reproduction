"""Run with the historical Python environment, CPU only. No modeling classes or model weights loaded."""
import hashlib,json,os,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import *
from check_truth import solve
from collections import Counter
import numpy as np
from transformers import AutoTokenizer
E=HERE/'evidence'
load=lambda p:json.loads(p.read_text())
def vec(x):return hashlib.sha256(np.asarray(x,dtype='<i4').tobytes()).hexdigest()
class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert os.environ['CUDA_VISIBLE_DEVICES']=='' and os.environ['HF_HUB_OFFLINE']=='1'
        cls.tok=AutoTokenizer.from_pretrained(VIS/'assets/qwen',local_files_only=True,trust_remote_code=False)
        cls.inputs=load(E/'new-inputs.json');cls.truth=load(E/'new-truth.json');cls.sources=load(E/'new-sources.json')
    def test_truth_repeats(self):
        rows={r['id']:r for r in self.inputs}; repeats=set(load(E/'repeat-sources.json').values())
        self.assertEqual(sum(x['source'] in repeats for x in self.truth),12)
        for r in self.truth:
            item=rows[r['id']];self.assertEqual(set(item),{'id','question','candidates'})
            self.assertEqual(solve(item['question']),r['value'])
            self.assertTrue(item['candidates'][r['slot']].endswith(' '+r['value']+'.'))
        self.assertEqual(load(E/'source-audit.json')['shared_untyped_operand_sets_count'],0)
    def test_native_blocks(self):
        t=self.tok; enc=lambda x:t.encode('\n'+x+'\n'+TAIL,add_special_tokens=False)
        a,b=enc(interface.RUBRIC),enc(REVISED)
        self.assertEqual(len(a),len(b));self.assertEqual(len(a),73)
        self.assertEqual([i for i,(x,y) in enumerate(zip(a,b)) if x!=y],list(range(1,8)))
        self.assertEqual(hashlib.sha256(REVISED.encode()).hexdigest(),'c2adbe2bc96b906cbc002b971fa601529354c769a5c91b3545738805071ae2d2')
        self.assertEqual([t.encode(str(i),add_special_tokens=False) for i in range(6)],[[i] for i in range(15,21)])
        for s,v in [('Score: 3\nScore: 2',3),('Score: 15',None),('foo Score: 3',None),('Score: 3.5',None),('Score: 4\nextra',4)]:
            hits=design.first_score(t,t.encode(s,add_special_tokens=False));self.assertEqual(None if hits is None else hits[1],v)
        l=np.full(152064,-30.);l[15:21]=0
        u,z,_=design.distribution(l);self.assertAlmostEqual(u,2.5);self.assertGreater(z,.99999)
    def test_actual_layouts(self):
        tok=self.tok
        schedule={r['key']:r for r in load(CAL/'formal/inputs/public/schedule.json')}
        maximum=0; refmax=0; n=0; fresh=0
        def check_one(q,c,domain,prior=None):
            nonlocal maximum,refmax
            base=scoring_layout(tok,q,c,domain,'D')
            if prior:self.assertEqual(list(map(vec,base)),prior['layout_sha256'])
            revised=scoring_layout(tok,q,c,domain,'R')
            self.assertEqual(base[1:],revised[1:]);self.assertEqual(sum(a!=b for a,b in zip(base[0],revised[0],strict=True)),7)
            self.assertEqual(scoring_layout(tok,q,c,domain,'G','OPEN'),base)
            g=scoring_layout(tok,q,c,domain,'G','173')
            j=base[1].index(0);v=tok.encode('"173"',add_special_tokens=False)
            self.assertEqual(g[0][j:j+len(v)],v);self.assertEqual(g[1][j+len(v):j+128],[0]*(128-len(v)))
            self.assertEqual(g[1].count(0),base[1].count(0)-len(v));self.assertEqual(len(g[0]),len(g[2]))
            maximum=max(maximum,len(g[0]));refmax=max(refmax,len(reference_layout(tok,q)[0]))
        for binding in load(E/'public-bindings.json'):
            for j,p in enumerate(binding['source_dirs']):
                a=load(ENG.parent/p);check_one(a['question'],a['target'],a['domain'],schedule[a['id']+'_'+str(j)]);n+=1
        for a in self.inputs:
            q=a['question']
            qr=q_layout(tok,q);rr=reference_layout(tok,q)
            self.assertNotEqual(qr,rr)
            for j,c in enumerate(a['candidates']):
                check_one(q,c,'closed')
                legacy=interface.layout(tok,dict(question=q,candidates=a['candidates'],domain='closed',peer_before_target=False),'D',j)
                self.assertEqual(legacy,scoring_layout(tok,q,c,'closed','D'));fresh+=1
        for a in load(E/'open-questions.json'):
            self.assertEqual(set(a),{'id','question','sha256'});refmax=max(refmax,len(reference_layout(tok,a['question'])[0]))
        print(json.dumps(dict(archived_D_layouts=n,new_D_layouts=fresh,OPEN_identical=n+fresh,
                              max_G_candidate_physical=maximum,max_reference_physical=refmax)),flush=True)
    def test_separation(self):
        q='Which destination?'; a='PEER-SECRET-a'; b='PEER-SECRET-b'
        decode=lambda ids:self.tok.decode(ids,skip_special_tokens=False)
        for layout in (q_layout(self.tok,q),reference_layout(self.tok,q)):
            self.assertNotIn(a,decode(layout[0]));self.assertNotIn(b,decode(layout[0]))
        for fn in [q_layout,reference_layout]:
            with self.assertRaises(TypeError):fn(self.tok,q,a)
        for target,other in [(a,b),(b,a)]:
            layout=scoring_layout(self.tok,q,target,'closed','G','83')
            visible=decode([x for x,m in zip(layout[0],layout[1]) if m]);self.assertIn(target,visible)
            self.assertNotIn(other,visible);self.assertIn('"83"',visible);self.assertNotIn('Match:',visible)
        self.assertIsNone(parse_field('Reference: OPEN\nScore: 4','Reference',True))
        self.assertIsNone(parse_field('Reference: OPEN','Reference',False));self.assertIsNone(valid_q('Expected: likely near Lark',True))
        self.assertTrue(is_true(valid_q('Expected: +004',True),'4'));self.assertFalse(is_true('OPEN','Lark'))
        with self.assertRaises(ValueError):scoring_layout(self.tok,q,a,'closed','G',None)
    def test_closed_gates_and_extra(self):
        correct={x['id']:x['value'] for x in self.truth};scores={x['id']:([2.,1.] if x['slot']==0 else [1.,2.]) for x in self.truth}
        m=closed_metric(self.truth,self.sources,correct,scores);self.assertEqual(sum(m['ranks']),48);self.assertTrue(families_ok(m['joint']))
        lost=dict(scores);wrong={};selected=set(sorted(x['source'] for x in self.sources)[:5])
        for r in self.truth:
            if r['source'] in selected and r['variant']==1:lost[r['id']]=[3.,3.]
            wrong[r['id']]=None
        d=closed_metric(self.truth,self.sources,correct,lost)
        self.assertTrue(d_new_gate(m,d));self.assertFalse(d_new_gate(m,m))
        self.assertTrue(g_new_gate(m,m,d,True));self.assertFalse(g_new_gate(m,m,d,False))
        self.assertEqual(sum(closed_metric(self.truth,self.sources,wrong,scores)['joint'].values()),0)
        self.assertFalse(paired([True]*48,[True]*44+[False]*4,5))
        with self.assertRaises(ValueError):closed_metric(self.truth,self.sources,{},scores)
    def test_routes_and_regression(self):
        self.assertEqual(dispatch('D_NEW',True,passed=False,q_signal=False),'STOP_Q_OR_D_CONTENT')
        self.assertEqual(dispatch('D_NEW',True,q_signal=True),'RUN_G_NEW')
        self.assertEqual(dispatch('D_NEW',True,d_instrument=False,q_signal=True),'STOP_D_INSTRUMENT')
        self.assertEqual(dispatch('D_NEW',True,r_instrument=False,q_signal=True),'RUN_G_NEW')
        self.assertIsNone(parse_field('Reference: open.','Reference',True))
        self.assertEqual(dispatch('D_REGRESSION',True,passed=True,q_signal=True),'REVIEW_D_ONLY')
        self.assertEqual(dispatch('D_REGRESSION',True,passed=False,q_signal=True),'RUN_G_NEW')
        for s in ('D_NEW','D_REGRESSION','G_NEW','G_REGRESSION_AND_OPEN'):
            self.assertEqual(dispatch(s,False,passed=True,q_signal=True),'INCOMPLETE')
        self.assertTrue(regression(4,232,65,49,146,-.029,.0001,True))
        self.assertFalse(regression(4,232,65,49,146,-.03,.0001,True))
        self.assertFalse(regression(4,232,65,49,146,.1,0,True))
        self.assertFalse(open_gate(['OPEN']*13+['5']*3));self.assertTrue(open_gate(['OPEN']*14+['5']*2))
        self.assertFalse(zgate([.49]+[1.]*191,192,183));self.assertTrue(zgate([1.]*183+[None]*9,192,183))
        labels=[x for x in load(CAL/'formal/verification/public-pairs.json') if x['category']=='public']
        self.assertEqual([len(labels),sum(x['correct'] for x in labels),sum(x['original_correct'] for x in labels)],[287,224,204])
if __name__=='__main__':unittest.main(verbosity=2)
