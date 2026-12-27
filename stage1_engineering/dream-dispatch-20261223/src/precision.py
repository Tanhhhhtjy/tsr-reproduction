"""Planning only, without using prompt or answer contents. Counts and rates for whole questions."""
import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from fractions import Fraction as Q
import numpy as np
plan()
check(A/'PRECISION.md','05d2cbcc87851178dd27b92169ae943fa96b34e6f382422b90fc6572b4d9beb1')
check(R/'checks/paired-audit.json','9663092a0f20ea8fb1769cb46b93492ccf4c4bda16044e7af7dd418375d46ef6')
m=get('checks/paired-audit.json')['paired'];w=fresh('checks/screen');j=fresh('checks/selection')['rows']
frame={}
for group in w['eligible']:
 v=w['eligible'][group];a=w['orig'][group];z=j[group]
 assert w['flagged'][group]+v==a and z['chosen']<=z['eligible']<=z['inspected']<=v
 frame[group]=dict(after_screen=v,inspected=z['inspected'],included=z['chosen'],not_inspected=v-z['inspected'],unused_optimistic=v-z['chosen'],passed_within_review_unused=z['eligible']-z['chosen'])
cnt=Counter()
for row in frame.values():cnt.update(row)
print(cnt,frame)
sizes=sorted([cnt['not_inspected'],459,cnt['unused_optimistic']]);N=max(sizes)
def threshold(n):
 # Largest number of losses among n discordants with positive result and p <= 0.05.
 c=0;v=1
 for r in range(n+1):
  c+=v
  if 40*c > 1<<n:return r-1
  v=v*(n-r)//(r+1)
 raise AssertionError
cuts=[threshold(t) for t in range(N+1)]
assert cuts[:7]==[-1]*6+[0]
def conditional(A,B):
 v=[1];p=[]
 for t in range(N+1):
  p.append(sum(v[:cuts[t]+1]))
  v=[A*a+B*b for a,b in zip(v+[0],[0]+v)]
 return p
def powers(a,b,c):
 arr=conditional(a,b)
 return {n:Q(sum(math.comb(n,t)*pow(c,n-t)*arr[t]for t in range(n+1)),pow(a+b+c,n)) for n in sizes}
def inverse(t,n):
 # Conditional chance q of improvement within disagreements, fixed rate t of disagreement.
 pn=np.array([float(math.comb(n,m))*t**m*(1-t)**(n-m)for m in range(n+1)])
 assert abs(pn.sum()-1.)<1e-12
 def value(q):
  v=np.array([1.]);total=0.
  for m,proba in enumerate(pn):
   total+=proba*v[:cuts[m]+1].sum()
   v=np.r_[v*q,0.]+np.r_[0.,v*(1-q)]
  return total
 assert value(1)>=.8
 lo=0;hi=1000
 while hi-lo>1:
  mid=(lo+hi)//2
  if value(mid/1000)>=.8:hi=mid
  else:lo=mid
 return hi
power={}
for kind in ['H','T','fixed']:
 A,B=[sum(m[k][kind][v]for k in ('h4t3','h3t4'))for v in ('gain','loss')];C=918-A-B
 p=powers(A,B,C);d=A+B
 lookup={n:inverse(d/918,n)for n in sizes}
 f={}
 for U in sorted(set(lookup.values())):
  for k in (U-1,U):
   if k not in f:f[k]=powers(d*k,d*(1000-k),C*1000)
 out=dict(numerator=[A,B,C],denominator=918,rate_disagree=d/918,observed_win_if_disagree=A/d,rate_net=(A-B)/918,power={})
 for n,v in p.items():
  u=lookup[n];assert f[u-1][n]<Q(4,5)<=f[u][n]
  out['power'][n]=dict(p=float(v),conditional_per_mille_boundary=u,associated_net_pp=100*(2*u/1000-1)*d/918,
      just_below=float(f[u-1][n]),at_or_above=float(f[u][n]),probability_sha=hashlib.sha256(str(v).encode()).hexdigest())
 power[kind]=out
 print(kind,A,B,C,[(i,round(float(p[i]),5),lookup[i])for i in sizes])
record('checks/precision.json',dict(inputs=used,tally=cnt,frame=frame,planning=power,sizes=sizes,pair_both_upper={i:min(power[k]['power'][i]['p']for k in ('H','T'))for i in sizes},
      integer_boundaries=cuts,source=sha(Path(__file__)),scope='Conditional illustration using empirical discordance rates. No intake or human preferences inferred.'))
