"""Finite latent laws, keeping first-hit dependence unrestricted across the two models."""
from fractions import Fraction as F
from functools import lru_cache
from math import comb,prod,lcm
from itertools import product
def Z(x,y):return comb(7-x,3)*comb(7-y,4)+comb(7-x,4)*comb(7-y,3)
def law(n,m):
    assert 1<=m<=n
    return {i:F(comb(n-i,m-1),comb(n,m))for i in range(1,n+2-m)}
@lru_cache(None)
def make(state,tier):
    z={0:F(1)};head={1:F(1)};rows=[]
    if state=='0':return ([(0,F(0),z,z)],z)
    n=int(state[0]); assert 1<=n<=7
    if tier=='A' and state.endswith('y'):
        return ([(m,F(1),head,head)for m in range(1,n+1)],head)
    ns=n-int(tier=='A')
    ref={i+int(tier=='A'):F(0)for i in range(1,ns+1)}
    for m in range(1,ns+1):
        for i,q in law(ns,m).items():ref[i+int(tier=='A')]+=q*F(2,3)**(m-1)
        tail={i+1:q for i,q in law(n-1,m).items()} if m<n else head
        if tier=='A':
            assert state.endswith('n')
            rows.append((m,F(0),head,tail))
        else:
            f=int(state[2]);assert 1<=f<=n
            # At fixed m the possible first-position success probabilities are between these extremes.
            a=max(0,m+f-n);b=min(f,m)
            r=1 if tier=='B' else 2
            bounds={F(a,a+r*(f-a)),F(r*b,r*b+f-b)}
            for p in sorted(bounds):
                if m==n:assert p==1
                rows.append((m,p,head,tail))
    tot=sum(ref.values())
    return rows,{k:v/tot for k,v in ref.items()}
def point(h,t,c,d,v):
    if c:
        for i,a in h.items():
            for j,b in t.items():v[d[i,j]]+=a*b*c
def system(code,tier):
    h,t=code.split(',')
    H,u=make(h,tier);T,v=make(t,tier)
    coord=list(product(sorted(u),sorted(v)));d={c:k for k,c in enumerate(coord)}
    target=[u[i]*v[j] for i,j in coord];assert sum(target)==1 and min(target)>0
    laws=set()
    def merged(rows):
        opts={}
        for m,p,y0,y1 in rows:
            if m not in opts:opts[m]=([p],y0,y1)
            else:opts[m][0].append(p)
        return [(m,min(a),max(a),y,b) for m,(a,y,b) in opts.items()]
    for (m,p0,p1,y0,y1),(r,q0,q1,z0,z1)in product(merged(H),merged(T)):
        # Vertices also include the kinks of min(p,q) and max(0,p+q-1).
        corners=set(product((p0,p1),(q0,q1)))
        for a in (p0,p1):
            for b in (a,1-a):
                if q0<=b<=q1:corners.add((a,b))
        for b in (q0,q1):
            for a in (b,1-b):
                if p0<=a<=p1:corners.add((a,b))
        for p,q in corners:
            for z in {min(p,q),max(F(0),p+q-1)}:
                row=[F(0)]*len(coord)
                point(y0,z0,z,d,row);point(y0,z1,p-z,d,row)
                point(y1,z0,q-z,d,row);point(y1,z1,1-p-q+z,d,row)
                assert sum(row)==1 and min(row)>=0
                den=lcm(*(k.denominator for k in row))
                vals=tuple(int(x*den)for x in row)
                assert sum(vals)==den and den>0
                laws.add((Z(m,r),den,vals))
    return coord,target,sorted(laws)
