"""Certified signs on the whole positive-temperature axis from exact archived scores.
The independent check uses an unrelated Descartes subdivision."""
import math,itertools
from fractions import Fraction
from collections import Counter
def clean(raw):
 return tuple(sorted((k,w)for k,w in raw.items()if w))
def score(a,b,k=0):
 # k=0 uses 1--5 expectation. k>0 uses the indicator grade>k.
 c=Counter()
 for i,x in enumerate(a,1):
  for j,y in enumerate(b,1):
   w=i-j if k==0 else int(i>k)-int(j>k)
   c[x+y]+=w
 return normal(clean(c))
def normal(p):
 if not p:return ()
 n=p[0][0];h=math.gcd(*(q for k,q in p))
 return tuple((k-n,q//h)for k,q in p)
def sgn(i):return 1 if i>0 else -1 if i<0 else 0
def ev(p,x):
 if x==1:return sgn(sum(v for k,v in p))
 n=x.numerator;d=x.denominator
 if d==1:return sgn(sum(v*pow(n,k)for k,v in p))
 assert not d&(d-1)
 b=d.bit_length()-1
 a=0;high=j=p[-1][0]
 for k,v in reversed(p):
  a=a*pow(n,j-k)+(v<<(b*(high-k)));j=k
 return sgn(a)
def chain(p):
 # dP_i / dx is a positive multiple of P_{i+1} for x>0.
 q=[]
 while p:
  q.append(p)
  p=normal(tuple((k-1,v*k)for k,v in p if k))
 return q
def varia(ch,x):
 signs=[y for p in ch if (y:=ev(p,x))]
 return signs[0],sum(x*y<0 for x,y in zip(signs,signs[1:]))
def midpoint(p,x,y):
 m=(x+y)/2
 while ev(p,m)==0:m=(m+y)/2
 return m
def roots(p):
 if not p:return 0,[]
 ch=chain(p);left,l=varia(ch,1);right=sgn(p[-1][1])
 # For x >= H, the leading monomial dominates all others. Also applies to derivative chain.
 H=max(2,2+sum(abs(c)for _,c in p[:-1])//abs(p[-1][1]))
 if l==0:assert left==right;return left,[]
 intervals=[]
 def split(a,b,c,d,low,top,depth):
  assert 0<=c-d and (low!=top)==bool((c-d)%2)
  if c==d:return
  if c-d==1:
   intervals.append([a,b,low]);return
  # An even variation drop can occur in a derivative alone.
  # In that case certify a zero-free interval directly by bounding monomials.
  if low==top and depth>=2 and a>1:
   den=max(a.denominator,b.denominator)
   la=(den//a.denominator)*a.numerator
   hb=(den//b.denominator)*b.numerator
   M=p[-1][0]
   lower=sum(low*v*pow(la if v*low>0 else hb,k)*pow(den,M-k)for k,v in p)
   if lower>0:return
  if depth>80:raise ValueError('unresolved multiplicity: stop, no epsilon')
  q=midpoint(p,a,b);e,n=varia(ch,q)
  split(a,q,c,n,low,e,depth+1);split(q,b,n,d,e,top,depth+1)
 split(Fraction(1),Fraction(H),l,0,left,right,0)
 return left,intervals
def refine(p,t):
 a,b,s=t
 q=midpoint(p,a,b)
 if ev(p,q)==s:t[0]=q
 else:t[1]=q
def indexed(data):
 for root,d in data.items():
  raw=list(d['rows'].values())
  for i,j in itertools.combinations(range(len(raw)),2):
   yield root,i,j,raw[i],raw[j]

