"""Post hoc sensitivity. What does a direct relative win demonstrate about the training pair?"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
assert local('checks/anchor-audit.json')['verified']
data=local('checks/anchor-rows.json')
assert local('checks/anchor.json')['rows_sha256']==hfile('checks/anchor-rows.json')
valid={i:r for i,r in data.items() if r['edges']['BR'] is not None}
def outcomes(r,side):
 y=r['accept'][side]=='Y';n=r['accept']['R']=='N';w=all(v in (1,2) for v in r['edges'][side+'R'])
 return [y,y and n,y and w,y and n and w]
def acct(group,side):
 p=Counter()
 for i,r in valid.items():
  v=outcomes(r,side(r))
  for j,b in enumerate(v):
   if b:p[j]+=1
  if group=='ceiling':
   u=outcomes(r,'H')
   for j,b in enumerate(v):
    if not b and u[j]:p[j]+=1
 return [p[k]for k in range(4)]
def method(name):
 return lambda r:r.get(name) or 'B'
def trans(name):
 tab=[]
 for j in range(4):
  table=Counter((int(outcomes(r,'B')[j]),int(outcomes(r,method(name)(r))[j])) for r in valid.values())
  tab.append([table[0,1],table[1,0]])
 return tab
z={s:acct(s,method(s)) for s in('B','strict','ordinal','ceiling')}
z['H']=acct('H',lambda r:'H')
z['direct']=acct('direct',method('direct'))
deltas={s:trans(s)for s in ('strict','ordinal','direct')}
for k,v in deltas.items():
 assert all(a-b==j-i for i,j,(a,b)in zip(z['B'],z[k],v))
decisive=[r for r in valid.values()if r['direct']]
no_y=Counter(''.join(r['accept'][p]for p in 'BH') for r in decisive)
sample={i:r for i,r in valid.items()if (r['ordinal']=='H' and r['delivery']=='H') or (r['strict'] and r['direct'] and r['strict']!=r['direct'])}
result=dict(status='sensitivity_only',n=len(valid),direct_by_BH=no_y,columns=['approved','approved_R_rejected','approved_beats_R','approved_R_rejected_beats_R'],policy=z,changes=deltas,examples=list(sample),decision_invariant=True)
write('checks/anchor-quality.json',result)
print(canon(result))
