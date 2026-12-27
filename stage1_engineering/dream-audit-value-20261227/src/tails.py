"""Exact joint success floor; a review unit is a candidate vs the fixed R."""
from math import comb
from functools import lru_cache
from fractions import Fraction
@lru_cache(None)
def tail(g,l):
 assert g>=0 and l>=0
 return Fraction(sum(comb(g+l,k)for k in range(l+1)),1<<(g+l))
def meets(g,l):return g>l and tail(g,l)<=Fraction(1,20)
@lru_cache(None)
def need(total,base):
 # Smallest required overlap at fixed numbers of new and old successes.
 if total<=base or total-base<5:return None
 lo=-1;hi=base
 while lo+1<hi:
  m=(lo+hi)//2
  if meets(total-m,base-m):hi=m
  else:lo=m
 assert meets(total-hi,base-hi) and (not hi or not meets(total-hi+1,base-hi+1))
 return hi
@lru_cache(None)
def bounds(f,h,b,a,c,q0,qb,qh,qd):
 # f known successes; h,b totals of H,B; a,c retained H,B successes.
 # q0 neither, qb B only, qh H only, qd both.
 q=q0+qb+qh+qd
 assert 0<=a<=min(f,h) and 0<=c<=min(f,b)
 assert a+qh+qd<=h and c+qb+qd<=b and min(q0,qb,qh,qd)>=0
 def hit(k,all_orders=False):
  H=need(f+k,h);B=need(f+k,b)
  if H is None or B is None:return False
  if all_orders:
   # least overlap against each baseline at fixed k. Failures need not be compatible.
   return a+max(0,k-q0-qb)>=H and c+max(0,k-q0-qh)>=B
  t=min(k,qd);reqH=max(0,H-a-t);reqB=max(0,B-c-t)
  return reqH<=qh and reqB<=qb and reqH+reqB<=k-t
 def find(robust):
  if not hit(q,robust):return None
  u=-1;v=q
  while u+1<v:
   mid=(u+v)//2
   if hit(mid,robust):v=mid
   else:u=mid
  assert hit(v,robust) and (not v or not hit(v-1,robust))
  return v
 optimistic=find(False);guarantee=find(True)
 assert (optimistic is None and guarantee is None) or 0<=optimistic<=guarantee<=q
 return optimistic,guarantee
def paired(s,t,shared):
 g=s-shared;l=t-shared
 return dict(win=g,loss=l,net=g-l,both=shared,exact=str(tail(g,l)),p=float(tail(g,l)),yes=meets(g,l))
def profile(s,h,b):
 f,r,rmax,a,c,q0,qb,qh,qd=s[:9]
 q=q0+qb+qh+qd
 mi,ma=bounds(f,h,b,a,c,q0,qb,qh,qd)
 def at(note):
  new=f+q*note
  return {'H':paired(new,h,a+(qh+qd)*note),'B':paired(new,b,c+(qb+qd)*note)}
 lo,hi=at(0),at(1)
 assert all(t['yes']for t in hi.values())==(mi is not None)
 return dict(positive=[f,f+q],negative=[r,rmax],open=q,open_by_control={'neither':q0,'B':qb,'H':qh,'both':qd},
             no_missing_wins=lo,all_missing_win=hi,minimum_both=mi,guarantee_both=ma)
