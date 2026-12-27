"""Frozen CPU primitives for the proposed screen. No model loading or inference."""
from collections import Counter
from math import comb,isfinite
import hashlib, random, re
import numpy as np

DIGITS=tuple(range(15,21))
LABEL=re.compile(r'(?:^|\n)Score: ([0-5])(?=$|\s|[.,;:!?)](?!\d))')
def first_score(tok, generated_ids):
    """Character prefix is checked against actual IDs; later valid marks never replace the first."""
    decode=lambda ids:tok.decode(ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    t=decode(generated_ids)
    for mark in LABEL.finditer(t):
        left=t[:mark.start(1)]
        v=int(mark[1])
        if tok.encode(left+str(v),add_special_tokens=False)!=tok.encode(left,add_special_tokens=False)+[DIGITS[v]]:
            raise ValueError('first legal numeral is not aligned to one native digit')
        for j,k in enumerate(generated_ids):
            if k==DIGITS[v] and decode(generated_ids[:j])==left and decode(generated_ids[:j+1])==left+str(v):
                return j,v
        raise ValueError('first legal numeral has no matching natural position')
    return None

def distribution(logits):
    v=np.asarray(logits,dtype=np.float64)
    if v.ndim!=1 or not np.isfinite(v).all():raise ValueError('invalid full-vocabulary logits')
    d=v[list(DIGITS)];w=np.exp(d-d.max());w/=w.sum()
    z=np.exp(d-v.max()).sum()/np.exp(v-v.max()).sum()
    return float(w@np.arange(6)),float(z),w

def reproducible_seed(root,task,id,slot):
    key=f'{root}|{task}|{id}|{slot}'.encode()
    return int.from_bytes(hashlib.sha256(key).digest()[:8],'big')%(2**63-1)

def winning_slot(scores):
    a,b=scores
    if a is None or b is None or a==b:return None
    return 0 if a>b else 1

def pool_pair(scores,texts):
    valid=[i for i,s in enumerate(scores) if s is not None]
    if not valid:return None
    hi=max(scores[i] for i in valid);lo=min(scores[i] for i in valid)
    if not hi>lo:return None
    return next(((i,j) for i in valid if scores[i]==hi and len(texts[i])<=2500 for j in valid
                 if scores[j]==lo and texts[i].strip()!=texts[j].strip()),None)

def mcnemar_greater(b,c):
    return sum(comb(b+c,k) for k in range(b,b+c+1))/2**(b+c)

def gain_interval(first,second):
    diff=[int(a)-int(b) for a,b in zip(first,second,strict=True)]
    rng=random.Random(20261130)
    means=[sum(rng.choices(diff,k=len(diff)))/len(diff) for _ in range(10000)]
    return tuple(map(float,np.quantile(means,[.025,.975],method='linear')))

def flags(v):
    public=(v['mechanical_ok']==4 and v['short_ok']>=65 and v['near_ok']>=49 and v['long_ok']>=146
            and v['public_nontie_pairs']>=232)
    pool=v['legal_groups']>=12 and v['spread_groups']>=8
    return dict(instrument=v['instrument'],public=public,pool=pool,pass_all=v['instrument'] and public and pool)

def route(complete,d,s,b,c):
    if not complete:return 'RETURN_INCOMPLETE'
    df,sf=flags(d),flags(s)
    if df['pass_all'] and sf['pass_all']:
        return 'REVIEW_S' if b-c>=9 and mcnemar_greater(b,c)<=.05 else 'REVIEW_D'
    if df['pass_all']:return 'REVIEW_D'
    if sf['pass_all']:return 'REVIEW_S'
    if not (df['instrument'] or sf['instrument']):return 'CLOSE_INSTRUMENT'
    if not any(x['instrument'] and x['public'] for x in (df,sf)):return 'CLOSE_PUBLIC'
    return 'CLOSE_POOL'

def instrument_ok(sections,groups=None):
    """Lists hold finite Z for located marks, None for missing. Mechanical, public, self independently."""
    required={'anchor':(8,8),'public':(580,551)}
    if groups is not None:required['self']=(112,107)
    for name,(n,minimum) in required.items():
        zs=sections[name]
        if len(zs)!=n:raise ValueError('incomplete '+name)
        observed=[z for z in zs if z is not None]
        if (len(observed)<minimum or not all(isfinite(z) and .5<=z<=1.000000000001 for z in observed)
            or sum(observed)/len(observed)<.9):return False
    if groups is not None:
        if len(groups)!=16 or any(len(g)!=7 for g in groups):raise ValueError('incomplete pools')
        return all(sum(z is not None for z in g)>=6 for g in groups)
    return True

def group_diagnostics(scores,texts):
    if len(scores)!=7 or len(texts)!=7:raise ValueError('K must be 7')
    clean=[s if t.strip() else None for s,t in zip(scores,texts)]
    obs=[s for s in clean if s is not None]
    spread=max(obs)-min(obs) if obs else None
    pair=pool_pair(clean,texts)
    return dict(legal=pair is not None,pair=pair,spread=spread,spread_group=pair is not None and spread>=.10,
                all_ge_4p9=bool(len(obs)==7 and min(obs)>=4.9),
                all_le_0p1=bool(len(obs)==7 and max(obs)<=.1))
