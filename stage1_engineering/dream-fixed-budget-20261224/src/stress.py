"""Observable order diagnostics and joint likelihood distortion. No text or new labels."""
import sys,math
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_local import *
info=rd('checks/binding.json')
def source(k):
    f=E/k;assert sha(f)==info['pins'][k];return json.loads(f.read_bytes())
order=source('dream-fresh-20261216/run/order.json')
slots=source('dream-slots-20261221/checks/paired-slots.json')
sums={}
def choose(sub):
    n=len(sub)
    return set(sorted(sub,key=lambda x:(x['chars'],x['key']))[n-n//2:][i]['key']for i in range(n//2))
def conv(x,y):
    dest=[0]*(len(x)+len(y)-1)
    for a,i in enumerate(x):
        for b,j in enumerate(y):dest[a+b]+=i*j
    return dest
def check(seqs):
    n=Counter(k for k,b in seqs);v=sum(b for k,b in seqs)
    # Two paths: Bernoulli factors directly, or grouped binomial polynomials.
    poly=[1]
    for k,b in seqs:poly=conv(poly,[k-k//2,k//2])
    alt=[1]
    for k,m in n.items():
        c=k//2
        alt=conv(alt,[math.comb(m,i)*c**i*(k-c)**(m-i) for i in range(m+1)])
    assert poly==alt and sum(poly)==math.prod(k for k,b in seqs)
    p=min(F(1),F(2*min(sum(poly[:v+1]),sum(poly[v:])),sum(poly)))
    return dict(n=len(seqs),counts=n,observed_upper_half=v,expected=float(sum(F(k//2,k)for k,b in seqs)),exact_p=float(p),warning=p<=F(1,80))
for side,arm in (('H','h'),('T','b')):
    deck={'highest':[],'tail':[]}
    for rec in slots:
        kept=[t for t in rec[arm]['slots'] if not t['excluded']]
        if not kept:continue
        q=order[rec['root']][arm]['order']
        for kind,g in (('highest',[t for t in kept if t['score']==5]),('tail',[t for t in kept if t['key']!=q[0]])):
            if len(g)<=1:continue
            start=q[int(kind=='tail')]
            assert start in {x['key'] for x in g}
            picked=start in choose(g)
            # Count strictly higher keys without sorting.
            a=next((x['chars'],x['key'])for x in g if x['key']==start)
            assert picked==(sum((x['chars'],x['key'])>a for x in g)<len(g)//2)
            deck[kind].append((len(g),int(picked)))
    sums[side]={k:check(v)for k,v in deck.items()}
limits={}
for t in ['A','B']:
    case=rd('checks/conditional.json')['cases'][t]
    k=case['first_integer_excluded'];threshold=case['e_values'][str(k)]
    sol=rd('checks/weights-'+t+'.json')['solutions']
    n=sum(len(sol[key]['coordinates'])>1 for _,key,*rest in rd('checks/contributions-'+t+'.json'))
    limits[t]=dict(cut=k,e=threshold,at_most_joint_factor=threshold/40,variable_n=n,factor_if_equal=(threshold/40)**(1/n))
out=dict(script=sha(Path(__file__)),plan=sha(A/'STRESS.md'),tests=sums,conditional_distortion=limits,pass_counts_only=True)
print(save('checks/stress.json',out),sums,limits)
