"""Batch interface over previously written future candidates. Caller supplies an index-keyed scorer.
The sole function that is authorized to touch future scores is the caller's rate_many.
views is a list of (tuple(current Row),tuple(past Row),tuple(future Meta)).
Accepted modes are lazy (one position per unresolved row per wave) or two (two waves at most).
"""
from lazy import solve,partner,fixed_low
from math import isfinite
class Missing(Exception):pass
def batch(views,rate_many,mode='lazy',max_batch=512):
    if mode not in ('two','lazy') or type(max_batch)!=int or max_batch<1:
        raise ValueError('choose lazy or two and a positive batch size')
    observed=[{}for _ in views];out=[None]*len(views);waves=[]
    todo=list(range(len(views)))
    while todo:
        unresolved=[];plan=[]
        for rid in todo:
            curr,past,meta=views[rid]
            known=observed[rid]
            def value(j):
                if j not in known:raise Missing(j)
                return known[j]
            try:
                chosen=solve(curr,past,meta,value,mode)
            except Missing as ex:
                j=ex.args[0];unresolved.append(rid)
                if mode=='lazy' or (not known and any(partner(m,fixed_low(curr,past))is not None for m in meta)):
                    plan.append((rid,j))
                else:
                    plan.extend((rid,k)for k in range(len(meta))if k not in known)
            else:
                if tuple(known)!=chosen.queries:raise ValueError('unused request')
                out[rid]=chosen
        if not plan:break
        if len(set(plan))!=len(plan):raise ValueError('duplicate request')
        for start in range(0,len(plan),max_batch):
            group=tuple(plan[start:start+max_batch])
            got=rate_many(group)
            if not isinstance(got,dict)or set(got)!=set(group):raise ValueError('missing or unsolicited score')
            for row,slot in group:
                w=got[row,slot]
                if w is not None and (type(w)not in (float,int)or not isfinite(w) or not 0<=w<=5):raise ValueError('unvalidated rating')
                observed[row][slot]=w
        waves.append(len(plan));todo=unresolved
    if any(r is None for r in out):raise RuntimeError('unfinished rows')
    if mode=='two' and len(waves)>2:raise RuntimeError('too many rounds')
    return out,waves
