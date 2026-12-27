import sys,itertools,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_local import *
from collections import Counter
from fractions import Fraction as F
d=rd('checks/binding.json')
p=E/'dream-slots-20261221/checks/paired-slots.json'
assert sha(p)==d['pins'][str(p.relative_to(E))]
def groups(row,arm):
    opt=[x for x in row[arm]['slots']if not x['excluded'] and x['score']==5]
    return {x['slot'] for x in opt},{x['slot']for x in sorted(opt,key=lambda y:(y['chars'],y['key']),reverse=True)[:len(opt)//2]}
def pick(pos,upper,perm):
    for j in perm:
        if j in pos:return int(j in upper)
    return 0
def joint(x,y,m,n):
    if not x|m:return {0:F(1)}
    p=Counter()
    for i in x|m:
        for a in ([i]if i in x else x or {None}):
            for b in ([i]if i in m else m or {None}):
                p[int(a in y)-int(b in n)]+=F(1,len(x|m)*(1 if i in x else max(1,len(x)))*(1 if i in m else max(1,len(m))))
    return p
dist=[1];actual=0;mu=F();n=0;sub=[]
allorders=list(itertools.permutations(range(7)))
for r in json.loads(p.read_bytes()):
    x,y=groups(r,'h');m,b=groups(r,'b')
    a=pick(x,y,range(7))-pick(m,b,range(7))
    count=Counter(pick(x,y,j)-pick(m,b,j) for j in allorders)
    exact=joint(x,y,m,b)
    assert exact=={j:F(k,5040)for j,k in count.items()}
    nxt=[0]*(len(dist)+2)
    for j,f in count.items():
        for k,t in enumerate(dist):nxt[k+j+1]+=t*f
    sub.append(dict(root=dh(r['root'].encode()),observed=a,frequency=dict(count)))
    actual+=a;dist=nxt;n+=1;mu+=sum(j*v for j,v in exact.items())
target=abs(actual-mu)
assert sum(dist)==5040**459 and n==459 and sum((k-n)*v for k,v in enumerate(dist))==mu*sum(dist)
s=rd('checks/stress.json')['tests']
assert actual==s['H']['highest']['observed_upper_half']-s['T']['highest']['observed_upper_half']
assert abs(float(mu)-s['H']['highest']['expected']+s['T']['highest']['expected'])<1e-10
extreme=sum(v for k,v in enumerate(dist)if abs(k-n-mu)>=target)
out=dict(script=sha(Path(__file__)),decision=sha(A/'PAIRED.md'),n=n,total_permutations_checked=n*5040,
    source=sha(p),delta=actual,expected=float(mu),difference=float(target),p_post_hoc=float(F(extreme,sum(dist))),two_sided='absolute departure from conditional expectation',
    counts_sha=save('checks/simultaneous-rows.json',sub))
print(out,save('checks/simultaneous.json',out))
