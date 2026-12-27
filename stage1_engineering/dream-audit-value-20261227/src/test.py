"""Exercise bad selections and exhaustively enumerate individual missing-bit placements."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from assess import V,strict,catalog,one,unique,dump,digest,load,save,script
from tails import bounds,meets,need,paired
from collections import Counter
from math import comb
from itertools import product
import json,copy
def brute(f,h,b,nh,nb,n0,nb1,nh1,n2):
 # First implement membership bits rather than the intersection cut formula.
 base_h=(1<<nh)-1; base_b=(1<<nb)-1
 assert nh<=f and nb<=f
 statuses=([0]*n0+[1]*nb1+[2]*nh1+[3]*n2)
 out={}
 for w in range(1<<len(statuses)):
  xs=[x for i,x in enumerate(statuses)if (1<<i)&w]
  k=len(xs)
  hm=nh+sum(x>=2 for x in xs);bm=nb+sum(x%2 for x in xs)
  def exact(testn,base,over):
   win=testn-over;loss=base-over;d=win+loss
   return sum(comb(d,j)for j in range(win,d+1))*20 <=2**d
  out.setdefault(k,[]).append(exact(f+k,h,hm)and exact(f+k,b,bm))
 first=lambda fn:next((k for k,v in sorted(out.items())if fn(v)),None)
 ps=[any(g)for k,g in sorted(out.items())];qs=[all(g) for k,g in sorted(out.items())]
 assert ps==sorted(ps) and qs==sorted(qs)
 return first(any),first(all),sum(map(len,out.values()))
checks=Counter()
assert not meets(4,0) and meets(5,0) and not meets(9,3) and meets(10,3)
for h in range(30):
 for f in range(46):
  assert need(f,h)==next((j for j in range(min(f,h)+1) if meets(f-j,h-j)),None)
  checks['tails']+=1
for f in [0,4,5,7,9,12,15]:
 for h_add,b_add in [(0,0),(1,1),(2,0),(0,3),(3,1),(1,2)]:
  for a,c in [(0,0),(min(1,f),min(3,f)),(min(f,4),min(f,4)),(min(f,5),0)]:
   for k0,kb,kh,kd in product(range(4),repeat=4):
    if k0+kb+kh+kd>7:continue
    t=f,a+kh+kd+h_add,c+kb+kd+b_add,a,c,k0,kb,kh,kd
    b,g,n=brute(*t)
    assert (b,g)==bounds(*t)
    if b!=g:checks['allocation_matters']+=1
    if b==0:checks['already_met']+=1
    if b is None:checks['impossible']+=1
    checks['states']+=1;checks['completions']+=n
assert min(checks.values())>0 and checks['allocation_matters']>0
cat=catalog(V);stamp=digest(dump(cat))
assert len(cat)==138 and len(set(x['id']for x in cat))==138
control=load('summary.json')
assert stamp==control['catalog_sha']
for rule in V[0]['controls']:
 data={'catalog_sha':stamp,'selection':{i['id']:k['items'][k['controls'][rule]]['answer']for i,k in zip(cat,V)}}
 x=one(dump(data))
 for t in ('primary','uncut'):
  assert control['results'][t]['controls'][rule]==x[t]
  checks['control_panels']+=1
bad=[]
i,j=cat[0]['id'],cat[1]['id'];p=data['selection'];bad.append({'selection':p})
bad.append(dict(data,catalog_sha='f'*64))
bad.extend(dict(data,selection=q)for q in (
 {x:y for x,y in p.items()if x!=i},dict(p,x='foo'),dict(p,**{i:p[j]}),dict(p,**{i:[p[i],p[i]]}),dict(p,**{i:None}),dict(p,**{i:'0'*64})))
bad.append(dict(data,reject='changed'))
for b in [*(dump(w)for w in bad),b'{"selection":{},"selection":{}}',dump(data).replace(('"'+i+'":').encode(),('"'+i+'": "ignored", "'+i+'":').encode())]:
 try:strict(b)
 except ValueError:checks['rejected_cases']+=1
 else:raise AssertionError('invalid file accepted')
print(checks);save('checks/tests.json',dict(verified=True,cases=checks,sha=script('test')))
