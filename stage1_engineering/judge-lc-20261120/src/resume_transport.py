"""Reconcile billed HTTP 200 with empty stop, then resume only unanswered directions."""
import fcntl
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from pool import W,read,sha,put,now
import evaluate as ev

EXTRA_TABLE="""CREATE TABLE IF NOT EXISTS unscored_paid(
    attempt INTEGER PRIMARY KEY, key TEXT NOT NULL, request_id TEXT UNIQUE NOT NULL, model TEXT NOT NULL,
    input INTEGER NOT NULL, cached INTEGER NOT NULL, output INTEGER NOT NULL, usd REAL NOT NULL)"""
ALL_COSTS="""CREATE TRIGGER IF NOT EXISTS lc_cap_all BEFORE INSERT ON attempts
WHEN (SELECT coalesce(sum(usd),0) FROM req) + (SELECT coalesce(sum(usd),0) FROM unscored_paid) +
     (SELECT coalesce(sum(unknown_usd_bound),0) FROM attempts) + NEW.unknown_usd_bound > 15
BEGIN SELECT RAISE(ABORT, 'STOP: J1-LC $15 inclusive of billed empty stops'); END"""
Original=ev.Official4o


class Reconciled4o(Original):
    def open_ledger(self,root):
        if not (root/'annotations.sqlite').is_file():raise ValueError('original ledger required')
        with sqlite3.connect(root/'annotations.sqlite') as db:
            db.execute(EXTRA_TABLE);db.execute(ALL_COSTS)
        super().open_ledger(root)

    def finish(self,k,attempt,model,receipt):
        raw=receipt['response'];choice=raw['choices'][0];usage=raw['usage'];message=choice['message']
        if not (receipt['http_status']==200 and receipt['request_id'] and raw['model']==model==ev.MODEL
                and choice['finish_reason']=='stop' and not message.get('refusal') and message['content']==''
                and choice['logprobs'] is None and usage['completion_tokens']==0):
            return super().finish(k,attempt,model,receipt)
        i=usage['prompt_tokens'];c=(usage.get('prompt_tokens_details') or {}).get('cached_tokens',0) or 0
        usd=ev.blind.cost(model,i-c/2,0)
        with self.lock,self.db:
            self.db.execute('INSERT INTO unscored_paid VALUES(?,?,?,?,?,?,?,?)',
                (attempt,k,receipt['request_id'],model,i,c,0,usd))
            self.db.execute("UPDATE attempts SET state='paid_empty_stop',receipt=?,unknown_usd_bound=0 WHERE id=?",
                            (receipt['request_id'],attempt))
            self.db.execute('UPDATE token_window SET actual=?,latency=? WHERE attempt=?',(i,receipt.get('elapsed_seconds'),attempt))
        print(now(),'reconciled billed empty stop',k,'attempt',attempt,'input',i,'usd',usd,flush=True)
        return None

    def cached_or_submit(self,k,model,msg,payload):
        while True:
            with self.lock:
                count=self.db.execute('SELECT count(*) FROM unscored_paid WHERE key=?',(k,)).fetchone()[0]
                empty_usd=self.db.execute('SELECT coalesce(sum(usd),0) FROM unscored_paid').fetchone()[0]
            if count>=3:raise RuntimeError(f'repeated zero-output stops require inspection for {k}')
            if empty_usd+self.planned_upper>15:raise RuntimeError('pre-cache estimate including paid empty stops exceeds $15')
            result=super().cached_or_submit(k,model,msg,payload)
            if result is not None:return result


def main():
    with (W/'evaluator.lock').open('a') as file:
        fcntl.flock(file,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for p,h in read(W/'pre-label-lock.json')['files'].items():
            if sha(W/p)!=h:raise ValueError('original pre-label artifact changed')
        h,pin,scores=ev.inputs();budget=ev.budget(h,pin,scores);put(W/'budget.json',budget)
        if budget['no_cache_no_dedup_usd']>15:raise ValueError('$15 estimate exceeded')
        Reconciled4o.planned_upper=budget['no_cache_no_dedup_usd']
        ev.Official4o=Reconciled4o
        ev.evaluate(h,pin,scores)


if __name__=='__main__':main()
