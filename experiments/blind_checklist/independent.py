"""Alternative implementation: token-boundary enumeration, logsumexp and explicit sign tables."""
import math
import re
import numpy as np

def marker_ids(role,ids,decode):
    seq=list(ids)
    if seq[-1] in (151643,151645):seq.pop()
    if role=='Q':return ()
    if role=='A':
        for j,k in enumerate(seq):
            if 15<=k<=20 and decode(seq[:j]).rstrip().endswith('Score:'):return (j,)
        return None
    text=decode(seq)
    # Enumerate literal occurrences; reject if an extra label has no usable token.
    ans=[]
    for marker in re.finditer(r'Score [AB]:',text):
        if marker.start() and (text[marker.start()-1].isalnum() or text[marker.start()-1]=='_'):continue
        target='Score A:' if len(ans)==0 else 'Score B:'
        if marker[0]!=target or len(ans)==2:return None
        found=[]
        for i,x in enumerate(seq):
            if not 15<=x<=20: continue
            p=decode(seq[:i])
            if not p.startswith(text[:marker.end()]) or p[marker.end():].strip(' \t'):continue
            if not text.startswith(p+str(x-15)):continue
            rest=text[len(p)+1:]
            if rest and not rest[0].isspace() and not (rest[0] in '.,;:!?)' and not rest[1:2].isdecimal()):continue
            if decode(seq[:i+1])==p+str(x-15):found.append(i)
        if len(found)!=1:return None
        ans.append(found[0])
    return tuple(ans) if len(ans)==2 else None

def read_logits(data):
    import scipy.special as sp
    x=np.array(data,dtype='float64')
    v=x[15:21]
    rec={'digit':int(x.argmax())-15,'Z':float(np.exp(sp.logsumexp(v)-sp.logsumexp(x)))}
    for t in (1,3):rec['u'+str(t)]=math.fsum(i*p for i,p in enumerate(sp.softmax(v/t)))
    if rec['digit'] not in range(6) or not math.isfinite(rec['Z']):raise ValueError
    return rec

def micro_counts(ids,scores,edge_table,cert):
    def get(key):
        row=scores[key]
        return [x['u3'] for x in row] if row else None
    ok=sum(bool(i['nonempty']) and i['stop']=='EOS' and i['n']<192 for i in ids)
    fs=[0,0];correct=[0,0]
    for k,w in edge_table.items():
        single=[get('A-'+v) for v in w]
        a=get('B-'+k+'-AB');b=get('B-'+k+'-BA')
        if k not in cert:
            fs[0]+=sum(t is not None for t in single)
            fs[1]+=int(a is not None)+int(b is not None)
            continue
        gold=cert[k]
        if all(single):correct[0]+=int(single[gold][0]>single[1-gold][0])
        if a and b:correct[1]+=int((a[gold]-a[1-gold])>(b[gold]-b[1-gold]))
    return [ok,*fs,*correct]
