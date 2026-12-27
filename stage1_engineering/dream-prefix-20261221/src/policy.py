"""Stop only on certificates. A query yields just one decoded scalar or None."""
def observe_low(c,p_query,n):
    if any(z==0 for z in c):
        return [],'current_floor'
    ans=[]
    zero=set()
    for j in range(n):
        s,key=p_query(j)
        ans.append((s,key))
        if s==0:
            zero.add(key)
            if len(zero)>=2:
                return ans,'two_past_floors'
    return ans,'past_exhausted'

def floor(c,p):
    pools=[[(s,k) for s,k in r if s is not None] for r in [c,p]]
    low=min((s for r in pools for s,k in r),default=None)
    if low is None:
        return None,set()
    for r in pools:
        best={k for s,k in r if s==low}
        if best:
            return low,best
    raise AssertionError

def observe_high(lo,keys,inspect_f,query_f,n,mode):
    if lo==5:
        return [],'no_positive_gap'
    scored=[]
    later=[]
    def ok(j):
        k,chars=inspect_f(j)
        return chars<=2500 and any(z!=k for z in keys)
    for j in range(n):
        if mode=='eligible' and not ok(j):
            later.append(j)
            continue
        s=query_f(j)
        scored.append(j)
        if s==5 and (mode=='eligible' or ok(j)):
            return scored,'valid_five'
    for j in later:
        query_f(j)
        scored.append(j)
    return scored,('future_backfill' if later else 'future_exhausted')

def decide(c,n_p,n_f,p_query,inspect_f,query_f,mode='serial'):
    assert mode in ('serial','eligible','waves')
    if not any(s is not None for s,k in c):
        for j in range(n_p): p_query(j)
        for j in range(n_f): query_f(j)
        return dict(P=n_p,F=list(range(n_f)),past='absent_current',future='absent_current')
    p,status_p=observe_low([s for s,k in c],p_query,n_p)
    if mode=='waves':
        ceil=lambda k,n:next(x for x in sorted({0,1,2,4,n}) if k<=x<=n)
        for j in range(len(p),ceil(len(p),n_p)):
            p.append(p_query(j))
    lo,keys=floor(c,p)
    f,status_f=observe_high(lo,keys,inspect_f,query_f,n_f,mode)
    if mode=='waves':
        for j in range(len(f),ceil(len(f),n_f)):
            query_f(j)
            f.append(j)
    return dict(P=len(p),F=f,past=status_p,future=status_f)
