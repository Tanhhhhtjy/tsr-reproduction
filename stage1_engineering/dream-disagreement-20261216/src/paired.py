"""Exact (no Monte Carlo) percentile bootstrap conditional on this set of questions."""
from functools import lru_cache
from math import comb
@lru_cache(None)
def interval(n,g,l):
 assert n>0 and 0<=g+l<=n and min(g,l)>=0
 hist=[1]
 for _ in range(n):
  nxt=[0]*(len(hist)+2)
  for i,k in enumerate(hist):
   nxt[i]+=l*k;nxt[i+1]+=(n-g-l)*k;nxt[i+2]+=g*k
  hist=nxt
 cum=0;ci=[]
 for i,k in enumerate(hist):
  cum+=k
  for j in (1,39):
   if 40*(cum-k)<j*n**n<=40*cum:ci.append(i-n)
 assert cum==n**n and len(ci)==2
 return [100*z/n for z in ci]
def pval(g,l):
 return min(1., 2*sum(comb(g+l,t) for t in range(min(g,l)+1))/2**(g+l))
def paired(a,b):
 assert len(a)==len(b) and all(x in (0,1) for x in list(a)+list(b))
 n=len(a)
 if not n:return None
 g=sum(x and not y for x,y in zip(a,b));l=sum(y and not x for x,y in zip(a,b))
 return dict(n=n,target=sum(a),reference=sum(b),gain=g,loss=l,net=g-l,unchanged=n-g-l,pp=100*(g-l)/n,ci=interval(n,g,l),two_sided=pval(g,l),directional=pval(g,l)<=.05 and interval(n,g,l)[0]>0,zero_change_95_upper=(1-.05**(1/n)) if g+l==0 else None)
def sim_power(n,discordance,effect):
 # unconditional two-sided sign test, desired direction only
 assert 0<discordance<=1 and 0<=effect<=discordance
 theta=.5+effect/discordance/2
 return sum(comb(n,j)*discordance**j*(1-discordance)**(n-j)*sum(comb(j,k)*theta**k*(1-theta)**(j-k) for k in range(j//2+1,j+1) if pval(k,j-k)<=.05) for j in range(1,n+1))

