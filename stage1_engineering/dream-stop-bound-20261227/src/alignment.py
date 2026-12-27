from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from archives import *
t=data('checks/no-role.json');bind(R/'checks/fixed139.json',t['rows']);bind(A/'ALIGNMENT.md',sumfile(A/'ALIGNMENT.md'))
z=data('checks/fixed139.json')
k=frozen(I,'checks/items.json')
external=E/'dream-roles-20261222/checks/linked.json';bind(external,'d3c57ab3f1f9cedf175a4d79cb7b2cf259287d1a26e3500bb704daf71ff9ef12')
a=data(external);assert z.keys()==a.keys()==k.keys()
for i,x in k.items():
 v=a[i]['votes']['H>R'];orig=a[i]['origin']
 assert x['origin']==orig and z[i]['source']=={'Mi':'M1','M0':'M0'}[orig]
 assert x['label']==(1 if all(u in [1,2]for u in v)else -1 if all(u in [-1,-2]for u in v)else 0)
 assert math.isclose(z[i]['gain'],math.log(2)-math.log1p(math.exp(-z[i]['margin'])),abs_tol=1e-13)
def account(ids):
 v=collections.Counter();table={}
 for j in (1,-1,0):
  keys=[i for i in ids if k[i]['label']==j]
  if not keys:continue
  ms=[z[i]['margin']for i in keys];n=len(keys)
  assert all(m!=0 for m in ms)
  pos=sum(m>0 for m in ms)
  f=lambda s:math.fsum(math.log(2)-math.log1p(math.exp(-s*m))for m in ms)/n
  table[j]=dict(n=n,positive=pos,negative=n-pos,loss_reduction=f(1),opposite=f(-1))
  for i in keys:
   m=z[i]['margin'];g=z[i]['gain']
   x=g if j==1 else g-m if j==-1 else None
   v['lo']+=x if x!=None else min(g,g-m)
   v['hi']+=x if x!=None else max(g,g-m)
   if x!=None:v['settled']+=x;v['e']+=1;v['improve']+=int(x>0)
   v['gain']+=g
 return dict(n=len(ids),counts=table,gain=v['gain']/len(ids),known=v['e'],agree=v['improve'],known_mean=v['settled']/v['e'],bound=[v['lo']/len(ids),v['hi']/len(ids)])
all0=account(list(k));clean=account([i for i,x in k.items()if x['complete']and x['distinct']])
assert clean['n']==115 and abs(all0['gain']-t['groups']['all']['gain'])<1.e-12
print(put('checks/alignment.json',dict(all=all0,complete=clean,files=pins,source=sumfile(Path(__file__)))))
for d in [all0,clean]:print(d['n'],d['gain'],{i:(c['n'],c['positive'])for i,c in d['counts'].items()},d['known_mean'],d['bound'])
