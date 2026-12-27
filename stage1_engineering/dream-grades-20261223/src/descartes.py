"""Count ALL real roots strictly above one by Descartes & exact homographic subdivision."""
import math
from collections import Counter
from fractions import Fraction
table=[[1]]
def pascal(n):
 while len(table)<=n:
  last=table[-1];table.append([1]+[a+b for a,b in zip(last,last[1:])]+[1])
 return table[n]
def rise(fl):
 # integer coefficients in (x+1) in ascending powers of x.
 out=[0]*(1+max(fl))
 for k,v in fl.items():
  if not v:continue
  for j,x in enumerate(pascal(k)):out[j]+=v*x
 return {k:x for k,x in enumerate(out)if x}
def binary(a):return (a>0)-(a<0)
def changes(polynom):
 vals=[v>0 for j,v in sorted(polynom.items())if v]
 return sum(a!=b for a,b in zip(vals,vals[1:]))
def pos(coeff,depth=0):
 n=changes(coeff)
 if n<=1:return n
 if depth>48:raise ArithmeticError('unverified roots')
 # Bound an interval (0,h) and (h,+inf) separately by t=h/(1+x),h*(1+x).
 # If the split is a root, remove it at zero after shift and count it once.
 s=min(coeff)
 degree=max(coeff)-s
 h=5 if not depth else 0
 w={k-s:v<<(h*(s+degree-k))for k,v in coeff.items()if v}
 shift=rise(w)
 flip=rise({degree-k:v for k,v in w.items()})
 assert (0 in shift)==(0 in flip)
 hit=0
 while hit not in shift:hit+=1
 assert hit<=1
 return pos(shift,depth+1)+pos(flip,depth+1)+hit
def power_polys(a,b):
 # Subtract products at all four grade cut points. Their sum gives the expectation numerator.
 polys=[]
 for k in (1,2,3,4):
  pos1=Counter(x+y for x in a[k:]for y in b[:k])
  neg1=Counter(x+y for x in b[k:]for y in a[:k])
  pos1.subtract(neg1)
  polys.append(pos1)
 e=Counter()
 for c in polys:e.update(c)
 return [dict((k,v)for k,v in f.items()if v)for f in [e]+polys]
def inspect_poly(p):
 if not p:return 0,0
 lower=min(p);g=math.gcd(*(x-lower for x in p)) or 1
 polynomial={(x-lower)//g:c for x,c in p.items()}
 shifted=rise(polynomial)
 s=binary(shifted[min(shifted)])
 n=pos(shifted)
 assert binary(shifted[max(shifted)])==s*(-1)**n
 return s,n
def at(p,x):
 # Sign immediately on the right of x=1, or exactly at the requested rational x>1.
 if not p:return 0
 if x==1:return inspect_poly(p)[0]
 lo=min(p);hi=max(p);a=x.numerator;b=x.denominator
 return binary(sum(v*a**(i-lo)*b**(hi-i)for i,v in p.items()))

