"""Questions are independent for deterministic endpoint extrema. Ties in vote keys are not independent."""
from pathlib import Path
import os,sys,math,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from orig import *
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
o=archive(F,'run/order.json');votes=archive(F,'run/votes.json');a=archive(F,'checks/ballots.json')
plan=local('checks/reserve-rows.json');primary=local('checks/reserve.json')['summary']
assert hfile(F/'run/votes.json')==a['vote_map']
def grade(k):
 if k is None:return 'missing'
 return {'YY':'Y','NN':'N'}.get(''.join(votes[k]),'U') if k in votes else '?'
def endpoints(h,b,v):
 a0=v.get(h[0],False) if h else False
 second=v.get(h[1],False) if len(h)>1 else False
 late=v.get(b,False)
 anyh=any(v[k] for k in h)
 x=a0 or second;y=a0 or late
 return dict(first=int(a0),same=int(x),temp=int(y),delta=int(y)-int(x),
           later_alone=int(y and not x),same_alone=int(x and not y),
           also_found=int(y and not a0 and anyh),extra_supply=int(y and not anyh),total_extra=int(y and not a0))
def enumerate_topic(r):
 i=r['root'];h=o[i]['h']['order'];b=o[i]['b']['first'];ids=list(dict.fromkeys(h+([b] if b else [])))
 truth={k:grade(k) for k in ids}
 unknown=[k for k in ids if truth[k]=='?']
 disagree=[k for k in ids if truth[k]=='U']
 assert b is None or grade(b)!='?'
 complete=[]
 for f in itertools.product([False,True],repeat=len(disagree)):
  outcomes=set()
  for k in itertools.product([False,True],repeat=len(unknown)):
   v={z:t=='Y' for z,t in truth.items()}
   v.update(zip(disagree,f));v.update(zip(unknown,k))
   record=endpoints(h,b,v);outcomes.add(tuple(record.values()))
  assert len(outcomes)==1
  complete.append((record,sum(f)))
 points={z:dict(low=min(u[z] for u,n in complete),high=max(u[z] for u,n in complete),strict=complete[0][0][z],permissive=complete[-1][0][z]) for z in record}
 # Independent logical bounds on non-overlapping keys. For this archive a switch of verdict can never be made differently for the same answer.
 a0=grade(h[0] if h else None);alt=grade(h[1] if len(h)>1 else None);l=grade(b)
 if a0=='Y':
  assert points['delta']['low']==points['delta']['high']==0
 else:
  assert '?' not in (a0,alt,l)
  x0=alt=='Y';x1=alt in ['Y','U'];y0=l=='Y';y1=l in ['Y','U']
  lo=int(y0)-int(x1);hi=int(y1)-int(x0)
  if a0=='U':lo=min(0,lo);hi=max(0,hi)
  assert (lo,hi)==(points['delta']['low'],points['delta']['high'])
  assert points['same_alone']['low']==int(a0!='U' and x0 and not y1)
  assert points['later_alone']['low']==int(a0!='U' and y0 and not x1)
  if b and b in h:assert points['extra_supply']['high']==0
  else:
   assert points['extra_supply']['low']==int(y0 and all(grade(k)=='N' for k in h))
   assert points['extra_supply']['high']==int(y1 and all(grade(k)!='Y' for k in h))
 return dict(i=i,full=r['all5'],n_uncertain=len(disagree),unread=len(unknown),metrics=points,
     minimum_U_for_delta={str(j):min(n for u,n in complete if u['delta']==j) for j in sorted(set(x['delta'] for x,n in complete))})
def aggregate(rows):
 sums={f:{k:sum(r['metrics'][f][k] for r in rows) for k in ('low','high','strict','permissive')} for f in rows[0]['metrics']}
 dp={0:0}
 for r in rows:
  combined={}
  for d,ct in dp.items():
   for v,w in r['minimum_U_for_delta'].items():
    to=d+int(v)
    combined[to]=min(combined.get(to,10**9),ct+w)
  dp=combined
 assert min(dp)==sums['delta']['low'] and max(dp)==sums['delta']['high']
 assert dp[sums['delta']['strict']]==0
 return dict(n=len(rows),endpoints=sums,unresolved=sum(t['n_uncertain'] for t in rows),unread=sum(t['unread'] for t in rows),
  invariant_unread=True,mutable_delta_roots=sum(len(t['minimum_U_for_delta'])>1 for t in rows),
  min_to_erase=min((n for d,n in dp.items() if d<=0),default=None),min_to_reverse=min((n for d,n in dp.items() if d<0),default=None),frontier={str(k):v for k,v in dp.items()})
assert len(plan)==459
d=[enumerate_topic(r) for r in plan]
tables=dict(all=aggregate(d),full=aggregate([x for x in d if x['full']]))
for k,z in tables.items():
 for u,t in [('delta','delta'),('same','coverage_alt'),('temp','coverage_next'),('total_extra','next_found'),('same_alone','only_same'),('later_alone','only_later')]:assert z['endpoints'][u]['strict']==primary[k][t]
out=dict(endpoints=tables,pins=used,archive=hfile(R/'checks/reserve-rows.json'),script=hfile(Path(__file__)),plan=hfile(A/'DISPUTES.md'),rows=write('checks/dispute-rows.json',d,pretty=False))
write('checks/disputes.json',out)
for k,z in tables.items():print(k,canon({p:w for p,w in z.items() if p not in ['frontier']}))

