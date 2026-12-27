"""Informational feasibility. Strict Y is the original two-positive endpoint."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
def ledger(case):
 rows=[z for z in local('private/rows.json') if z['case']==case]
 n=len(rows)
 cr=case=='cross'
 count=Counter();hist=Counter();slices=defaultdict(Counter)
 for r in rows:
  g=[a['grade'] if a else '-' for a in r['items']]
  active=r['scored'];possible='Y' in g
  order=[j for j in (r['default'],*list(range(len(g)))) if j is not None and r['items'][j]]
  short=min(order,key=lambda j:r['items'][j]['L'],default=None)
  old=r['default'];isold=old is not None and g[old]=='Y';islong=short is not None and g[short]=='Y'
  for k in (count,slices[r['kind']]):
   k.update(n=1,always_Y=int(set(g)-{'-'}=={'Y'}),first=int(isold),short=int(islong),any_Y=int(possible),scored=int(active),risk=int(active and isold and len(set(g))>1 and possible),rescue=int(not isold and possible),no_Y=int(not possible),differs_short=int(isold!=islong))
   if cr:k.update(H=int(g[0]=='Y'),B=int(g[1]=='Y'))
  hist[''.join(g) if cr else ','.join(sorted(set(g)))]+=1
 out=dict(size=n,counts=dict(count),per_group=slices,statuses=hist)
 if cr:
  assert n==459 and count['first']==194 and count['rescue']==43 and count['risk']==59 and count['any_Y']==237
  frontier=[]
  for lost in range(60):
   need=next((g for g in range(44) if tail(g,lost)<=.05),None)
   frontier.append(dict(lost=lost,need_gain=need,minimum_correct_in_102=(None if need==None else 59-lost+need)))
  out['frontier_only_vs_B']=frontier
  out['joint_minimum_for_two_sources']=min(u+v for u in range(44) for v in range(60) if tail(u,59-v)<=.05 and tail(v,43-u)<=.05)
  samples=[.5,.55,.6,.65,.7,.75,.8]
  out['joint_power_two_simple_only']={str(p):sum(math.comb(43,u)*math.comb(59,v)*p**(u+v)*(1-p)**(102-u-v) for u in range(44) for v in range(60) if tail(u,59-v)<=.05 and tail(v,43-u)<=.05) for p in samples}
 else:
  assert n==138 and count['first']==44 and count['any_Y']==75 and count['short']==47
 return out
z={k:ledger(k)for k in ['cross','same']}
z['assumptions']='102 success-discordant questions, equal IID probability to pick the single Y. One-sided exact McNemar vs fallback-to-B and H only; necessary, not sufficient, no model claims.'
write('checks/opportunity.json',z)
print(canon(dict(cross=z['cross']['counts'],same=z['same']['counts'],minimum=z['cross']['joint_minimum_for_two_sources'],power=z['cross']['joint_power_two_simple_only'])))
