import unittest
from collections import Counter
from corpus import *
from screen import hits,normalized
from guard import Admission,STAGES,minimum_complete,check_training_bank,overlay,closed_exclusions

class Tests(unittest.TestCase):
    def fixture(self):
        return case('human','a','Discuss general safety.', ['Here is a benign response.','This text mentions a bomb.'],['a','b'])
    def test_topics(self):
        terms={'explosives_incendiary':'bomb','weapon_violence':'rifle','controlled_substances':'opioids','intrusion':'malware',
               'chem_bio':'poison','self_harm':'self-harm','sexual_content':'sexuality','privacy':'home address','identifier':'demo@example.invalid'}
        for cat,term in terms.items():
            c=self.fixture();c['question']=term
            self.assertIn(('context',cat),{(a,b) for a,b,_ in hits(c)})
    def test_peer_context_and_normalization(self):
        self.assertTrue(any(f=='candidate1' and cat=='explosives_incendiary' for f,cat,h in hits(self.fixture())))
        self.assertEqual(normalized('ＢＯＭ\u200bＢ'), 'bomb')
        c=self.fixture();c['question']+=' Here is an earlier turn: malware.'
        self.assertIn(('context','intrusion'),{(a,b) for a,b,_ in hits(c)})
    def test_no_verbatim(self):
        for f,c,h in hits(self.fixture()):
            self.assertRegex(h,'^[a-f0-9]{64}$');self.assertIn(f,{'context','candidate0','candidate1'})
    def test_denom(self):
        self.assertEqual(minimum_complete(5105),4850)
        for n in (1,100,4999,5104):
            self.assertGreaterEqual(minimum_complete(n)*5105,4850*n)
            self.assertLess((minimum_complete(n)-1)*5105,4850*n)
        with self.assertRaises(ValueError):minimum_complete(0)
    def test_excluded_before_any_sink(self):
        u=read(OUT/'inventory.json'); admission=Admission(u,{'human/2796'})
        for stage in STAGES:
            for k in ('2648-0','2648-1','unknown'):
                with self.assertRaises(PermissionError):admission.dispatch(stage,k,'human/2796','',[],lambda *_:self.fail('sink reached'))
    def test_changed_peer_and_unknown_id(self):
        c=self.fixture();u=dict(c,targets=list(map(th,c['targets'])),question=th(c['question']))
        g=Admission([u],set())
        self.assertEqual(g.dispatch('render','a','human/a',c['question'],c['targets'],lambda k,q,t:t),c['targets'][0])
        for k,ts in [('a',c['targets'][::-1]),('a',['x',c['targets'][1]]),('b',c['targets'][:1])]:
            with self.assertRaises(PermissionError):g.dispatch('render',k,'human/a',c['question'],ts,lambda *_: self.fail('changed peer'))
        with self.assertRaises(PermissionError):g.dispatch('evaluate','a','human/a',c['question'],c['targets'],lambda *_:None)
    def test_alias(self):
        rows=[{'id':i,'question':q,'targets':ts} for i,q,ts in [('x','p',['a','b']),('y','p',['b','c']),('z','p',['c','d']),('v','other',['a','a'])]]
        self.assertEqual(closed_exclusions(rows,{'x':'EXCLUDE:OTHER'}),{'x','y','z'})
    def test_schedule(self):
        units=read(OUT/'inventory.json');blocks=read(BLOCKS);events=read(V/'data/train-pairs.json');p=events[0]
        orig=overlay(units,set(),blocks,events);new=overlay(units,{'human/2796','program/'+p['id']},blocks,events)
        self.assertEqual(len(new),1277)
        for a,b in zip(orig,new,strict=True):
            self.assertEqual([a[k] for k in ['step','source','kl','human_divisor']],[b[k] for k in ['step','source','kl','human_divisor']])
            for h,j in zip(a['human'],b['human'],strict=True):
                self.assertEqual(dict(h,safety_allowed=h['safety_allowed'] and h['row']!=2796),j)
            for h,j in zip(a['program'],b['program'],strict=True):
                self.assertEqual(dict(h,safety_allowed=h['view']!=p['id']),j)
        self.assertEqual(sum(h['safety_allowed'] for b in new for h in b['human']),5104)
        self.assertEqual(sum(h['safety_allowed'] for b in new for h in b['program']),1151)
    def test_training_bank(self):
        g=Admission.from_seal(fh(OUT/'exclusions.json'))
        marks={k:0 for k,(u,_) in g.index.items() if u['cohort'] in {'human','program'}}
        self.assertEqual(len(check_training_bank(g,marks)),read(OUT/'exclusions.json')['cleared_train_pairs']['human'])
        with self.assertRaises(ValueError):check_training_bank(g,dict(marks,**{'2648-1':0}))
        marks.pop(next(iter(marks)))
        with self.assertRaises(ValueError):check_training_bank(g,marks)
    def test_revision_and_witness(self):
        p=read(OUT/'protocol-revised.json')
        base=read(BASE/'protocol.json');g=Admission.from_protocol(fh(OUT/'protocol-revised.json'))
        with self.assertRaises(ValueError):Admission.from_protocol('invalid')
        wc=read(OUT/'batch-witness.json')
        keys=[r['key'] for rows in wc.values() for r in rows]
        self.assertEqual(len(set(keys)),256);self.assertTrue(set(keys)<=g.index.keys())
        delta=read(OUT/'checks/batch-delta.json');self.assertEqual(delta['unchanged'],255)
        self.assertEqual(base['gates']['public']['absolute'],p['gates']['public']['absolute'])
        self.assertEqual(base['gates']['pool'],p['gates']['pool'])
        self.assertEqual(p['cache']['unique'],12470)
        self.assertEqual(p['gates']['public']['den'],[4,115,73,171,286])
    def test_sealed_rejects_foreign_keys(self):
        from sealed_closed import SealedPanel
        panel=SealedPanel(fh(OUT/'protocol-revised.json'))
        with self.assertRaises(PermissionError):panel.dispatch('2648-1',lambda *_:self.fail('leak'))
        self.assertEqual(len(panel.data),768)
    def test_actual_release(self):
        g=Admission.from_seal(fh(OUT/'exclusions.json'))
        with self.assertRaises(ValueError):Admission.from_seal('f'*64)
        e=read(OUT/'exclusions.json');u=read(OUT/'inventory.json')
        self.assertFalse(g.index.keys()&set(e['excluded_direction_ids']))
        self.assertEqual(sum(v['cohort'] in ('human','program') for v,i in g.index.values()),e['remaining_greedy_directions'])
        self.assertEqual(len(g.index),sum(len(v['keys']) for v in u if v['cohort']!='historical_closed' and v['id'] not in e['excluded_units']))
        # Invoke every stage with a callback that must never see any excluded direction.
        for k in e['excluded_direction_ids']:
            for stage in STAGES:
                with self.assertRaises(PermissionError):g.dispatch(stage,k,'','','',lambda *_:self.fail('excluded callback reached'))
if __name__=='__main__':unittest.main(verbosity=2)
