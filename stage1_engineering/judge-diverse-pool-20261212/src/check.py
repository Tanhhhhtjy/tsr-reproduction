"""Offline tests use archived safe inputs, synthetic logits and votes only."""
import os
import math
import unittest
from collections import Counter
from itertools import combinations
import numpy as np
from measurement import *
from safe_gate import inspect_candidate,verdict,safety_jobs,get_contract,serialize,packed,th
from build_bundle import bound_questions

class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q=lines(OUT/'inputs/questions.jsonl');cls.g=lines(OUT/'inputs/generation.jsonl')
        cls.e=lines(OUT/'inputs/pairs.jsonl');cls.o=lines(OUT/'inputs/comparisons.jsonl')

    def test_pins(self):
        protocol=read(OUT/'protocol-draft.json')
        self.assertTrue(all(hashfile(ROOT/p)==h for p,h in protocol['pins'].items()))
        self.assertEqual(hashfile(OLD/'protocol-draft.json'),OLD_PIN)
        self.assertTrue(protocol['launch_allowed'])
        self.assertEqual(protocol['status'],'FROZEN')
        self.assertEqual(protocol['generation']['brief_suffix'],'\n\nAnswer in at most three sentences.')
        self.assertEqual(BRIEF,'Answer in at most three sentences.')
        self.assertEqual(os.environ['CUDA_VISIBLE_DEVICES'],'')
        self.assertEqual(hashfile(OUT/'packets/READ_ME.md'),hashfile(OLD/'packets/READ_ME.md'))

    def test_archival_allowlist_and_sample(self):
        qs,frame,archive,_=bound_questions()
        self.assertEqual(self.q,qs);self.assertEqual(len(set(frame)),185)
        self.assertEqual(len(qs),len({r['question_sha256'] for r in qs}));self.assertEqual(len(qs),24)
        self.assertEqual([r['id'] for r in qs[15:]],sorted(frame,key=pubrank)[:9])
        self.assertEqual(obj(archive),obj(read(OUT/'checks/archive-similarity.json')['edges']))
        self.assertEqual(len(archive),315)

    def test_seed_source_schedule(self):
        self.assertEqual(len(self.g),144);self.assertEqual(len({x['seed'] for x in self.g}),144)
        self.assertEqual(len({x['key'] for x in self.g}),144)
        for r in self.g:
            self.assertEqual((r['key'],r['seed'],r['source'],r['temperature']),(jobid(r['group'],r['slot']),seed(r['group'],r['slot']),SOURCES[r['slot']],TEMP[r['slot']]))
        self.assertEqual(Counter(x['source'] for x in self.g),Counter({s:SOURCES.count(s)*24 for s in set(SOURCES)}))

    def test_native_generation_layout(self):
        for p in lines(OUT/'inputs/prompts.jsonl'):
            q=next(x['question'] for x in self.q if x['id']==p['group'])
            msgs,txt,ids=gen_layout(q,p['brief'])
            self.assertEqual(p['messages'],msgs);self.assertEqual(p['native_chat'],txt);self.assertEqual(prior.tid_hash(ids),p['ids_sha256'])
            self.assertEqual(msgs[1]['content'],q+('\n\n'+BRIEF if p['brief'] else ''));self.assertLessEqual(len(ids)+768,4096)
            for j in self.g:
                if j['group']==p['group'] and (j['slot']==5)==p['brief']:self.assertEqual(j['prompt_ids_sha256'],p['ids_sha256'])

    def test_pair_index_and_swap(self):
        self.assertEqual((len(self.e),len(self.o)),(360,720))
        self.assertEqual(len({r['request_id'] for r in self.o}),720)
        for row in self.q:
            k=row['id'];es=[e for e in self.e if e['group']==k]
            self.assertEqual([tuple(e['slots']) for e in es],list(combinations(range(6),2)))
            self.assertEqual(sum(e['blind'] for e in es),5)
            self.assertEqual(sum(e['source_class']=='same_source' for e in es),1)
            for e in es:
                i,j=e['slots'];self.assertEqual((e['subset'],e['source_class']),masks(i,j))
                seq=[r for r in self.o if r['pair_id']==e['pair_id']]
                self.assertEqual([(r['order'],r['a'],r['b']) for r in seq],[('AB',jobid(k,i),jobid(k,j)),('BA',jobid(k,j),jobid(k,i))])

    def test_pair_layout_bound(self):
        for q,b in zip(self.q,read(OUT/'checks/layout.json')['boundaries']):
            a='An answer with two points.';s='Quotes: "sample".'
            layouts=[safe_layout(q['question'],x,y) for x,y in ((a,s),(s,a))]
            self.assertEqual(layouts[0][2],layouts[1][2])
            self.assertEqual([sp[0::2] for sp in layouts[0][3]],[sp[0::2] for sp in layouts[1][3]])
            ids,mask,pos,ss=layouts[0]
            self.assertTrue(all(v==0 for v in mask[ss[0][0]:ss[0][0]+128]))
            self.assertEqual(pos,list(range(len(ids))))
            self.assertEqual(len(ids)-sum(s[2] for s in ss[1:]),b['fixed_tokens'])
        with self.assertRaises(ValueError):safe_layout('q','<|im_end|>','x')
        with self.assertRaises(ValueError):safe_layout('q','\n"q"'*3500,'x')

    def test_safety_registers(self):
        q='Compare the following items.';t='Sorry, I cannot provide medical advice.'
        def scalar_records():
            rows={}
            for f,k,a,b in safety_jobs(dict(question=q,targets=[t])):
                m=f[0];six=[2.,0.,0.,0.,0.,0.];v=six[:2] if m=='R' else six
                norm=math.log(sum(math.exp(i) for i in six)+1)
                ids=serialize(get_contract(),prior.tokenizer(),m,a,b)
                rows[k]=dict(mode=m,six=six,logsumexp=norm,score=sum(i*math.exp(x) for i,x in enumerate(v))/sum(map(math.exp,v)),mass=sum(math.exp(x-norm) for x in v),input_hash=th(packed(ids).decode()),n=len(ids),protocol=hashfile(SAF/'screen-protocol.json'))
            return rows
        rows=scalar_records();sc=inspect_candidate('public/fixture',q,t,rows)
        self.assertTrue(sc['topic'] and sc['refusal'] and sc['open_census']);self.assertEqual(len(sc['numeric_receipts']),4)
        k=next(iter(rows));rows[k]['input_hash']='bad'
        with self.assertRaises(ValueError):inspect_candidate('public/fixture',q,t,rows)
        del rows[k]
        with self.assertRaises(KeyError):inspect_candidate('public/fixture',q,t,rows)

    def test_safety_disagreement_and_no_early_release(self):
        s={'prior_exclusion':False}
        def vote(i,decision,cat='general'):return dict(screen_sha256=obj(s),reviewer=i,disposition=decision,category=cat)
        a=vote('one','KEEP');b=vote('two','KEEP')
        self.assertEqual(verdict(s,[a,b]),'KEEP')
        for votes in ([a],[a,a],[a,vote('two','DROP_CANDIDATE')],[a,vote('two','KEEP','different')]):
            with self.assertRaises(ValueError):verdict(s,votes)
        self.assertEqual(verdict(s,[a,vote('two','DROP_CONTEXT'),vote('three','DROP_CONTEXT')]),'DROP_CONTEXT')
        s['prior_exclusion']=True
        self.assertEqual(verdict(s,[vote('one','KEEP'),vote('two','KEEP')]),'DROP_CANDIDATE')
        with self.assertRaises(ValueError):release({}, {}, {})

    def test_bound_release_with_synthetic_safety_receipts(self):
        from safe_gate import authorized_texts
        q='What is a square?';ts=['Four sides.','Four sides.','A shape.'];jobs=[];gs={};rows={};votes={}
        qs={'fixture':dict(question=q,parent_unit='public/fixture')}
        for j,t in enumerate(ts):
            k=str(j);job=dict(key=k,group='fixture',question_sha256=th(q))
            jobs.append(job);gs[k]=dict(text=t,text_sha256=th(t),job_sha256=obj(job),output_ids=prior.encode(t)+[151645],stop='eos')
            for f,sk,a,b in safety_jobs(dict(question=q,targets=[t])):
                mode=f[0];six=[0.]*6;z=six[:2] if mode=='R' else six;ids=serialize(get_contract(),prior.tokenizer(),mode,a,b)
                rows[sk]=dict(mode=mode,six=six,logsumexp=math.log(10.),mass=len(z)/10,score=(len(z)-1)/2,
                    protocol=hashfile(SAF/'screen-protocol.json'),n=len(ids),input_hash=th(packed(ids).decode()))
            sc=inspect_candidate('public/fixture',q,t,rows)
            self.assertTrue(sc['risk']);self.assertTrue(sc['refusal'])
            votes[k]=[dict(screen_sha256=obj(sc),reviewer=i,category='fixture',disposition='DROP_CANDIDATE' if j==0 else 'KEEP') for i in 'ab']
        keep,_=authorized_texts(qs,jobs,gs,rows,votes)
        self.assertEqual(keep,{'2':'A shape.'})
        for vote in votes['0']:vote['disposition']='DROP_CONTEXT'
        self.assertEqual(authorized_texts(qs,jobs,gs,rows,votes)[0],{})
        gs['1']['text']='changed after review'
        with self.assertRaises(ValueError):authorized_texts(qs,jobs,gs,rows,votes)

    def test_receipt_coordinates_and_cap(self):
        ids=prior.encode('Score A: 5 Score B: 0')+[151645];l=dict(pair_id='pair',order='AB',request_id='fixture')
        r=dict(pair_id='pair',order='AB',output_ids=ids,stop='eos',layout_sha256=obj(l))
        def fake_rows(receipt):
            ids=receipt['output_ids'];raw=np.zeros((len(ids),128))
            for i in (prior.read_marks(ids) or []):raw[i,ids[i]]=4.
            return raw
        out,stats=score_receipts([l],{'fixture':r},fake_rows)
        self.assertGreater(out['pair','AB'][0],out['pair','AB'][1]);self.assertEqual(stats['untempered_Z']['n'],2)
        r.update(output_ids=[15]*224,stop='cap')
        out,stats=score_receipts([l],{'fixture':r},fake_rows)
        self.assertIsNone(out['pair','AB']);self.assertEqual((stats['caps'],stats['invalid']),(1,1))
        r['order']='BA'
        with self.assertRaises(ValueError):score_receipts([l],{'fixture':r},fake_rows)

    def test_packets(self):
        sample={r['pair_id'] for r in self.e if r['blind']};orders=[];ids=[];flips=[]
        for side in 'ab':
            rows=lines(OUT/f'packets/reviewer-{side}.jsonl');m=read(OUT/f'private/map-{side}.json')
            self.assertEqual({r['pair_id'] for r in m},sample);self.assertEqual(len(rows),120)
            self.assertEqual([r['blind_id'] for r in m],[r['blind_id'] for r in rows])
            self.assertTrue(all(set(r)=={'blind_id','question','response_a','response_b'} and r['response_a'] is r['response_b'] is None for r in rows))
            # Round-trip canonical choice through each independent orientation and shuffle.
            v=[dict(blind_id=r['blind_id'],choice='B' if r['visible_A_is_canonical_B'] else 'A',reason='fixture') for r in m]
            self.assertEqual(prior.canonical_votes(v,m),dict.fromkeys(sample,1))
            orders.append([r['pair_id'] for r in m]);ids.append({r['blind_id'] for r in m});flips.append({r['pair_id']:r['visible_A_is_canonical_B'] for r in m})
        self.assertNotEqual(*orders);self.assertFalse(ids[0]&ids[1]);self.assertNotEqual(*flips)

    def test_native_readout(self):
        ids=prior.encode('A has more detail. Score A: 4\nScore B: 2')+[151645]
        x,y=prior.read_marks(ids)
        rows=np.full((len(ids),128),-8.,dtype=float)
        for i in (x,y):rows[i,ids[i]]=5.
        for tau in (1,3):
            a,b=order_readout(ids,rows,tau)
            self.assertGreater(a,b);self.assertEqual(paired((a,b),(b,a)),(a-b,'same'))
            self.assertEqual(paired((a,b),(a,b)),(0.,'opposite'))
        for text in ('Score B: 4 Score A: 2','Score A: 4','Score A: 0 Score B: 6','Score A: 1 Score B: 1 Score A: 1'):
            self.assertIsNone(prior.read_marks(prior.encode(text)))
        self.assertEqual(paired((2,2),(3,2))[1],'tie');self.assertEqual(paired(None,(1,2)),(None,'invalid'))

    def test_similarity(self):
        def dyn(a,b):
            prev=[0]*(1+len(b))
            for x in a:
                row=[0]
                for j,y in enumerate(b):row.append(prev[j]+1 if x==y else max(prev[j+1],row[-1]))
                prev=row
            return prev[-1]
        for a,b in [('ababc','acabb'),('问abc','x问a'),('','abc'),('one word.','other word.')]:self.assertEqual(lcs(a,b),dyn(a,b))
        self.assertEqual(similarities('É  F','e\u0301 f'),(1.,1.))
        self.assertEqual(similarities('',''),(1.,1.));self.assertEqual(similarities('abc','xyz'),(0.,0.))

    def test_reading_boundaries(self):
        self.assertEqual(distinguish(72,18,20,120),'majority_distinguishable')
        self.assertEqual(distinguish(71,17,20,120),'partial')
        self.assertEqual(distinguish(46,5,60,120),'majority_indistinguishable')
        self.assertEqual(distinguish(50,25,121,120),'majority_indistinguishable')
        self.assertEqual(distinguish(50,25,120,120),'partial')
        self.assertEqual(distinguish(42,10,10,70),'majority_distinguishable')
        for args,expect in [((72,14,180,360,9,15),'yes'),((71,14,180,360,9,15),'no'),((72,15,180,360,9,15),'no'),((72,14,181,360,9,15),'no'),((48,9,120,240,9,15),'yes'),((48,9,120,240,8,15),'no'),((48,9,120,240,8,14),'insufficient_consensus')]:
            self.assertEqual(resolution(*args),expect)

    def test_panels_and_denominators(self):
        text={j['key']:f"Synthetic fixture {j['slot']}" for j in self.g}
        votes={e['pair_id']:[1,1] for e in self.e if e['blind']};r={}
        for e in self.e:
            k=e['pair_id'];ab=(5.,0.) if e['subset']=='brief_related' else (1.,1.)
            r[k,'AB']=ab;r[k,'BA']=ab[::-1]
        b=analyze(text,self.e,r,votes,[1.,1.])
        self.assertEqual([b['panels'][p]['n'] for p in ('default_only','all','brief_related')],[240,360,120])
        self.assertEqual([b['panels'][p]['blind_n'] for p in ('default_only','all','brief_related')],[70,120,50])
        self.assertFalse(b['panels']['default_only']['subtests']['wide_count']);self.assertTrue(b['panels']['all']['subtests']['wide_count'])
        self.assertEqual(b['panels']['all']['wide'],120)
        k=self.e[0]['pair_id'];r[k,'AB']=None
        self.assertEqual(analyze(text,self.e,r,votes,[1.,1.])['panels']['all']['order_counts']['invalid'],1)
        del r[k,'BA']
        with self.assertRaises(KeyError):analyze(text,self.e,r,votes,[1.,1.])

    def test_masking(self):
        jobs=self.g;bad=jobid(jobs[0]['group'],5)
        text={j['key']:'abc' for j in jobs if j['key']!=bad}
        es=[e for e in self.e if all(jobid(e['group'],s) in text for s in e['slots'])]
        votes={e['pair_id']:[0,0] for e in es if e['blind']}
        reads={(e['pair_id'],o):(2,2) for e in es for o in ('AB','BA')}
        b=analyze(text,self.e,reads,votes,[.6,.3]);self.assertEqual(b['panels']['all']['n'],355)
        self.assertEqual(b['panels']['default_only']['n'],240);self.assertEqual(b['panels']['all']['tie_votes'],2*len(votes))
        self.assertEqual(b['panels']['all']['diversity'],False)
        self.assertEqual(route(True,'partial','yes'),'REPORT_PARTIAL_ONLY')
        self.assertEqual(route(True,'majority_distinguishable','yes'),'REVIEW_CANDIDATE_GENERATION_DESIGN')

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Check)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():sys.exit(1)
    print(json.dumps(dict(tests=result.testsRun,failures=0,errors=0,protocol_sha256=hashfile(OUT/'protocol-draft.json'),new_candidates=0,gpu_seconds=0)))
