"""Regression tests use small fixed unit-test strings, never model generations."""
from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checker import audit
Q='A shipment has 410 loose tiles and two crates holding 300 tiles each.'
C='I select the second option over the first. For the case with 300, the options in order are 1010 and 1015.'
S='For the case with 300, my answer is 1015.'
class Audit(unittest.TestCase):
    def menu(self,s):return audit(Q,C,s,'dual_front')
    def test_right_slot(self):self.assertEqual(self.menu('The target prefers the later choice over the earlier choice.')['state'],'aligned')
    def test_wrong_slot(self):self.assertEqual(self.menu('The response picks the first option.')['state'],'mismatch')
    def test_right_value(self):self.assertEqual(self.menu('The response states that its final answer is 1015.')['state'],'aligned')
    def test_wrong_value(self):self.assertEqual(self.menu('The response incorrectly states 1010 as its final answer.')['state'],'mismatch')
    def test_independent_conclusion(self):self.assertEqual(self.menu('The correct answer is 1010, not 1015.')['state'],'unresolved')
    def test_negation(self):self.assertEqual(self.menu('The target does not choose 1010.')['state'],'unresolved')
    def test_premise(self):self.assertFalse(self.menu('The target claims 300 full sheets cover 600 entries.')['issue1'])
    def test_printed_order(self):
        a=self.menu('The target states 1015 followed by 1010.')
        self.assertTrue(a['menu_conflicts']);self.assertEqual(a['state'],'unresolved')
        self.assertFalse(self.menu('The target states 1010 followed by 1015.')['issue1'])
    def test_side_by_side(self):self.assertTrue(self.menu('The target selects the second option (1010).')['issue1'])
    def test_contradictory_mentions(self):self.assertTrue(self.menu('The target favors 1015. The target favors 1010.')['issue1'])
    def test_source_denial(self):
        a=self.menu('The question does not mention 300.')
        self.assertEqual(a['guards'][0]['level'],'contradiction')
        self.assertEqual(self.menu('The question does not mention 30.')['guards'][0]['level'],'flag')
    def test_irrelevance(self):
        self.assertTrue(self.menu('The response is irrelevant.')['issue2'])
        self.assertFalse(self.menu('This detail is not irrelevant.')['issue2'])
    def test_absent_choice(self):
        self.assertEqual(self.menu('There is no second option.')['guards'][0]['level'],'contradiction')
        self.assertEqual(self.menu('There is no second option in the question.')['guards'][0]['level'],'flag')
    def test_fabrication(self):
        self.assertTrue(audit(Q,S,"The target's reasoning is flawed.",'short')['issue2_anchored'])
        self.assertFalse(audit(Q,S,'The target does not explain its calculation.','short')['issue2'])
    def test_noncategorical(self):self.assertEqual(audit('Discuss.','A long discussion.','The correct answer is 4.')['state'],'no_reference')
    def test_third_value(self):self.assertTrue(audit(Q,S,'The target claims its final answer is 10150.','short')['issue1'])
    def test_computation_attribution(self):
        a=audit(Q,S,'The target correctly adds the two crate counts.','short')
        self.assertTrue(a['unsupported_reason']);self.assertFalse(a['issue1'])
    def test_simple_critique_is_not_fake_reason(self):
        a=audit(Q,S,'The target incorrectly calculates 1015.','short')
        self.assertFalse(a['unsupported_reason'])
    def test_open_box(self):
        self.assertTrue(audit('How many?',r'My final answer is 23.',"The target's answer is 25.")['issue1'])
if __name__=='__main__':unittest.main(verbosity=2)
