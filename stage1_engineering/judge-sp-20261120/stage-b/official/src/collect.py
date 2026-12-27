"""Collect strictly the owner-approved missing directions into a fresh Stage-B ledger."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
import fcntl
from pathlib import Path
import sqlite3
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src'))
from shared import B,LC,PROTOCOL,S1,check,digest,pins,read,rel,save
from cache import Cache,MODEL,key
sys.path.insert(0,str(LC/'src'))
import evaluate as legacy
import resume_transport as previous

O=B/'official'
INDEX='13b240f64e95232a7f33fb7f3ef406a5db9eaa4d2aa18af0cb0edb6cbf47f93f'
# Cap includes completed, billed but unscorable, and in-flight/unknown charges.
CAP_SQL = """CREATE TRIGGER IF NOT EXISTS stage_b_budget BEFORE INSERT ON attempts
WHEN (SELECT coalesce(sum(usd),0) FROM req) + (SELECT coalesce(sum(usd),0) FROM unscored_paid)
   + (SELECT coalesce(sum(unknown_usd_bound),0) FROM attempts) + NEW.unknown_usd_bound > 5
BEGIN SELECT RAISE(ABORT, 'Stage-B $5 envelope reached'); END"""
ALLOWED_SQL = """CREATE TRIGGER IF NOT EXISTS stage_b_keys BEFORE INSERT ON attempts
WHEN NOT EXISTS (SELECT 1 FROM permitted WHERE key=NEW.key)
BEGIN SELECT RAISE(ABORT, 'order not in approved missing directions'); END"""

def put(path,data):
    check(path.resolve().is_relative_to(O),'official output scope')
    path.parent.mkdir(parents=True,exist_ok=True)
    save(path,data)

def frozen_orders():
    pins()
    index=read(B/'evidence-index.json')
    check(digest(B/'evidence-index.json')==INDEX and all(digest(B/n)==s for n,s in index['sha256'].items()),'reviewed artifacts')
    b=read(B/'budget.json')
    check(b['within_cap'] and b['cap_usd']==5 and b['conservative_incremental_usd']==.252265,'reviewed budget')
    p=read(PROTOCOL)['external_judge']
    check((p['model'],p['workers'],p['tpm'])==(MODEL,16,400000),'snapshot and rate constraints')
    gaps=read(B/'missing-orders.json')
    orders=read(B/'orders.json')
    history=read(B/'cache-hits.json')
    check(len(gaps)==104 and len(history['receipts'])==660 and len(orders)==764 and
          not (gaps.keys() & history['receipts'].keys()) and
          gaps.keys()|history['receipts'].keys()==orders.keys(),'order partition')
    with Cache() as c:
        check(c.dbs==history['databases'],'historical ledger changed')
        for k,body in orders.items():
            hit=c.lookup(k,body)
            if k in gaps:
                check(hit is None and key(body)==k and body['model']==MODEL,'missing key covered or changed')
            else:
                check(hit is not None and hit[1]==history['receipts'][k],'historical receipt changed')
    return {k:orders[k] for k in gaps},b

class Collector(previous.Reconciled4o):
    def __init__(self,orders,budget):
        self.permitted=orders
        self.planned_upper=budget
        super().__init__()  # snapshot route probe, then open_ledger; SDK implicit retries disabled

    def open_ledger(self,root):
        check(root==O,'wrong ledger')
        with closing(sqlite3.connect(root/'annotations.sqlite')) as db, db:
            db.execute(previous.EXTRA_TABLE)
            db.execute('create table if not exists permitted(key text primary key)')
            db.executemany('insert or ignore into permitted values(?)',((k,) for k in self.permitted))
            check({r[0] for r in db.execute('select key from permitted')}==set(self.permitted),'unexpected authorized key')
            if db.execute("select 1 from sqlite_master where type='table' and name='req'").fetchone():
                check(all(k in self.permitted for k, in db.execute('select key from req')),'unexpected prior official request')
        legacy.blind.Judge.open_ledger(self,root)
        with self.db:
            self.db.execute(CAP_SQL)
            self.db.execute(ALLOWED_SQL)

    def submit(self,k):
        p=self.permitted[k]
        check(key(p)==k and p['model']==MODEL, 'order identity')
        try:
            return self.cached_or_submit(k,MODEL,p['messages'],p)
        except BaseException:
            self.stop.set()
            raise

def main():
    with (O/'evaluator.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        orders,b=frozen_orders()
        legacy.W=O
        legacy.put=legacy.blind.write_once=put
        legacy.TRIGGER=CAP_SQL
        # blind.HERE remains LC, only for the already pinned local tokenizer.
        check(legacy.blind.HERE==LC and legacy.blind.LIMITS=={MODEL:16} and legacy.blind.TPM=={MODEL:400000},'throttle configuration')
        put(O/'collection-pin.json',dict(parent_index=INDEX,budget_sha256=digest(B/'budget.json'),
            inputs={rel(p):digest(p) for p in [Path(__file__).resolve(),LC/'src/evaluate.py',
                                               LC/'src/resume_transport.py',S1/'blind.py',PROTOCOL]},
            missing_sha256=digest(B/'missing-orders.json'),model=MODEL,workers=16,tpm=400000,usd_cap=5))
        started=time.time()
        judge=Collector(orders,b['conservative_incremental_usd'])
        print('route verified; reviewed directions',len(orders),flush=True)
        try:
            done={k for k, in judge.db.execute("select key from req where status='done'")}
            todo=sorted(orders.keys()-done)
            print('local completed',len(done),'remaining',len(todo),flush=True)
            with ThreadPoolExecutor(max_workers=16) as executor:
                jobs=[executor.submit(judge.submit,k) for k in todo]
                try:
                    for n,f in enumerate(as_completed(jobs),1):
                        check(f.result() is not None,'unscored result')
                        if n%16==0 or n==len(todo):
                            print('new valid directions',n,'of',len(todo),flush=True)
                except BaseException:
                    judge.stop.set()
                    for f in jobs:f.cancel()
                    raise
        finally:
            end=time.time()
            slots=judge.slots[MODEL]
            put(O/'logs'/f'collection-{time.time_ns()}.json',dict(start_unix=started,end_unix=end,wall_seconds=end-started,
                peak=slots.peak,final_limit=slots.limit,peak_reserved_tokens_60s=slots.peak_reserved,token_waits=slots.token_waits,
                status_counts=dict(judge.db.execute('select status,count(*) from req group by status')),
                attempts=dict(judge.db.execute('select state,count(*) from attempts group by state')),
                unknown_usd_bound=judge.db.execute('select coalesce(sum(unknown_usd_bound),0) from attempts').fetchone()[0]))
            judge.db.close()
            judge.client.close()

if __name__=='__main__':
    main()
