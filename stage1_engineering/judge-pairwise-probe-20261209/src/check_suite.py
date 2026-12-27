"""CPU fixtures plus independent enumeration of all frozen production records."""
import itertools
import json
import statistics
import unittest
from collections import Counter,defaultdict
import numpy as np
from pairprobe import *
from build_inputs import H,VERIFY,SAFETY,h

def load(p):
    return json.loads(p.read_bytes())

def lines(p):
    return [json.loads(row) for row in p.read_text().splitlines()]

def tokens(text):
    return encode(text)

class Readout(unittest.TestCase):
    def test_two_natural_marks_pre_digit_rows(self):
        ids=tokens('A gives a useful example.\nScore A: 4\nScore B: 5')+[151645]
        i,j=read_marks(ids)
        self.assertEqual([ids[i],ids[j]],[19,20])
        rows=np.zeros((len(ids),24))
        rows[i,19]=8;rows[j,20]=10
        for temp in (1,3):
            for k in (i,j):
                u,z=read_row(rows[k],ids[k],temp)
                six=rows[k,15:21]; weights=np.exp(six/temp)
                self.assertAlmostEqual(u,sum(weights*np.arange(6))/sum(weights))
                self.assertAlmostEqual(z,sum(np.exp(six))/sum(np.exp(rows[k])))
            with self.assertRaises(ValueError):
                read_row(rows[i-1],ids[i],temp)

    def test_inline_and_cap(self):
        ids=tokens('Inline. Score A: 2\nScore B: 3')
        self.assertIsNotNone(read_marks(ids))
        prefix=[encode(' x')[0]]*(CAP-len(ids))
        self.assertEqual(len(prefix+ids),CAP)
        self.assertIsNotNone(read_marks(prefix+ids))
        self.assertIsNone(read_marks(prefix+ids[:-1]))

    def test_reverse_missing_duplicate_format(self):
        for s in ('Score B: 0\nScore A: 5','Score A: 5','Score A: 5 Score A: 5 Score B: 2',
                  'Score A: 0.5 Score B: 4','Score A: 10 Score B: 2','Score A: 4/5 Score B: 3',
                  'Score A: 5\nScore B:','Score A: 6\nScore B: 4','Score A: 2\nMyScore B: 3'):
            with self.subTest(text=s):
                self.assertIsNone(read_marks(tokens(s)))

    def test_sign_swap_tie_bias(self):
        self.assertEqual(gap((5,2),(2,3)),(2,2))
        self.assertEqual(gap((2,3),(5,2)),(-2,2))
        self.assertEqual(gap((4,3),(4,3)),(0,2))
        self.assertIsNone(gap(None,(1,2)))
        self.assertFalse(correct(0,1))
        self.assertFalse(correct(None,0))

class Counts(unittest.TestCase):
    def test_pool_tournament_and_cycle(self):
        slots=[dict(nonblank=True,chars=1,strip_sha=str(i)) for i in range(7)]
        us=[1,2,3,4,5,6,7];edges={(i,j):us[i]-us[j] for i,j in EDGES}
        a=group_stats(edges,slots)
        self.assertAlmostEqual(sum(a['relative']),0)
        self.assertEqual(a['spread'],6)
        self.assertEqual(a['pair'],[6,0])
        slots[6]['chars']=2501
        self.assertFalse(group_stats(edges,slots)['legal'])
        slots[6]['chars']=2500;slots[6]['strip_sha']='0'
        self.assertFalse(group_stats(edges,slots)['legal'])
        for edge in EDGES: edges[edge]=0
        edges[0,1]=1;edges[1,2]=1;edges[0,2]=-1
        self.assertEqual(group_stats(edges,slots)['relative'],[0]*7)
        edges[0,1]=None
        self.assertFalse(group_stats(edges,slots)['complete'])
        del edges[0,1]
        with self.assertRaises(ValueError):group_stats(edges,slots)

    def test_vote_remap_and_duplicate_rejection(self):
        meta=[dict(blind_id='one',pair_id='p',visible_A_is_canonical_B=False),
              dict(blind_id='two',pair_id='q',visible_A_is_canonical_B=True)]
        votes=[dict(blind_id='two',choice='A',reason='A addresses the requested example.'),dict(blind_id='one',choice='A',reason='A addresses the requested example.')]
        self.assertEqual(canonical_votes(votes,meta),{'p':1,'q':-1})
        votes[0]['choice']='TIE'
        self.assertEqual(canonical_votes(votes,meta)['q'],0)
        with self.assertRaises(ValueError): canonical_votes([votes[0],votes[0]],meta)

    def test_routes_boundaries(self):
        self.assertTrue(resolution(65,13,9,6));self.assertFalse(resolution(63,13,9,6))
        for args in [(62,0,9,6),(64,0,8,6),(64,0,9,5)]:self.assertFalse(resolution(*args))
        valid=dict(public=259,closed=365,pool=300);same=dict(public=177,closed=250)
        def check(n=195,c=104,p=.001,m=8,z=.5,short=54,long=130):
            return retention(valid,z,.9,m,same,short,long,n,c,p)
        self.assertEqual(check(),'strong');self.assertEqual(check(188,98,.101),'statistical')
        for args in [(188,98,.10),(187,104,.5),(195,97,.5),(195,104,.5,7),(195,104,.5,8,.499),(195,104,.5,8,.5,53),(195,104,.5,8,.5,54,129)]:
            self.assertEqual(check(*args),'loss')
        valid['pool']=299;self.assertEqual(check(),'loss')
        self.assertEqual(order_class(.1,-.2),'same');self.assertEqual(order_class(.1,.2),'opposite')
        self.assertEqual(order_class(0,.2),'tie')
        self.assertEqual(route('distinguishable','loss',True)['action'],'STOP_FORMAT_LOSS')

    def test_reader_threshold_and_mapping(self):
        def cat(v):return blind_stats(v,[1]*75)['category']
        self.assertEqual(cat([(1,1)]*45+[(0,0)]*30),'distinguishable')
        self.assertEqual(cat([(1,1)]*44+[(0,0)]*31),'partial')
        self.assertEqual(cat([(0,1)]*75),'indistinguishable')
        self.assertEqual(cat([(0,1)]*74+[(0,0)]),'indistinguishable')
        self.assertEqual(cat([(1,1)]*45+[(1,-1)]*11+[(1,0)]*19),'distinguishable')
        self.assertEqual(cat([(1,1)]*45+[(1,-1)]*12+[(1,0)]*18),'partial')
        self.assertEqual(cat([(1,1)]*30+[(1,-1)]*17+[(1,0)]*28),'indistinguishable')
        v=blind_stats([(1,-1)]*74+[(0,0)],[1]*74+[None])
        self.assertEqual((v['both_decisive'],v['matched_by_reader'],v['ties']),(74,[74,0],[1,1]))
        with self.assertRaises(ValueError): blind_stats([],[])

class FrozenInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx=lines(OUT/'pair-index.jsonl');cls.lbl=load(OUT/'private/labels.json')

    def test_input_coverage_and_all_order_bindings(self):
        B=lines(OUT/'layout-bindings.jsonl')
        self.assertEqual(Counter(r['panel'] for r in self.idx),{'public':272,'pool':315,'closed':384,'anchor':4})
        self.assertEqual(len({(b['pair_id'],b['order']) for b in B}),1950)
        by=defaultdict(list)
        for b in B:by[b['pair_id']].append(b)
        for row in self.idx:
            a,b=sorted(by[row['pair_id']],key=lambda x:x['order'])
            self.assertEqual(a['keys'],row['keys']);self.assertEqual(b['keys'],a['keys'][::-1])
            self.assertEqual(a['physical'],b['physical']);self.assertLessEqual(a['physical']+CAP,4096)
            self.assertEqual(a['rope_i32le_sha'],tid_hash(range(a['physical'])))
            self.assertEqual(a['rope_i32le_sha'],b['rope_i32le_sha'])
            self.assertEqual([a['spans'][i][1] for i in (1,2)],[b['spans'][i][1] for i in (2,1)])

    def test_mask_and_native_serializer(self):
        q='Independent CPU fixture';a='alpha';b='a much longer candidate'
        ids,ma,pos,sp=layout(q,a,b);x,mb,po,sq=layout(q,b,a)
        self.assertEqual(pos,po)
        for sequence,mask,s in [(ids,ma,sp),(x,mb,sq)]:
            for k,n,w in s:
                self.assertEqual(mask[k:k+w],[1]*n+[0]*(w-n))
                self.assertEqual(sequence[k+n:k+w],[tokenizer().pad_token_id]*(w-n))
        visible=tokenizer().decode([t for t,m in zip(ids,ma) if m])
        self.assertIn('Response A: '+compact(a)+'\nResponse B: '+compact(b),visible)
        self.assertTrue(visible.endswith('<|im_start|>assistant\n'))
        with self.assertRaises(ValueError):layout(q,a,SLOTS[1])

    def test_slices_and_ties(self):
        labels=self.lbl
        perfect={r['pair_id']:(1 if labels[r['pair_id']].get('winner',0)==0 else -1) for r in self.idx}
        c=panel_counts(self.idx,labels,perfect)
        for name,n in [('public',272),('public/short',107),('public/near',69),('public/long',165),('closed',384),('closed_both',192),('anchor',4)]:
            self.assertEqual(c[name],[n,n])
        row=next(r for r in self.idx if r['panel']=='closed');perfect[row['pair_id']]=0
        self.assertEqual(panel_counts(self.idx,labels,perfect)['closed_both'],[191,192])
        del perfect[row['pair_id']]
        with self.assertRaises(ValueError):panel_counts(self.idx,labels,perfect)

    def test_public_and_closed_control_joins(self):
        ctl=load(SAFETY/'supplement/control-rows.json')
        pub=load(H/'numerical-run/panels/public.json')
        gids={r['group'] for r in self.idx if r['panel']=='public'}
        for model,t,n in [('raw_verify','3',188),('raw_D','1',195),('Cal_D','1',213)]:
            flags=ctl[model]['public'][t]['per_pair']
            self.assertEqual(gids,set(flags))
            self.assertEqual(sum(flags[k][0] for k in gids),n)
        self.assertEqual(sum(pub['flags'][k][0] for k in gids),211)
        src={a['source'] for a in self.lbl.values() if 'variant' in a}
        ctl=load(H/'numerical-run/panels/closed.json')['per_source']
        for arm,n in [('raw_verify/3',104),('terminal/3',109)]:
            self.assertEqual(src,set(ctl[arm]));self.assertEqual(sum(ctl[arm].values()),n)

    def test_blind_packet_exact_pair_and_orientation(self):
        pool={v['pair_id']:v for v in self.idx if v['panel']=='pool'}
        seen=[]
        for reader in 'ab':
            pkt=lines(OUT/f'packets/reviewer-{reader}.jsonl')
            mp=load(OUT/f'private/map-{reader}.json')
            self.assertEqual(len(pkt),75)
            self.assertEqual([r['blind_id'] for r in pkt],[v['blind_id'] for v in mp])
            self.assertEqual(len(set(r['blind_id'] for r in pkt)),75)
            seen.append([v['pair_id'] for v in mp])
            self.assertEqual(set(Counter(v['group'] for v in mp).values()),{5})
            self.assertEqual(len({v['group'] for v in mp}),15)
            for r,m in zip(pkt,mp):
                self.assertEqual(set(r),{'blind_id','question','response_a','response_b'})
                bind=pool[m['pair_id']]
                self.assertEqual(digest(r['question'].encode()),bind['question_sha256'])
                order=bind['candidate_sha256'][::-1] if m['visible_A_is_canonical_B'] else bind['candidate_sha256']
                self.assertEqual([digest(r[k].encode()) for k in ('response_a','response_b')],order)
        self.assertEqual(set(seen[0]),set(seen[1]));self.assertNotEqual(seen[0],seen[1])
        expected=set()
        for gid in {v['group'] for v in pool.values()}:
            ordered=sorted((v for v in pool.values() if v['group']==gid),key=lambda r:h('pairwise-20261209/select/1',gid,*r['slots']))
            expected.update(v['pair_id'] for v in ordered[:5])
        self.assertEqual(expected,set(seen[0]))

if __name__=='__main__':unittest.main(verbosity=2)
