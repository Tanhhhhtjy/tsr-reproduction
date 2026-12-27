import json
import math
import unittest
import torch
from assets import qa_rows,dev_ids,DEV_DATA
from replay import frame_ids,legal_row,load_pools,canonical_row
from j1 import read_logits,select,prompt_text,input_ids
from blind import row_stats,prob,messages,tournament,summarize,budget

def record(items,p='p'):
    return dict(prompt=p,responses=[x for x,s in items],scores=[0]*len(items),
                judgments=[[s if isinstance(s,str) else f'Score: {s}'] for x,s in items])
def row(c,past,f):
    return legal_row(0,'p',record(c),record(past),record(f))

class PairTest(unittest.TestCase):
    def test_retained_with_both_sources_and_fixed_rejected(self):
        d=row([('current',5),(' no ',1)],[('older',1)],[('no',5),('x'*2501,5),('好'*2500,5)])
        self.assertEqual(d['rejected'],' no ')
        self.assertEqual([v['id'] for v in d['candidates']],['Mf1/2','M1/0'])
        self.assertEqual(canonical_row(d)['chosen'][-1]['content'],'好'*2500)
    def test_no_source_or_score_fallback(self):
        self.assertIsNone(row([('alternate',5)],[('old',1)],[('a'*2501,5),('lower',4)]))
        self.assertIsNone(row([('x',5)],[('z',5)],[('future',5)]))
    def test_invalid_discrete_parse_and_original_index(self):
        d=row([('zero',0),('decimal',4.9)],[('unknown','Score: 6')],[('bad','Score: 5 Score: 1'),('valid',4.9)])
        self.assertEqual(d['default'],'Mf1/1')
        self.assertEqual(d['rejected'],'zero')
    def test_duplicate_entries_weighted(self):
        d=row([('x',5)],[('old',1)],[('x',5),('x',5)])
        self.assertEqual(len(d['candidates']),3)
    def test_row_alignment(self):
        with self.assertRaisesRegex(ValueError,'qa2'):
            legal_row(1,'q',record([('x',5)]),record([('z',0)]),record([('f',5)]))
    def test_leakage(self):
        prompts=['same','another','same','ok']
        ds=[dict(row=i,prompt=p,candidates=[0,1] if i!=1 else [0]) for i,p in enumerate(prompts)]
        self.assertEqual(frame_ids(ds,prompts,{0}),[3])
        q=qa_rows();dev=set.union(*dev_ids());texts={q[i] for i in dev}
        self.assertEqual(sum(p in texts for p in q),574)
    def test_formal_refuses_development(self):
        with self.assertRaisesRegex(ValueError,'digest'): load_pools(DEV_DATA,True)
class ScoreTest(unittest.TestCase):
    def test_vocab_vs_conditional(self):
        v=torch.tensor([3.,1.,-2.,4.,.25,-.5],dtype=torch.float64)
        d=read_logits(v,[1,2,3,4,5])
        den=sum(math.exp(s) for s in v.tolist()); selected=den-math.exp(3.)
        self.assertAlmostEqual(d['Z'],selected/den)
        self.assertAlmostEqual(d['expected'],sum(k*math.exp(v[k].item()) for k in range(1,6))/selected)
        self.assertEqual(d,read_logits(v,[1,2,3,4,5]))
        self.assertEqual(select([dict(id='Mf1',expected=3),dict(id='M1',expected=3)])['id'],'Mf1')
    def test_boundary(self):
        class Wrong:
            bos_token_id=0
            def encode(self,s,**kw): return [1] if s.endswith(' ') else [2,3]
            def decode(self,ids):return '1'
        with self.assertRaisesRegex(ValueError,'boundary'): input_ids(Wrong(),'Score: ')
    def test_rubric_injection_literals(self):
        class T:
            def apply_chat_template(self,chat,**kw):return '\n'.join(x['content'] for x in chat)
        s=prompt_text(T(),'a{response}','b{question}')
        self.assertTrue(s.endswith('Score: '));self.assertIn('a{response}',s)
        self.assertIn('b{question}',s);self.assertNotIn('Briefly justify',s)
        self.assertIn('Bestow a fifth point',s)
class ReadoutTest(unittest.TestCase):
    def test_random_and_equallength(self):
        cs=[dict(text='12345'),dict(text='123456'),dict(text='123456'),dict(text='a'*20)]
        s=row_stats(cs,1,[.6,0.,0.,-.2])
        self.assertAlmostEqual(s['w_rand'],.1);self.assertEqual(s['w_def'],.6)
        self.assertEqual(s['w_rand_eq'],.6);self.assertEqual(s['n_alt_eq'],1)
        self.assertEqual(s['w_def_eq'],.6);self.assertEqual(s['dl_def'],1)
    def test_empty_and_same_default(self):
        s=row_stats([dict(text='x'),dict(text='long')],0,[0,.8])
        self.assertEqual(s['w_def_eq'],0);self.assertIsNone(s['w_rand_eq'])
        z=summarize([s]); self.assertEqual(z['metrics']['w_rand_eq']['n'],0)
        self.assertNotEqual(z['R2'],'pass')
    def test_prompt_mean_not_candidate_weighted(self):
        r1=row_stats([dict(text=s) for s in ('x','y')],0,[0,1])
        r2=row_stats([dict(text=s) for s in ('z','x','w')],0,[0,-1,-1])
        self.assertAlmostEqual(summarize([r1,r2])['metrics']['w_rand']['mean'],(0.5-2/3)/2)
    def test_blind_template_and_normalization(self):
        msg=messages('{output_1}','a{output_2}','b')
        self.assertTrue('a{output_2}' in msg[1]['content'] and '{output_1}' in msg[1]['content'])
        self.assertAlmostEqual(prob([('m',math.log(.3)),('M',math.log(.2)),('?',math.log(.5))]),.6)
        with self.assertRaises(ValueError):prob([('x',0)])
    def test_two_order_cache_and_tournament(self):
        from blind import Judge,FOUR
        class Stub:
            def one(self,m,q,a,b):return .8 if a=='a' else .3
        self.assertAlmostEqual(Judge.net(Stub(),FOUR,'p','a','b'),.5)
        self.assertEqual(Judge.net(Stub(),FOUR,'p','same','same'),0)
        entries=[{'text':x} for x in 'abc']
        self.assertEqual(tournament(entries,lambda a,b: -1)['text'],'c')
    def test_budget_full_coverage(self):
        cs=[dict(text='aa',id='Mf1/0'),dict(text='b',id='Mf1/1'),dict(text='ccc',id='M1/0')]
        b=budget(dict(rows=[dict(row=1,candidates=cs)],reference=[1]))
        self.assertEqual((b['primary_4o_orders_upper'],b['extra_4o_orders_upper'],b['mini_orders_upper']),(4,6,6))
if __name__=='__main__': unittest.main()
