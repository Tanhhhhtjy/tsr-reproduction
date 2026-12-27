"""Primary decision, paired uncertainty and descriptive transitions. Binary per-root arrays only."""
from math import comb,fsum
import numpy as np
from functools import lru_cache
from collections import Counter
K=['concept','plan','creative']
@lru_cache(None)
def exact(g,l,n):
 m=g+l
 assert 0<=g and 0<=l and m<=n and n>0
 p=min(1.,(2*sum(comb(m,j) for j in range(min(g,l)+1)))/(1<<m))
 # integer polynomial convolution, P(net = k) is coefficient[n+k]/n**n
 hist=[1]
 for _ in range(n):
  v=[0]*(len(hist)+2)
  for i,h in enumerate(hist):
   if h:
    v[i]+=h*l;v[i+1]+=h*(n-m);v[i+2]+=h*g
  hist=v
 cum=0;norm=n**n;ci=[]
 for i,h in enumerate(hist):
  prev=cum;cum+=h
  for j in (1,39):
   if prev*40<j*norm<=cum*40:ci.append(i-n)
 assert cum==norm and len(ci)==2
 return p,ci
def draw(tabs,seed=20261216):
 rng=np.random.Generator(np.random.PCG64(seed));v=np.zeros(100000,dtype=np.int64)
 for k in K:
  b=tabs[k]
  if not b:continue
  count=[b.count(-1),b.count(0),b.count(1)]
  mass=len(b)
  assert sum(count)==mass
  c=rng.multinomial(mass,np.array(count)/mass,size=100000)
  v+=c[:,2]-c[:,0]
 s=np.sort(v)
 return [int(s[2499]),int(s[97499])],dict(sorted(Counter(v.tolist()).items()))
def compare(data,key,reps=None):
 n=len(data)
 if not n:return None
 items=[(int(d['h'][key]),int(d['b'][key]),d['kind']) for d in data]
 g=sum(not x and y for x,y,k in items);l=sum(x and not y for x,y,k in items)
 t=sum(x and y for x,y,k in items)
 assert g-l==sum(y-x for x,y,k in items)
 p,ci=exact(g,l,n)
 tab={k:[y-x for x,y,i in items if i==k] for k in K}
 qs,hist=draw(tab)
 if reps is not None:reps[key]=hist
 return dict(n=n,h=t+l,b=t+g,h_pct=100*(t+l)/n,b_pct=100*(t+g)/n,gain=g,loss=l,both=t,neither=n-t-g-l,net=g-l,delta_pp=100*(g-l)/n,ci95_pp=[x*100/n for x in qs],ci95_counts=qs,exact_bootstrap_pp=[x*100/n for x in ci],p_two_sided=p,positive=g>l and p<=.05)
def route(cover,choose):
 if not cover or not choose:return 'INCOMPLETE'
 if not cover['positive']:return 'NO_DEMONSTRATED_GAIN_REVIEW_LABELS'
 if choose['net']>0:return 'REVIEW_INDEPENDENT_HISTORY'
 return 'REVIEW_SELECTION'
def smoke():
 assert exact(0,0,7)==(1.,[0,0]) and exact(7,0,7)==(1/64,[7,7])
 assert exact(5,0,10)[0]>.05 and exact(6,0,10)[0]<=.05
 sample=[dict(kind='plan',h={'cover':0},b={'cover':1}) for _ in range(6)]
 res=compare(sample,'cover')
 assert res['positive'] and res['net']==6 and res['ci95_pp']==[100,100]
 assert route(res,{'net':-1})=='REVIEW_SELECTION'
 assert route(res,{'net':1})=='REVIEW_INDEPENDENT_HISTORY'
 assert route({'positive':False},res)=='NO_DEMONSTRATED_GAIN_REVIEW_LABELS'
 assert route(None,res)=='INCOMPLETE'
if __name__=='__main__':smoke();print('PAIRED TESTS PASS')
