"""Boundary and direction checks on fixed instrument rules."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from setup_probe import TARGET
from gate_instrument import evaluate

def unit(k,xy,yx):
    def order(d):
        return dict(d=d,P_Response=.1,Z_AB=.85,sentences={l:dict(identical=True) for l in 'AB'})
    D=(xy-yx)/2
    return dict(uid=str(k),orders=dict(xy=order(xy),yx=order(yx)),D=D,choice='x' if D>=0 else 'y')

class Gates(unittest.TestCase):
    def setUp(self):
        self.real=[unit(i,1,-1) for i in range(20)]
        self.controls=[unit(i,1,-1) if i%2==0 else unit(i,-1,1) for i in range(4)]
    def run_gate(self):
        return evaluate(self.real,self.controls,'ABAB')
    def test_five_token_layout(self):
        self.assertEqual([i for i,(a,b) in enumerate(zip(*TARGET)) if a!=b],[1])
        self.assertEqual([len(a) for a in TARGET],[5,5])
    def test_equal_thresholds(self):
        self.assertTrue(self.run_gate()['passed'])
    def test_prefix_denominator_counts_only_real_orders(self):
        for r in self.real[:4]:
            for o in ['xy','yx']:r['orders'][o]['P_Response']=0.
        self.assertTrue(self.run_gate()['passed'])
        self.real[4]['orders']['xy']['P_Response']=.099
        self.assertFalse(self.run_gate()['criteria']['response_prefix'])
    def test_min_and_mean_separate(self):
        for r in self.real:
            for o in ['xy','yx']:r['orders'][o]['Z_AB']=1.
        self.real[0]['orders']['xy']['Z_AB']=.49
        flags=self.run_gate()['criteria']
        self.assertFalse(flags['minimum_label_mass'])
        self.assertTrue(flags['mean_label_mass'])
        for r in self.real:
            for o in ['xy','yx']:r['orders'][o]['Z_AB']=.84
        flags=self.run_gate()['criteria']
        self.assertTrue(flags['minimum_label_mass'])
        self.assertFalse(flags['mean_label_mass'])
    def test_strict_tie_ceiling(self):
        self.real[0]=unit(0,1,1)
        self.assertFalse(self.run_gate()['criteria']['debiased_ties_below_5_percent'])
    def test_same_candidate_opposite_signs(self):
        for i in range(5):self.real[i]=unit(i,2,1)
        self.assertTrue(self.run_gate()['criteria']['order_consistency'])
        self.real[5]=unit(5,2,1)
        self.assertFalse(self.run_gate()['criteria']['order_consistency'])
    def test_90_percent_fixed_label_fails(self):
        for i in range(16):self.real[i]=unit(i,2,1)
        self.assertFalse(self.run_gate()['criteria']['label_share_below_90_percent'])
    def test_mechanical_consistency_required_even_if_D_correct(self):
        self.controls[0]=unit(0,2,1)
        report=self.run_gate()
        self.assertEqual(report['mechanical_correct'],4)
        self.assertFalse(report['criteria']['mechanical_controls'])
    def test_one_changed_repeat_fails(self):
        self.real[-1]['orders']['yx']['sentences']['B']['identical']=False
        self.assertFalse(self.run_gate()['criteria']['repeats'])
if __name__=='__main__':unittest.main(verbosity=2)
