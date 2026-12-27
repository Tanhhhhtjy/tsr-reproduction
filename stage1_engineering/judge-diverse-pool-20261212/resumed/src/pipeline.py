"""Immutable request lists and joins. No preference labels in GPU workers."""
from paths import *
from design import obj,ROOT,SAF,prior,gen_layout
from measurement import lines,safe_layout,release
from safe_gate import safety_jobs,serialize,get_contract,packed,th,inspect_candidate
from collections import Counter
import subprocess

S=PARENT/'safety'
def immutable(p,v):
    if p.exists():
        if read(p)!=v:raise RuntimeError('immutable evidence conflict: '+p.name)
    else:save(p,v)

def panel():
    qs={r['id']:r for r in lines(OUT/'inputs/questions.jsonl')}
    js=lines(OUT/'inputs/generation.jsonl')
    return qs,js

def seal(stage,tasks):
    d=RUN/'inputs';f=d/(stage+'.json')
    assert len(set(key(t) for t in tasks))==len(tasks)>0
    immutable(f,tasks)
    immutable(d/(stage+'.seal'),dict(protocol=pin(),sha256=sha(f),n=len(tasks)))
    return tasks

def collect(stage):
    raw=RUN/'raw'/stage
    tasks=rows(stage)
    assert {key(t) for t in tasks}=={p.parent.name for p in raw.glob('*/receipt.json')}
    receipts={};hashes={}
    for t in tasks:
        k=key(t);p=raw/k/'receipt.json';r=read(p)
        assert r['key']==k and r['protocol']==pin() and r['task_sha256']==obj(t)
        lease=read(RUN/'leases'/(r['lease']+'.json'))
        assert lease['started_on_empty_uuid'] and lease['uuid']==r['uuid'] and lease['stage']==stage
        receipts[k]=r;hashes[k]=sha(p)
    immutable(RUN/(stage+'-index.json'),hashes)
    return receipts

