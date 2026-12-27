from pathlib import Path
import sys,json,hashlib
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import independent as a
assert a.digest('checks/slot.json')=='fd2082b2332b85d8a88575785d489cc84fc4d1fb013ef3dac5a31a70bdb12508'
new=a.read('checks/slot.json')['by']
C=set(a.rates)
Y=set(k for k,c in a.rates.items()if c=='YY')
v={}
for s,q in a.slots.items():
 win=[]
 for m in ('h','b'):
  good=[i for i in range(7)if q[m,i][0] in a.scores]
  win.append(min(good,key=lambda i:(-a.scores[q[m,i][0]],i),default=-1))
 for i in range(7):
  pre=q['h',i];post=q['b',i]
  key=(s,i);E='01'[int(tuple(zip(*[pre[1][:8],post[1][:8]]))==tuple(zip(*[pre[1][:8],pre[1][:8]])))]
  cod=lambda t:'x'if t[2]else '?' if t[0]not in C else str(int(t[0]in Y))
  v[key]=(E,cod(pre)+cod(post),win==[i,i])
for name,d in new.items():
 for key,r in d.items():
  rows={k:t for k,t in v.items()if t[0]==key and (name=='all'or k[1]==0)}
  freq=Counter(t[1] for t in rows.values())
  assert len(rows)==r['n'] and len(set(s for s,i in rows))==r['roots']
  assert Counter(str(i)for (s,i),(_,_,z)in rows.items()if z)==r['all_picked_slot'] and freq==r['cross']
  for cond,m,n in [('lower','1','0'),('upper','0','1')]:
   ss=[x[1] for x in rows.values()]
   l={i for i,x in enumerate(ss)if x[0].replace('?',m)=='1'}
   t={i for i,x in enumerate(ss)if x[1].replace('?',n)=='1'}
   assert r[cond]==dict(H=len(l),T=len(t),gain=len(t-l),loss=len(l-t),delta=len(t)-len(l))
  if name=='first':
   print(key,len(rows),r['lower'],r['upper'],sum(k.count('?')*w for k,w in freq.items()),sum(w for k,w in freq.items()if '?'in k))
ok=dict(verified=True,slots=len(v),n=len(a.slots),program=a.digest('src/audit_first.py'),sha=a.digest('checks/slot.json'))
p=a.base/'checks/audit_first.json'
if p.exists():assert a.read('checks/audit_first.json')==ok
else:p.write_text(json.dumps(ok,sort_keys=True)+'\n')
