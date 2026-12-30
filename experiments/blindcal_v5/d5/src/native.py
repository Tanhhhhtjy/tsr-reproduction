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

def correct(d,winner):
    return d is not None and (d>0 if winner==0 else d<0)
