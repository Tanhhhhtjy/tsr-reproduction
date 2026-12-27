import sqlite3
import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from pool import lc,near
from metrics import row_metrics,summarize
from evaluate import TRIGGER


class Protocol(unittest.TestCase):
    def test_near_excludes_default_slot_and_preserves_order(self):
        texts=['xx','xx','zz','xyz','z'];cs=[dict(id=str(i),text=t) for i,t in enumerate(texts)]
        valid=lc(dict(default='0',candidates=cs))
        self.assertEqual([c['id'] for c in valid],['0','1','2','4'])
        self.assertEqual(near(valid)['id'],'1')
        self.assertEqual(near(cs[:1])['id'],'0')

    def test_equal_subset_removes_selected_slot(self):
        cs=[dict(id='M1/0',text='yes'),dict(id='Mf1/1',text='yes'),dict(id='Mf1/2',text='non')]
        r=dict(row=3,default='M1/0',near='Mf1/1',candidates=cs)
        metrics=row_metrics(r,dict(j1='M1/0'),[0.,0.,.6])
        self.assertAlmostEqual(metrics['w_random'],.2)
        self.assertEqual(metrics['eq_random'],.3)
        self.assertEqual(metrics['eq_random_distinct_text'],.6)
        r.update(candidates=cs[:1],near='M1/0')
        single=row_metrics(r,dict(j1='M1/0'),[0.])
        self.assertIsNone(single['eq_random']);self.assertEqual(single['w_near'],0.)

    def test_three_necessary_arms_and_magnitude(self):
        x=dict(w_default=.09,w_random=.1,w_near=.03,dl_default=-99,dl_random=100,dl_near=-103,
               eq_default=.01,eq_random=.03,eq_near=-.05,eq_random_distinct_text=.03)
        self.assertTrue(summarize([x]*4)[2]['advance'])
        x['w_near']=0;self.assertFalse(summarize([x]*4)[2]['advance'])
        x['w_default']=.01;x['dl_default']=-101
        self.assertEqual(summarize([x]*4)[2]['by_arm']['default']['status'],'未通过：长度超带')

    def test_budget_includes_pending_before_network(self):
        db=sqlite3.connect(':memory:')
        db.execute('CREATE TABLE req(usd REAL)');db.execute('CREATE TABLE attempts(unknown_usd_bound REAL)')
        db.execute(TRIGGER);db.execute('INSERT INTO req VALUES (14.5)');db.execute('INSERT INTO attempts VALUES (.4)')
        with self.assertRaises(sqlite3.IntegrityError):db.execute('INSERT INTO attempts VALUES (.11)')
        db.execute('INSERT INTO attempts VALUES (.09)')


if __name__=='__main__':unittest.main()
