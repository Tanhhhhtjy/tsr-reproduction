"""Read completed exact-payload cache records and reconcile against raw provider receipts."""
import hashlib
import json
import math
import sqlite3
from contextlib import ExitStack
from shared import B, LC, POST, S1, blind, check, digest, read, rel

ARCHIVES = (LC, POST/'phase2-eval', S1/'formal')
MODEL = blind.FOUR

def payload(q,a,b):
    return dict(model=MODEL,messages=blind.messages(q,a,b),temperature=1,max_tokens=1,
                logprobs=True,top_logprobs=5)

def key(body):
    encoded=json.dumps(body,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
    return hashlib.sha256(encoded).hexdigest()

def billing(raw):
    u=raw['usage']
    i,o=u['prompt_tokens'],u['completion_tokens']
    c=(u.get('prompt_tokens_details') or {}).get('cached_tokens') or 0
    check(all(type(x) is int for x in (i,c,o)) and 0<=c<=i and i>0 and o>=0
          and u['total_tokens']==i+o,'invalid usage')
    return i,c,o,(2.5*(i-c)+1.25*c+10*o)/1e6

def receipt(body, raw_file, db_body, usd, request_id):
    raw=raw_file['response']
    check(request_id and raw_file['request_id']==request_id==db_body['request_id']
          and raw_file['http_status']==200 and raw['id']==db_body['completion_id']
          and raw['model']==body['model']==db_body['model']==MODEL,'receipt identity')
    i,c,o,billed=billing(raw)
    choice,=raw['choices']
    check(choice['index']==0 and choice['message']['content'] and not choice['message'].get('refusal')
          and o==1 and [i,c,o]==[db_body['input'],db_body['cached_input'],db_body['output']]
          and math.isclose(usd,billed,rel_tol=0,abs_tol=1e-12),'raw usage/ledger')
    token,=choice['logprobs']['content']
    top=[[item['token'],item['logprob']] for item in token['top_logprobs']]
    check(len(top)==5 and all(isinstance(t,str) and math.isfinite(v) and v<=0 for t,v in top)
          and top==db_body['top'],'top-five/ledger')
    return blind.prob(top),dict(input=i,cached_input=c,output=o,usd=billed)

class Cache(ExitStack):
    def __init__(self, roots=ARCHIVES):
        super().__init__()
        self.sources=[]
        self.ids={}
        self.dbs={}
        for root in roots:
            path=root/'annotations.sqlite'
            check(path.is_file() and not any((root/('annotations.sqlite'+suffix)).exists()
                                             for suffix in ('-wal','-journal')),'require closed sqlite snapshot '+str(path))
            db=sqlite3.connect(f'file:{path}?mode=ro&immutable=1',uri=True)
            self.callback(db.close)
            check(not db.execute("select 1 from attempts where unknown_usd_bound is null or unknown_usd_bound!=0 or state not in ('done','failed','paid_empty_stop') limit 1").fetchone(),
                  'unresolved historical charge '+str(path))
            self.sources.append((root,db))
            self.dbs[rel(path)]=digest(path)

    def lookup(self,k,p):
        check(key(p)==k,'requested payload key')
        seen=None
        result=None
        for root,db in self.sources:
            record=db.execute('select status,body,usd from req where key=?',(k,)).fetchone()
            if not record:
                check(not db.execute('select 1 from attempts where key=?',(k,)).fetchone(),'orphan request '+k)
                continue
            check(record[0]=='done','incomplete cached order '+k)
            attempts=db.execute("select id,receipt from attempts where key=? and state='done'",(k,)).fetchall()
            check(len(attempts)==1,'ambiguous completed attempt '+k)
            attempt,rid=attempts[0]
            db_body=json.loads(record[1])
            identity=(db_body,record[2],rid)
            check(seen is None or seen==identity,'conflicting archived receipts '+k)
            seen=identity
            folder=root/'requests'/k[:2]/k
            if not folder.is_dir():
                # The phase-2 DB copied the LC ledger; inherited raw files live in the LC archive.
                check(root==POST/'phase2-eval' and result is not None,'absent raw archive '+k)
                continue
            rq,rs=folder/'request.json',folder/f'{attempt}-response.json'
            actual=read(rq)
            check(actual==p and key(actual)==k,'archived request mismatch '+k)
            prob,usage=receipt(p,read(rs),db_body,record[2],rid)
            check(self.ids.setdefault(rid,k)==k,'request ID reused across keys '+rid)
            if result is None:
                result=(prob,dict(source=rel(root),raw_request=rel(rq),request_sha256=digest(rq),
                                  raw_receipt=rel(rs),receipt_sha256=digest(rs),request_id=rid,
                                  completion_id=db_body['completion_id'],usage=usage))
        return result
