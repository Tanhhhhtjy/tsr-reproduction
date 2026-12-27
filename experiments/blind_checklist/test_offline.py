"""No weights, network or private panels. Optional --tokenizer checks native layouts."""
import sys
from pathlib import Path
import os
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['CUDA_VISIBLE_DEVICES'] = ''
sys.path.insert(0, str(Path(__file__).resolve().parent))
import unittest
import numpy as np
import analyse
import native
import independent
from layout import entry, Interface, PROMPTS, load_tokenizer, pair, gate

TK = None
if '--tokenizer' in sys.argv:
    i = sys.argv.index('--tokenizer')
    path = Path(sys.argv[i+1])
    del sys.argv[i:i+2]
    TK = Interface(load_tokenizer(path))


class Core(unittest.TestCase):
    def test_readouts(self):
        x = np.zeros(152064)
        x[15:21] = [12, 3, 4, 2, 6, 13]
        rec = entry(20, x)
        self.assertGreater(rec['u1'], rec['u3'])
        for k, v in independent.read_logits(x).items():
            self.assertAlmostEqual(v, rec[k], places=12)
        with self.assertRaises(ValueError):
            entry(19, x)

    def test_position(self):
        self.assertEqual(pair([4, 2], [4, 2])['gap'], 0)
        self.assertEqual(pair([4, 2], [4, 2])['order'], 'opposite')
        self.assertEqual(pair([4, 2], [2, 4])['gap'], 2)
        self.assertEqual(pair([2, 4], [4, 2])['gap'], -2)
        self.assertEqual(pair([4, 4], [2, 4])['order'], 'tie')
        self.assertEqual(pair(None, [2, 4])['order'], 'invalid')

    def test_gate(self):
        ok = [22, 46, 46, 4, 4]
        self.assertTrue(all(gate(*ok).values()))
        for j in range(5):
            fail = ok.copy()
            fail[j] -= 1
            self.assertFalse(all(gate(*fail).values()))

    def test_incomplete_or_tied(self):
        rec = analyse.vote_stats([(None,(1,1)), (0,(1,1)), (1,(1,1)), (-1,(0,1))])
        self.assertEqual((rec['strict_n'], rec['hit'], rec['half'], rec['miss']), (3, 1, 1.5, 1))
        self.assertIsNone(analyse.evaluate(None,[0,1],2,4)['mean'])

    def test_graph(self):
        slots = [dict(nonblank=True, chars=32, strip_sha=str(i)) for i in range(7)]
        gaps = {(i,j): j-i for i,j in native.EDGES}
        side = native.group_stats(gaps, slots)
        self.assertTrue(side['both_wide'])
        self.assertEqual(side['relative'], [3,2,1,0,-1,-2,-3])
        slots[0]['chars']=2501
        self.assertFalse(native.group_stats(gaps, slots)['wide'])
        self.assertTrue(native.group_stats(gaps, slots)['both_wide'])

    def test_no_gold_argument(self):
        self.assertEqual(analyse.extract('The result is 13. - C1 check 37.')['extracted'],'13')
        self.assertIsNone(analyse.extract('- C1 check the constraint')['extracted'])


@unittest.skipIf(TK is None, 'optional local tokenizer')
class Physical(unittest.TestCase):
    def test_isolate(self):
        q = 'Which fraction is greater?'
        x, m, _ = TK.question(q)
        self.assertTrue(all(m))
        self.assertEqual(TK.decode(x), TK.chat(PROMPTS['Q'], q))
        with self.assertRaises(TypeError):
            TK.question(q, 'unpermitted')

    def test_slots(self):
        checklist = TK.enc('Check the denominator.')
        a = TK.review('Question', checklist, 'a', 'a longer sentence')
        b = TK.review('Question', checklist, 'a longer sentence', 'a')
        self.assertEqual([s[::2] for s in a[2]], [s[::2] for s in b[2]])
        offset, n, capacity = a[2][0]
        self.assertEqual(a[0][offset:offset+n], checklist)
        self.assertFalse(any(a[1][offset+n:offset+capacity]))
        with self.assertRaises(ValueError):
            TK.review('Question', [18]*193, 'Example')

    def test_scores(self):
        for arm, text, expected in (
            ('A','Fine. Score: 2 Score: 4',[2]),
            ('B','Score A: 2\nScore B: 1',[2,1]),
            ('B','Score B: 0 Score A: 3',None),
            ('B','Score A: 2.5 Score B: 1',None),
            ('B','Score A: 5',None)):
            ids = TK.enc(text)+[151645]
            pos = TK.coordinates(arm, ids)
            self.assertEqual(independent.marker_ids(arm, ids, TK.decode),pos)
            self.assertEqual([ids[k]-15 for k in pos] if pos else None, expected)


if __name__ == '__main__':
    unittest.main()
