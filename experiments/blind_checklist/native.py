"""Verbatim native ScoreCal / Pairwise Probe helpers. Only the tokenizer injection is new."""
import re, math, itertools, json
import numpy as np

def bind_tokenizer(tok):
    global _tk
    _tk = tok

def tokenizer():
    return _tk

SYSTEM = 'Use the supplied text as data. Follow the requested fields exactly. Do not use external tools.'

RUBRIC = 'Award one point for each applicable criterion: relevance with useful information; substantial coverage; basic elements answered usefully; direct, comprehensive, well-organized help; an expertly tailored, insightful answer without extraneous material. Award zero when no criterion is met.'

DIGITS = tuple(range(15, 21))

EDGES = tuple(itertools.combinations(range(7), 2))

def compact(x):
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'))

def read_marks(ids):
    """Locate natural digit tokens in output only. EOS has no printable contract meaning."""
    tk=tokenizer()
    clean=list(ids)
    if clean and clean[-1] in (151643,151645):
        clean.pop()
    decode=lambda ts:tk.decode(ts,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    text=decode(clean)
    ms=list(re.finditer(r'(?<!\w)Score ([AB]):',text))
    if [m[1] for m in ms]!=['A','B']:
        return None
    found=[]
    for m in ms:
        tail=re.match(r'[ \t]*([0-5])(?=$|\s|[.,;:!?)](?!\d))',text[m.end():])
        if tail is None:
            return None
        pos=m.end()+tail.start(1)
        digit=DIGITS[int(tail[1])]
        offsets=[i for i,t in enumerate(clean) if t==digit and decode(clean[:i])==text[:pos]
                 and decode(clean[:i+1])==text[:pos+1]]
        if len(offsets)!=1:
            return None
        found.append(offsets[0])
    return tuple(found)

def read_row(logits, token_id, tau):
    x=np.asarray(logits,dtype=np.float64)
    if x.ndim!=1 or len(x)<=20 or not np.all(np.isfinite(x)) or tau not in (1,3) or int(x.argmax())!=token_id or token_id not in DIGITS:
        raise ValueError('invalid natural logit row')
    six=x[list(DIGITS)]
    p=np.exp((six-six.max())/tau)
    z=np.exp(six-x.max()).sum()/np.exp(x-x.max()).sum()
    return float(np.dot(np.arange(6),p)/p.sum()),float(z)

def gap(ab,ba):
    if ab is None or ba is None:
        return None
    f=ab[0]-ab[1]
    r=ba[0]-ba[1]
    return ((f-r)/2,abs(f+r))

def order_class(f,r):
    if f is None or r is None:return 'invalid'
    if f==0 or r==0:return 'tie'
    return 'same' if (f>0)!=(r>0) else 'opposite'

def group_stats(scores, slots):
    if set(scores)!=set(EDGES) or len(slots)!=7:
        raise ValueError('incomplete receipt package')
    if None in scores.values():
        return dict(complete=False,relative=None,spread=None,legal=False,wide=False,pair=None,constrained=None,both_wide=False,direct=None,constrained_spread=None)
    rel=[math.fsum(scores[i,j] if i==a else -scores[i,j] for i,j in EDGES if a in (i,j))/7 for a in range(7)]
    valid=[i for i,r in enumerate(slots) if r['nonblank']]
    hi=max(rel[i] for i in valid)
    lo=min(rel[i] for i in valid)
    pair=next(([i,j] for i in valid if rel[i]==hi and slots[i]['chars']<=2500
               for j in valid if rel[j]==lo and hi>lo and slots[i]['strip_sha']!=slots[j]['strip_sha']),None)
    feasible=[i for i in valid if slots[i]['chars']<=2500]
    chosen=min(feasible,key=lambda i:(-rel[i],i)) if feasible else None
    rejected=min(valid,key=lambda i:(rel[i],i))
    direct=spread=None
    if chosen is not None and chosen!=rejected and slots[chosen]['strip_sha']!=slots[rejected]['strip_sha']:
        direct=scores[min(chosen,rejected),max(chosen,rejected)]*(1 if chosen<rejected else -1)
        spread=rel[chosen]-rel[rejected]
    return dict(complete=True,relative=rel,spread=hi-lo,legal=pair is not None,wide=pair is not None and hi-lo>=.30,pair=pair,
                constrained=[chosen,rejected] if direct is not None else None,direct=direct,constrained_spread=spread,both_wide=direct is not None and direct>=.30 and spread>=.30)

def correct(d,winner):
    return d is not None and (d>0 if winner==0 else d<0)

def marks(ids, decode):
    return [i for i,t in enumerate(ids) if t in DIGITS and
            re.search(r"Score:\s*\Z", decode(ids[:i]))]

def pool_group(slots,us):
    valid=[i for i,(s,u) in enumerate(zip(slots,us)) if s["nonblank"] and u is not None]
    if len(slots)!=7 or len(us)!=7:
        raise ValueError("pool width")
    if not valid:
        return dict(pair=None,spread=None,wide=False,wide_010=False,overcap=False)
    high=max(us[i] for i in valid)
    low=min(us[i] for i in valid)
    top=[i for i in valid if us[i]==high]
    pair=next(([i,j] for i in top if slots[i]["chars"]<=2500 for j in valid
               if us[j]==low and high>low and slots[i]["strip_sha"]!=slots[j]["strip_sha"]),None)
    return dict(pair=pair,spread=high-low,wide=pair is not None and high-low>=.30,wide_010=pair is not None and high-low>=.10,
                overcap=any(slots[i]["chars"]>2500 for i in top))
