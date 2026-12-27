from copy import deepcopy
from fractions import Fraction as F
from math import nextafter
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from calibrate import pool, trace, sweep, winner
from stage_a import aligned


def build(lengths, scores):
    return pool([str(i) for i in range(len(lengths))],['x'*n for n in lengths],scores)


class StageATest(unittest.TestCase):
    def test_unicode_same_text_and_single_candidate(self):
        s=pool(['D','B','C'],['👍🏽','e\u0301🌍','👍🏽'],[2,3,2])
        self.assertEqual([a.length for a in s],[2,3,2])
        self.assertEqual([a.excess for a in s],[0,1,0])
        self.assertEqual((winner(s,0),winner(s,1000),winner(s,1001)),(1,0,0))
        one=build([17],[3]);self.assertEqual([(k.x,k.at,k.right) for k in trace(one)],[(0,0,0)])

    def test_equal_length_does_not_force_default(self):
        s=build([1000,500,1000,2000],[2,3,3,4])
        self.assertEqual(winner(s,2),1)
        self.assertEqual(trace(s)[-1].right,1)

    def test_nearly_equal_binary_scores_and_divisor(self):
        s=build([1000,1100],[4,nextafter(4.,5.)])
        x=(s[1].score-s[0].score)*10
        self.assertGreater(x,0)
        self.assertEqual([k.x for k in trace(s)],[0,x])
        self.assertEqual((winner(s,x/2),winner(s,x),winner(s,2*x)),(1,0,0))

    def test_zero_priority_and_random_equal_prompt_weights(self):
        a=build([100],[3]);b=build([100,100,160],[2,2,3])
        ts,d=sweep([a,b],[trace(a),trace(b)])
        self.assertEqual((d['value'],d['interval']),(0,None))
        self.assertEqual((ts[0]['point']['delta_default'],ts[0]['point']['delta_random']),(30,20))

    def test_inactive_crossing_splits_interval_and_inclusive_band(self):
        s=build([1000,1200,1100,1000],[2,3,1,1]);p=trace(s)
        ts,d=sweep([s],[p])
        self.assertFalse(ts[0]['point']['feasible'])
        self.assertEqual(d['interval'],[5,10]);self.assertEqual(d['value'],F(15,2))
        self.assertEqual(d['metrics']['delta_random'],-75)

    def test_final_ray_and_feasible_boundary_alone_cannot_lock(self):
        s=build([1000,1150],[2,3]);ts,d=sweep([s],[trace(s)])
        self.assertIsNone(d);self.assertTrue(ts[-1]['point']['feasible'] and ts[-1]['open_right']['feasible'])

    def test_union_includes_inactive_crossings_from_other_rows(self):
        a=build([1000,1200,1100,1000],[2,3,1,1]);b=build([1000,1100,1000],[5,F('2.6'),2])
        _,d=sweep([a,b],[trace(a),trace(b)])
        self.assertEqual(d['interval'],[5,6]);self.assertEqual(d['value'],F(11,2))

    def test_tie_at_zero_preserves_original_slot_only_at_point(self):
        s=build([100,300,200],[1,4,4]);p=trace(s)
        self.assertEqual((p[0].x,p[0].at,p[0].right),(0,1,2))

    def test_three_way_tie_only_qualifying_point(self):
        s=build([1000,1050,1300,1000],[1,F('3.05'),F('3.3'),3])
        self.assertEqual([winner(s,x) for x in [F(9,10),1,F(11,10)]],[2,1,3])
        ts,d=sweep([s],[trace(s)])
        self.assertTrue(next(t['point']['feasible'] for t in ts if t['x']==1))
        self.assertIsNone(d)

    def test_fail_closed_on_bad_score_row(self):
        row=dict(row=1,default='D',rejected='reject',candidates=[dict(id='D',text='xx'),dict(id='B',text='yy')])
        e=dict(id='D',expected=2.,prob=[0.,1.,0.,0.,0.],digit_ids=[16,17,18,19,20])
        base=dict(row=1,default='D',j1='D',pin='p',entries=[e,dict(e,id='B')])
        self.assertEqual(len(aligned(row,base,'p')),2)
        for patch in [dict(row=2),dict(pin='q'),dict(j1='B'),dict(entries=[e]),dict(entries=list(reversed(base['entries']))),
                      dict(entries=[dict(e,expected=float('nan')),base['entries'][1]])]:
            with self.subTest(patch=patch),self.assertRaises(ValueError):aligned(row,dict(deepcopy(base),**patch),'p')
        with self.assertRaises(ValueError):pool(['D','D'],['x','x'],[2.,2.])


if __name__=='__main__':unittest.main(verbosity=2)
