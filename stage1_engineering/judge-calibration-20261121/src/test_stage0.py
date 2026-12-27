import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest
from common import norm
from damage import *

def accepted(f,q,a,**kw):
    return [(b,s) for b,s in propose(f,q,a,**kw) if layout(f,a,b) and verify(q,a,s) and not verify(q,b,s)]
class Cases(unittest.TestCase):
    def test_exact(self):
        self.assertTrue(accepted('F1','Calculate','2 + 3 * 4 = 14.'))
        for a in ('2 + 3 * 4 = 20.', '2 + 2 = 40%', 'x + 2 + 2 = 4.','2 + 2 = 4 / 10.'):
            self.assertFalse(accepted('F1','Calculate',a),a)
    def test_python(self):
        self.assertTrue(accepted('F1','Write Python','```python\ndef f(x):\n    return x\n```'))
        self.assertFalse(accepted('F1','Write Python','```python\ndef f(:\n return\n```'))
    def test_dependency(self):
        self.assertTrue(accepted('F2','','1. Compute the total.\n2. Use the total from step 1.'))
        self.assertTrue(accepted('F2','','1. Let x = 42.\n2. Double x.'))
        self.assertFalse(accepted('F2','','1. Heat water.\n2. Pour water.'))
    def test_polarity(self):
        self.assertTrue(accepted('F3','','Copper is conductive. It carries current. In summary, copper is conductive.'))
        self.assertFalse(accepted('F3','','Copper is conductive. Water is conductive.'))
    def test_entity(self):
        rows=[dict(row=3,prompt='Discuss Mars.',candidates=[dict(text='Mars is red.')])]
        self.assertTrue(accepted('F3','You must mention Rome.','Rome is old.',rid=7,bank=donors(rows))==[]) # different domain
        a='Mars is red.';b='Earth spins.'
        bank=donors([dict(row=3,prompt='Discuss Earth.',candidates=[dict(text=b)])])
        self.assertTrue(accepted('F3','You must mention Mars.',a,rid=7,bank=bank))
    def test_items(self):
        q='Give 3 examples of a seafood dish.';a='Here are three seafood dishes:\n\n1. Sushi\n2. Clam chowder\n3. Paella'
        bs=accepted('F4',q,a)
        self.assertTrue(bs)
        self.assertFalse(accepted('F4',q,a.replace('Sushi','Banana')))
        self.assertFalse(accepted('F4',q,a.replace('Paella','Sushi')))
        self.assertFalse(accepted('F4',q,a.split('\n\n')[1]))
    def test_dual(self):
        a='Certainly.\n\nPros:\nIt saves time.\n\nCons:\nIt is expensive.'
        self.assertTrue(accepted('F4','Give pros and cons of using a taxi.',a))
        self.assertFalse(accepted('F4','Give pros and cons of each option.',a))
        self.assertFalse(accepted('F4','Give pros and cons of a taxi.',a.replace('It saves time.','See below.')))
    def test_fields(self):
        q='Return JSON with fields: name and age.';a='Certainly.\n\n```json\n{\n  "name": "Mike",\n  "age": 41\n}\n```'
        self.assertTrue(accepted('F4',q,a))
        self.assertFalse(accepted('F4',q,a.replace('"Mike"','null')))
    def test_norm(self):
        self.assertEqual(norm('Ａ b\n'),norm('Ab'))
if __name__=='__main__':unittest.main(verbosity=2)
