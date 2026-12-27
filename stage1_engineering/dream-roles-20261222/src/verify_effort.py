"""Independent subcube recursion for certificates. Only frozen arrays and old metadata."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from functools import lru_cache
D=get('checks/optimistic-effort.json');assert D['denominator']==2450
G=get('checks/budget-rows.json')
@lru_cache(maxsize=200000)
def pessimistic(vals):
 # For each allowed number of observations, the strongest lower bound achievable.
 if len(vals)==1:return vals
 a,b=vals[::2],vals[1::2]
 one=pessimistic(a);two=pessimistic(b)
 neither=pessimistic(tuple(map(min,a,b)))
 return tuple(max(choice)for choice in zip(neither+(-10**6,),(-10**6,)+one,(-10**6,)+two))
def totals(ok,nh,nb,miss):
 # Over full allocation space, count by enumerating all subsets of the current model's seven slots.
 # Assign disjoint current win and R indices to the front and back; location never affects counts.
 n=0
 for j in (3,4):
  for a in itertools.combinations(range(7),j):
   if miss and max(a)<7-miss:continue
   count=math.comb(7,7-j)
   if min(a)>=nh:count-=math.comb(7-nb,7-j)
   n+=count
 return n-2450*(nh>0)
for state in ('fixed','paid'):
 @lru_cache(None)
 def val(nh,nb,r):
  return totals(0,nh,nb,r if state=='paid' else 0)
 for objective,direction in [('favour_mix',1),('favour_current',-1)]:
  tariff=D[state][objective];q=[0];witness_cost=witness_bound=0
  for root,k in sorted(G.items(),reverse=True):
   u=k['unknown'];a=k['input']
   orders=[];cond=tariff['witness'].get(root,{})
   witness_cost+=len(cond);possible=[]
   for count in range(1<<len(u)):
    chosen={y for j,y in enumerate(u)if count>>j&1}|set(k['positive'])
    n=sum(left in chosen for left in a['h']);m=sum(right in chosen for right in a['b'])
    observed=direction*val(n,m,a['r'])
    if all((candidate in chosen)==ok for candidate,ok in cond.items()):possible.append(observed)
    orders.append(observed)
   witness_bound+=min(possible)
   points=pessimistic(tuple(orders))
   tmp=[-10**9]*(len(q)+len(points)-1)
   for ci,oldcost in enumerate(q):
    for cj,c in enumerate(points):tmp[ci+cj]=max(tmp[ci+cj],oldcost+c)
   q=tmp
  assert q==tariff['guaranteed_units_by_budget']
  k=next(j for j,v in enumerate(q) if v>0)
  assert k==tariff['min_missing_edges']==witness_cost and q[k]==tariff['guaranteed']==witness_bound
out=dict(verified=True,curves=4,certificate_thresholds=4,known_row_costs=4*205,summary_hash=sha(R/'checks/optimistic-effort.json'))
save('checks/effort-audit.json',out)
print(out)
