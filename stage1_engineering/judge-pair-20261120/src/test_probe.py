import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from probe import decide,token_input
from instrument import gates
from coverage import pair_keys
from measure import length_equal
import math

def obs(x,y):
    a=1/(1+math.exp(y-x))
    return dict(label_logits=[x,y],prob=[a,1-a])

class ProbeTests(unittest.TestCase):
    def test_reversal_tracks_raw_in_second_position(self):
        d=decide(obs(1,0),obs(5,0))
        self.assertLess(d['p_raw'],.5)
        self.assertEqual(d['choice'],'lc')
        self.assertFalse(d['exact_tie'])
    def test_exact_tie_returns_raw(self):
        d=decide(obs(5,2),obs(4,1))
        self.assertTrue(d['exact_tie'])
        self.assertEqual(d['choice'],'raw')
    def test_saturated_non_tie_uses_exact_log_odds(self):
        d=decide(obs(42,0),obs(43,0))
        self.assertEqual(d['p_raw'],.5)
        self.assertFalse(d['exact_tie'])
        self.assertEqual(d['choice'],'lc')
    def test_no_position_bias_in_aggregated_constant_choice(self):
        a,b=obs(1,0),obs(0,3)
        self.assertAlmostEqual(decide(a,b)['p_raw']+decide(b,a)['p_raw'],1)
        self.assertEqual(decide(a,b)['choice'],'raw')
    def test_mean_and_worst_Z_independent(self):
        repeat=list(range(10))
        self.assertFalse(all(gates([1.]*315+[.49],repeat,repeat).values()))
        self.assertFalse(all(gates([.89]*316,repeat,repeat).values()))
        self.assertTrue(all(gates([1.]*315+[.5],repeat,repeat).values()))
    def test_missing_repeat_or_direction_fails(self):
        repeat=list(range(10))
        self.assertFalse(all(gates([1.]*316,repeat[:-1],repeat).values()))
        self.assertFalse(all(gates([1.]*315,repeat,repeat).values()))
    def test_direct_cache_swapped_and_identity_zero(self):
        self.assertEqual(pair_keys('Q',' x ','x'),[])
        self.assertEqual(pair_keys('Q','x','y'),list(reversed(pair_keys('Q','y','x'))))
        self.assertNotEqual(pair_keys('Q','x','y'),pair_keys('q','x','y'))
    def test_equal_denominator_is_comparator(self):
        self.assertTrue(length_equal(80,100))
        self.assertFalse(length_equal(100,80))
        self.assertFalse(length_equal(0,0))
    def test_split_label_is_invalid(self):
        class Tok:
            bos_token_id=1
            def encode(self,s,add_special_tokens=True):return [2,3] if not add_special_tokens else [1,6]
            def decode(self,ids):return 'A'
        with self.assertRaisesRegex(ValueError,'one-token'):
            token_input(Tok(),'x')

if __name__=='__main__':
    unittest.main(verbosity=2)
