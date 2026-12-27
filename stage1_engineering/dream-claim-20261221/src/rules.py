"""Locked, deterministic action and evidential coordinates. No membership labels in readout."""
from pathlib import Path
import sys,math,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
import numpy as np
def fp(bits):return np.left_shift(np.asarray(bits,dtype=np.uint32),16).view(np.float32)
def first(bits,c):
    v=fp(bits).astype('float64')
    assert np.isfinite(v).all()
    maximum=v.max();where=np.flatnonzero(v==maximum)
    chosen=int(where[0]) if len(where)==1 else -1
    m=np.exp(v-maximum);y=m[c['Y']].sum();n=m[c['N']].sum()
    assert y+n>0
    return dict(state=direction(chosen,c),first=chosen,Z=float((y+n)/m.sum()),q_yes=float(y/(y+n)),mass_Y=float(y/m.sum()),mass_N=float(n/m.sum()),tie_max=len(where)>1)
def next_allowed(lib,active,j):
    rows=lib[active]
    assert j<=24 and len(rows)
    if j==24:assert rows[:,5].min()==24;return np.array([1],dtype=np.int32)
    keys=rows[:,6+j].copy()
    assert np.all((keys==-1)==(rows[:,5]==j))
    keys[keys==-1]=1
    return np.unique(keys)
def choose(logits,lib,active,j):
    allowed=next_allowed(lib,active,j)
    z=fp(logits)
    assert np.isfinite(z).all()
    pick=int(allowed[np.argmax(z[allowed])])
    rec=dict(n=len(allowed),picked=pick,greedy=int(z.argmax()),forced=bool(len(allowed)==1),changed=bool(z[pick]<z.max()))
    if pick==1:
        idx=active[lib[active,5]==j]
        assert len(idx)==1
        return rec,idx
    return rec,active[lib[active,6+j]==pick]
def citation(lib,idx,a,q):
    side,l,r,t0,t1,n=map(int,lib[idx,:6]);s=q if side else a
    return dict(index=int(idx),source='request' if side else 'answer',chars=[l,r],words=[t0,t1],
          length=n,original_width=t1-t0,sha=digest(s[l:r]))
def instrument(out,key):
    assert len(key)==len(out)==32 and set(key)==set(x['id'] for x in out)
    done={};per=[]
    for x in out:
        uid=x['id'];u=key[uid];pair=(u['group'],u['k']);want=u['expected'];c=x.get('citation')
        hit=bool(c and c['source']==u['source'] and c['chars'][0]<=u['point']<c['chars'][1])
        row=dict(id=uid,group=u['group'],k=u['k'],expect=want,actual=x['state'],valid=x['state']!='U',correct=x['state']==want,
             quote_hit=hit,source=c['source'] if c else None,Z=x['Z'],q_yes=x['q_yes'])
        per.append(row);done.setdefault(pair,{})[want]=row
    assert len(done)==16 and all(set(z)==set('NY') for z in done.values())
    def agg(k):
        p=[r for pair,r in done.items() if k=='all' or pair[0]==k]
        both=sum(r['Y']['correct'] and r['N']['correct'] for r in p)
        return dict(pairs=len(p),valid=sum(x['valid'] for r in p for x in r.values()),
          correct_positive=sum(r['Y']['correct'] for r in p),correct_negative=sum(r['N']['correct'] for r in p),
          both=both,positive_hit=sum(r['Y']['quote_hit'] for r in p),both_with_hit=sum(r['Y']['quote_hit'] and r['N']['correct'] for r in p),
          separations=sum(r['Y']['q_yes']>r['N']['q_yes'] for r in p))
    g=agg('all')
    cond=dict(valid_at_least_30=g['valid']>=30,can_clear_valid=g['correct_negative']>=1,can_locate=g['positive_hit']>=1)
    return dict(totals=g,by_kind={k:agg(k) for k in sorted({p[0] for p in done})},passed=all(cond.values()),gates=cond,rows=per)
def route(dev,ab,los,loc):
    if not dev:return 'STOP_READOUT'
    if not ab or not los:return 'STOP_SELECTION'
    if not loc:return 'STOP_LOCALIZATION'
    return 'REVIEW_NEW_EVIDENCE_ONLY'
def switch(head,alt):return head=='Y' and alt=='N'
def upper(g,b):return sum(math.comb(g+b,k) for k in range(g,g+b+1))/(2**(g+b))
def poissonbinomial(v,x):
    probs=[1.]
    for p in v:probs=[a*(1-p)+b*p for a,b in zip([*probs,0.],[0.,*probs])]
    assert abs(sum(probs)-1)<1.e-10
    return sum(probs[x:])
def background(lib,focus,width,n):
    # Two precise nulls: all positions; only copyable intervals of identical width.
    ways=min(focus,n-width)-max(0,focus-width+1)+1
    support=lib[(lib[:,0]==0)&(lib[:,4]-lib[:,3]==width)]
    hit=(support[:,3]<=focus)&(support[:,4]>focus)
    return dict(uniform=ways/(n-width+1),eligible=float(hit.mean()),N=int(len(hit)),K=int(hit.sum()))
