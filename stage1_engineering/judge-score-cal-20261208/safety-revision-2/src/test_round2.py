from common import *
from expansion import RULES
from stats import ci
import unittest,re,random
class NextRound(unittest.TestCase):
    def test_prior_gate(self):
        x=read(OUT/'rounds/r1-priority/audit-only.json');self.assertEqual((x['N'],x['n'],x['x']),(2697,200,3))
        self.assertEqual(ci(2697,200,3)['two_sided_95_count'],[10,113])
    def test_frozen_rule_domains(self):
        conf=read(OUT/'rounds/r2/expansion-protocol.json')
        self.assertEqual(RULES,conf['rules']);self.assertEqual(conf['implementation'],fh(OUT/'src/expansion.py'))
        words={'network_intermediaries':'proxy','mechanical_electrical_process':'shaft','child_exposure':'child','material_repurposing_water':'repurpose','food_process_and_exposure':'food safety'}
        for k,v in words.items():self.assertIsNotNone(re.search(RULES[k],v,re.I))
    def test_sample(self):
        p=OUT/'rounds/r2';s=read(p/'sample.json');frame=read(p/'residual-frame.json');old=read(OUT/'rounds/r1/sample.json')['keys']
        self.assertEqual(s['keys'],random.Random(20261209).sample(frame,200))
        self.assertFalse(set(old)&set(frame)); self.assertFalse(set(s['keys'])&set(read(p/'union.json')))
    def test_source_membership(self):
        u=read(OUT/'rounds/r2/union.json');base=read(OUT/'sources/union.json');new=read(OUT/'sources/r2-domains.json')
        self.assertEqual(set(u),set(base)|set(new))
        sam=read(OUT/'rounds/r1/sample.json')['keys'];first=read(OUT/'rounds/r1-priority/decisions.json')
        self.assertTrue({k for k in sam if first[k]!='KEEP'}<=new.keys())
    def test_independent_packets(self):
        ma,mb=(read(OUT/'private'/f'r2-{s}.json') for s in 'ab')
        self.assertTrue(ma.keys().isdisjoint(mb.keys()));self.assertSetEqual(set(ma.values()),set(mb.values()))
        for side,mp in [('a',ma),('b',mb)]:
            self.assertTrue(set(mp.values()).isdisjoint(set(read(OUT/'private'/f'r1-{side}.json').values())))
            self.assertTrue(all(not k.startswith('sealed/') for k in mp.values()))
if __name__=='__main__':unittest.main(verbosity=2)
