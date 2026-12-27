"""Exact termination for first-distinct TSR D2 with a separate future-positive stream.

Only sentence length and equality class after strip are needed for future metadata.
The rating provider must return validated 0..5 or None for invalid, for one index.
No raw text, guesses about unseen ratings or natural-language judgments required.
"""
from typing import NamedTuple
from math import isfinite
class Meta(NamedTuple):
    size:int
    group:int
class Row(NamedTuple):
    source:str
    index:int
    meta:Meta
    score:float
class Result(NamedTuple):
    pair:tuple|None
    queries:tuple
    why:str
    rounds:int

def fixed_low(current,past):
    rows=current+past
    if not rows:return ()
    # min keeps the first argument on a tie, so Mi precedes M0.
    w=min(rows,key=lambda a:a.score)
    return tuple(r for r in rows if r.source==w.source and r.score==w.score)

def partner(m,low):
    if m.size>2500:return None
    return next((r for r in low if r.meta.group!=m.group),None)

def project(current,low,queried):
    # Strict score and source precede length cap and text checks.
    combined=tuple(sorted(queried,key=lambda r:r.index))+current
    if not combined or not low:return None
    win=max(combined,key=lambda a:a.score)
    if win.score<=low[0].score:return None
    for z in combined:
        if z.source!=win.source or z.score!=win.score:continue
        r=partner(z.meta,low)
        if r is not None:return (z,r)
    return None

def solve(current,past,fmeta,rate,mode='lazy'):
    """Return chosen and rejected rows (or None), requested original slots, certificate and rounds.
    'lazy' and 'two' require a frozen bank, 'prefix' and 'waves' query contiguous prefixes.
    """
    assert mode in ('lazy','two','prefix','waves')
    low=fixed_low(current,past)
    if not low:return Result(None,(),'no_low',0)
    if low[0].score==5:return Result(None,(),'no_gap',0)
    rated=[];asked=[];rounds=0
    def request(order):
        nonlocal rounds
        order=tuple(order)
        if not order:return
        rounds+=1
        for i in order:
            assert i not in asked
            q=rate(i)
            asked.append(i)
            if q is not None:
                if not (isfinite(q) and 0<=q<=5):raise ValueError('validated score required')
                rated.append(Row('Mf',i,fmeta[i],q))
    def value():
        return project(current,low,rated)
    def done(k):
        return Result(value(),tuple(asked),k,rounds)
    def locked():
        return any(x.score==5 and partner(x.meta,low)!=None for x in rated)
    n=len(fmeta)
    if mode in ('prefix','waves'):
        start=0
        for end in (range(1,n+1)if mode=='prefix'else sorted({min(x,n)for x in (1,2,4,n)})):
            request(range(start,end));start=end
            if locked():return done('fixed_5')
        return done('exhausted')
    viable=[i for i,m in enumerate(fmeta)if partner(m,low)!=None]
    blocked=[i for i,m in enumerate(fmeta)if partner(m,low)==None]
    if mode=='two':
        request(viable[:1])
        if locked():return done('fixed_5')
        if len(viable)<=1 and value()==None:return done('cannot_revive')
        request(i for i in range(n)if i not in asked)
        return done('exhausted')
    for i in viable:
        request([i])
        if locked():return done('fixed_5')
    if value()==None:return done('cannot_revive')
    # A score on an ineligible answer can still displace Mi (tie) or raise the maximum.
    for i in blocked:
        request([i])
        if value()==None:return done('shadowed')
    return done('exhausted')
