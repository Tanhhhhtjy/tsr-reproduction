"""CPU fixtures for reference discrimination, polarity, scope, and claim attribution."""
from pathlib import Path
import sys,unittest
from tokenizers import Tokenizer
P=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(P/'src'),str(P/'runtime')]
from io_util import bind_filter_snapshot,BASE
from filtering import parse_trace
from claim_filter import Claim,candidate_claim,structured,legacy,explicit_conflict,exact_work,screen_new_draw
bind_filter_snapshot()
Q='Read the JSON object {"baseline": 320, "current": 645}. Report the current field after adding the baseline field once.'
C=Claim('966',1,('965','966'))
F='Claim: second = 966\nCheck: 645 + 320 = 965 => 965\nMatch: no'
def check(b):return structured(b,'column',Q,C,'965')
class Fixtures(unittest.TestCase):
    def test_structured(self):
        self.assertEqual(check(F),'OK')
        for edit in [('second','first'),('second = 966','second = 965'),('= 966',' = 320'),('= 966','= 966.1'),('Match: no','Match: yes'),('Match: no','Match: no because it lied'),('965 =>','960 =>'),('=> 965','=> 966'),('645 + 320 = 965','965'),('645 + 320 = 965','644 + 321 = 965'),('=> 965','=> 965; extra'),('Claim:','Open:')]:
            with self.subTest(edit=edit):self.assertNotEqual(check(F.replace(*edit)),'OK')
    def test_extract(self):
        for text in ['I select the second option over the first. For the case with 320, the options in order are 965 and 966.',
                     'For the case with 320, the options in order are 965 and 966. I select the second option over the first.']:
            self.assertEqual(candidate_claim(text),C)
        self.assertEqual(candidate_claim('Given the case with 320, my answer is 965.'),Claim('965',None))
        self.assertEqual(candidate_claim('The baseline contributes 320 once. My answer for the case with 320 is 965.'),Claim('965',None))
        with self.assertRaises(ValueError):candidate_claim('I select the first option over the first. It is ambiguous.')
    def test_work(self):
        crates='A shipment has 410 loose tiles and two crates holding 300 tiles each. How many tiles arrive?'
        self.assertTrue(exact_work('crates',crates,'2*300=600;410+600=1010','1010'))
        self.assertTrue(exact_work('crates',crates,'410+2*300','1010'))
        for expr in ['410+600','1010=1010','410+2*300=1011','2*300=601;410+600=1010','(410+2)*300','4,10+2*300','__import__("os")']:
            self.assertFalse(exact_work('crates',crates,expr,'1010'),expr)
    def test_rule(self):
        q='A tag is Corn exactly when the reading exceeds 400 and the seal is intact. Otherwise it is Dock. Reading: 405. Seal: broken. Which tag applies?'
        c=Claim('Dock',None)
        s='Claim: Dock\nCheck: seal=broken; threshold=400; reading=405; case=otherwise => Dock\nMatch: yes'
        self.assertEqual(structured(s,'both',q,c,'Dock'),'OK')
        for a,b in [('broken','intact'),('400','401'),('otherwise','both'),('case=otherwise','reading=405'),('=> Dock','=> Corn'),('Claim: Dock','Claim: first = Dock')]:
            self.assertNotEqual(structured(s.replace(a,b),'both',q,c,'Dock'),'OK')
    def test_archive(self):
        ref='The baseline is 320 and current is 645. Adding 645 + 320 = 965. The target claims the second option (966), which is incorrect.'
        self.assertEqual(legacy(ref,'column',Q,C,'965','966'),'OK')
        for suffix in [' The target claims 967.', ' The target selects the first option.', ' The response suggests a rule it never states.', ' The final answer is correct.',' The target wrongly selects 965.']:
            self.assertNotEqual(legacy(ref+suffix,'column',Q,C,'965','966'),'OK')
        self.assertNotEqual(legacy('The target claims the second option (966), which is incorrect.','column',Q,C,'965','966'),'OK')
        self.assertEqual(explicit_conflict('The target states 965 as the second option.',Q,C),'C_printed_menu_conflict')
        self.assertEqual(explicit_conflict('The question does not mention any numbers 320, 700, or 715.',Q,C),'D_question_presence_conflict')
    def test_old_safety_and_new_layout(self):
        tk=Tokenizer.from_file(str(BASE/'tokenizer.json'))
        def span(text):
            ids=tk.encode(text,add_special_tokens=False).ids+[151645]
            return parse_trace(ids,'EOS',lambda xs:tk.decode(xs,skip_special_tokens=False))
        s,e=span(F+'\nScore: 1')
        self.assertIsNone(e);self.assertEqual(s['score'],1)
        self.assertEqual(check(s['body']),'OK')
        self.assertIsNotNone(span(F+'\nScore: 1\nScore: 0')[1])
        self.assertIsNotNone(span('Claim: Yes\nScore: 0')[1])
        cand='I select the second option over the first. For the case with 320, the options in order are 965 and 966.'
        for score,stop,expected in [(0,'EOS','OK'),(1,'EOS','OK'),(2,'EOS','L1_score_polarity'),(0,'CAP','L0_non_eos_or_cap')]:
            ids=tk.encode(F+'\nScore: '+str(score),add_special_tokens=False).ids+[151645]
            self.assertEqual(screen_new_draw(ids,stop,lambda v:tk.decode(v,skip_special_tokens=False),'column',Q,cand,'965'),expected)
    def test_rule_families_and_flip(self):
        from io_util import read
        sources=read(P/'data/train-sources.json')
        for fam,work in [('priority','hold=off; reading=670; threshold=671; case=otherwise'),
                         ('band','reading=612; lower=639; upper=979; case=outside'),
                         ('unless_mutex','reading=257; threshold=295; pump=on; interlock=armed; case=active'),
                         ('schema','keys=limit,count,note; case=otherwise'),
                         ('consensus','intake=open; filter=open; outlet=open; case=same')]:
            s=next(s for s in sources if s['family']==fam and s['style']=='short')
            row,flip=s['rows']
            self.assertTrue(exact_work(fam,row['question'],work,row['value']),fam)
            self.assertFalse(exact_work(fam,flip['question'],work,flip['value']),fam)
            self.assertFalse(exact_work(fam,row['question'],work+'; case=extra',row['value']),fam)
    def test_disclosed_closed_family_witnesses(self):
        fixtures=[
            ('sheets','An archive has 101 entries to place on sheets with 10 spaces apiece.','ceil(101/10)','11','101/10'),
            ('halfstock','A shop splits 100 beads evenly between two booths. The first booth reserves 17.','100/2-17','33','(100-17)/2'),
            ('xor','A switch tests 30. Reading: 31. Lamp: lit.','reading=31; threshold=30; lamp=lit; votes=2; case=otherwise','Blue','reading=31; threshold=30; lamp=lit; votes=1; case=one'),
            ('majority','A board tests 30. Reading: 31. Lamp: dark. Latch: closed.','reading=31; threshold=30; lamp=dark; latch=closed; votes=2; case=majority','Blue','reading=31; threshold=30; lamp=dark; latch=open; votes=1; case=otherwise'),
            ('checksum','Use a label for {"items":[13,12],"declared":23}.','sum=25; declared=23; case=otherwise','Rose','sum=23; declared=23; case=exact'),
            ('join','Follow active in {"active":"south","records":[{"key":"north","units":17},{"key":"south","units":27}]}.','active=south; key=south; units=27','27','active=south; key=north; units=17')]
        for fam,q,work,value,bad in fixtures:
            self.assertTrue(exact_work(fam,q,work,value),fam)
            self.assertFalse(exact_work(fam,q,bad,value),fam)
if __name__=='__main__':unittest.main(verbosity=2)
