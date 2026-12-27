"""No network. Exercise limits, same-key serialization, accounting, recovery and backoff."""
from concurrent.futures import ThreadPoolExecutor
import json,sys,tempfile,threading,time,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
w=Path(__file__).resolve().parents[2];sys.path.insert(0,str(w))
from blind import FOUR,MINI,LIMITS,Judge,ModelSlots
class Response:
    status_code=200
    headers={'x-request-id':'req-mock'}
    def __init__(self,model):self.model=model
    def json(self):
        return dict(id='cmp-mock',model=self.model,usage=dict(prompt_tokens=25,completion_tokens=1),
                    choices=[dict(logprobs=dict(content=[dict(top_logprobs=[dict(token='m',logprob=0.)])]))])
class MockJudge(Judge):
    def __init__(self,root,call):
        self.client=NS(chat=NS(completions=NS(with_raw_response=NS(create=call))));self.open_ledger(root)
class ConcurrentTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=w/'rebuild/cache/tmp');self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_exact_snapshot_limits(self):
        for model,cap in LIMITS.items():
            slots=ModelSlots(model,threading.Event(),self.root);ready=threading.Event()
            def take(i):
                with slots.acquire():
                    if slots.active==cap:ready.set()
                    self.assertTrue(ready.wait(3));time.sleep(.005)
            with ThreadPoolExecutor(cap*2) as ex:list(ex.map(take,range(cap*2)))
            self.assertEqual(slots.peak,cap)
    def test_token_window_and_long_prompt_fallback(self):
        from blind import TPM
        gates=ModelSlots(FOUR,threading.Event(),self.root);gates.restore([(time.time(),TPM[FOUR]-1)])
        with gates.acquire(1):pass
        entered=threading.Event()
        def another():
            with gates.acquire(1):entered.set()
        with ThreadPoolExecutor(1) as pool:
            job=pool.submit(another)
            self.assertFalse(entered.wait(.1))
            with gates.condition:
                gates.tokens.clear();gates.condition.notify_all()
            job.result()
        for _ in range(4):gates.observe(2100,12)
        self.assertEqual(gates.limit,8)
        self.assertTrue(gates.token_waits)
    def test_dedup_billing_and_known_receipt_recovery(self):
        calls=[]
        def send(**params):
            calls.append(params);time.sleep(.02);return NS(http_response=Response(params['model']))
        j=MockJudge(self.root,send)
        with ThreadPoolExecutor(30) as ex:self.assertEqual(list(ex.map(lambda _:j.one(FOUR,'q','a','b'),range(30))),[1.]*30)
        self.assertEqual(len(calls),1)
        record=json.loads(next(self.root.rglob('*-response.json')).read_bytes())
        self.assertEqual(record['request_id'],'req-mock')
        with j.db:j.db.execute("UPDATE attempts SET state='sent',unknown_usd_bound=.01");j.db.execute("UPDATE req SET status='pending',usd=0")
        j.db.close()
        replay=MockJudge(self.root,send)
        self.assertEqual(replay.one(FOUR,'q','a','b'),1);self.assertEqual(len(calls),1)
        self.assertAlmostEqual(replay.db.execute('SELECT sum(usd) FROM req').fetchone()[0],.0000725)
        replay.db.close()
    def test_unknown_charge_halts_restart(self):
        def send(**kw):raise TimeoutError()
        j=MockJudge(self.root,send)
        with self.assertRaisesRegex(RuntimeError,'unavailable'):j.one(FOUR,'q','a','b')
        j.db.close()
        with self.assertRaisesRegex(RuntimeError,'receipt required'):MockJudge(self.root,send)
    def test_known_refusal_retries_only_missing_direction(self):
        calls=[]
        class Rate(Exception):
            status_code=429;code='rate_limit_exceeded';request_id='req-rejected';response=NS(headers={})
        def send(**params):
            calls.append(params)
            if len(calls)==2:raise Rate()
            return NS(http_response=Response(params['model']))
        j=MockJudge(self.root,send)
        self.assertEqual(j.net(MINI,'q','a','bb'),0)
        self.assertEqual(len(calls),3);self.assertEqual(calls[1],calls[2]);self.assertNotEqual(calls[0],calls[1])
        self.assertEqual(j.slots[MINI].limit,16);self.assertTrue(list((self.root/'rate-events').iterdir()))
        self.assertEqual(j.db.execute('SELECT SUM(unknown_usd_bound) FROM attempts').fetchone()[0],0)
        j.db.close()
if __name__=='__main__':unittest.main()
