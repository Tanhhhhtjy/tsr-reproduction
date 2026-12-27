"""Offline witnesses for the live collector's scope, cost reservations and empty-response bookkeeping."""
from pathlib import Path
import sqlite3
import sys
import threading
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from collect import ALLOWED_SQL,CAP_SQL,Collector,MODEL,previous

class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript("""create table permitted(key primary key);
        insert into permitted values('authorized');
        create table req(key,status,body,usd);
        create table attempts(id integer primary key,key,state,receipt,unknown_usd_bound);
        create table token_window(attempt integer primary key,actual,latency);""")
        self.db.execute(previous.EXTRA_TABLE)
        self.db.execute(CAP_SQL)
        self.db.execute(ALLOWED_SQL)

    def attempt(self,k,bound):
        self.db.execute("insert into attempts(key,state,unknown_usd_bound) values(?,'sent',?)",(k,bound))

    def test_only_reviewed_gaps_can_be_sent(self):
        with self.assertRaisesRegex(sqlite3.IntegrityError,'approved missing'):
            self.attempt('historical-cache-hit',.01)
        self.attempt('authorized',.01)

    def test_reservations_include_paid_empty_and_inflight(self):
        self.db.execute("insert into req values('x','done','{}',3)")
        self.db.execute("insert into unscored_paid values(1,'x','rid',?,1,0,0,1)",(MODEL,))
        self.attempt('authorized',.5)
        with self.assertRaisesRegex(sqlite3.IntegrityError,'envelope'):
            self.attempt('authorized',.501)
        self.attempt('authorized',.5)

    def test_empty_stop_reconciled_without_preference(self):
        self.attempt('authorized',.01)
        self.db.execute("insert into req values('authorized','pending',null,0)")
        self.db.execute("insert into token_window(attempt) values(1)")
        fake=Collector.__new__(Collector)
        fake.db=self.db
        fake.lock=threading.RLock()
        raw=dict(http_status=200,request_id='fixture-empty',response=dict(model=MODEL,
                 choices=[dict(finish_reason='stop',message=dict(content='',refusal=None),logprobs=None)],
                 usage=dict(prompt_tokens=100,completion_tokens=0)))
        self.assertIsNone(fake.finish('authorized',1,MODEL,raw))
        self.assertEqual(self.db.execute('select status,body from req').fetchone(),('pending',None))
        self.assertEqual(self.db.execute('select state,unknown_usd_bound from attempts').fetchone(),('paid_empty_stop',0))
        self.assertEqual(self.db.execute('select request_id,usd from unscored_paid').fetchone(),('fixture-empty',.00025))

if __name__=='__main__':
    unittest.main(verbosity=2)
