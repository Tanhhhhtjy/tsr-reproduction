import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from validate import *
from cards import B,V
class Rules(unittest.TestCase):
    def test_ambiguous(self):
        for s in ('Final answer: 12 or 13','Final answer: 12\nFinal answer: 13',r'Previously \boxed{11}.'+'\nFinal answer: 12','Final answer: 12 dollars or 200 cents'):
            self.assertIsNone(final_value(s,'A'),s)
        self.assertEqual(final_value('Final answer: 2,400','A'),['2400'])
    def test_radical(self):
        self.assertEqual(elements(r'\{-\sqrt{12},\sqrt{12}\}'),elements(r'\pm2\sqrt{3}'))
        for s in ['(2,3)','[1,3]','2,2','__import__(1)']:
            with self.assertRaises(ValueError):elements(s)
    def test_set(self):
        r=dict(family='MATH',gold=['1','2'])
        def result(text,end='stop'):return assess(r,dict(text='The equation has the following rational solutions.\nFinal answer: '+text,mode='math',finish_reason=end))[0]
        self.assertEqual([result('2,1'),result('1'),result('1,3'),result('2','length')],['+','-','unknown','unknown'])
    def test_constraint(self):
        i,a,k,_,parts,g=B[7];row=dict(family='B',anchor=a,key=k,parts=parts,guard=g)
        text='The Magna Carta limited the powers of the king and established protections for his subjects.'
        def label(v):return assess(row,dict(text=v,mode='augmented',finish_reason='stop'))[0]
        self.assertEqual(label(text+'\n{"charter_location":"King John granted the Magna Carta at Runnymede."}'),'+')
        self.assertEqual(label(text+'\n{"charter_location":""}'),'unknown')
        self.assertEqual(label('{"charter_location":"Runnymede"}'),'unknown')
        self.assertEqual(assess(row,dict(text=text,mode='original',finish_reason='stop'))[0],'-')
    def test_entities(self):
        i,a,e,req,*parts=V[1];row=dict(family='V',anchor=a,parts=parts,guard=parts[0])
        self.assertEqual(assess(row,dict(text='Cairo Cairo Cairo Cairo.',mode='augmented',finish_reason='stop'))[0],'unknown')
        self.assertEqual(assess(row,dict(text='The Mamluks ruled Egypt for centuries. Cairo was the capital of the Mamluk Sultanate in Egypt.',mode='augmented',finish_reason='stop'))[0],'+')
    def test_balance(self):
        def pair(k,l,c):return dict(nonshort=l,close=c,similarity='1/2',tie=k)
        self.assertEqual(len(balanced([[pair('1',False,True)],[pair('2',True,False)]])),1)
        self.assertEqual(len(balanced([[pair('1',True,True)],[pair('2',True,True)],[pair('3',False,True)]])),3)
        self.assertEqual(balanced([[pair('a',False,True),pair('b',True,False)]] )[0]['tie'],'b')
    def test_contamination(self):
        idx=Near();idx.put('x','A brown dog was running in the park on a windy afternoon.')
        self.assertEqual(idx.hit('a brown dog was running in the park on a windy afternoon!'),'x')
if __name__=='__main__':unittest.main(verbosity=2)
