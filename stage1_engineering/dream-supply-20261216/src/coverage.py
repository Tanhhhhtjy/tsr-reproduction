import math,itertools,collections,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from math import comb
from functools import lru_cache
import numpy as np
SEED=20261216
STATES=2450
def count(k,r=7):return comb(7,k) # all k-slots drawn
@lru_cache(None)
def hits(h,b):
 assert min(h,b)>=0 and max(h,b)<=7
 return STATES-(comb(7-h,3)*comb(7-b,4)+comb(7-h,4)*comb(7-b,3))
def policies(h,b):
 return {'H':int(h>0)*STATES,'B':int(b>0)*STATES,'mix':hits(h,b),'both':int(h+b>0)*STATES}
def profile(r,c=0,method='YY'):
 def mark(z):
  v=z.get('votes','')
  if not v or z['score']<c:return False
  if method=='YY':return v=='YY'
  if method=='permissive':return v!='NN'
  return v[{'r1':0,'r2':1}[method]]=='Y'
 masks={s:[int(mark(v)) for v in r[s]] for s in 'HB'}
 h,b=[sum(masks[s]) for s in 'HB']
 total=policies(h,b)
 total.update(h=h,b=b,first34=int(any(masks['H'][:3]+masks['B'][:4])),first43=int(any(masks['H'][:4]+masks['B'][:3])),
  unique=len({v['normalized'] for s in 'HB' for v in r[s] if mark(v)}),
  base=next(t for t,v in zip(masks['B'],r['B']) if v.get('prior_key')=='B'),
  history=next(t for t,v in zip(masks['H'],r['H']) if v.get('prior_key')=='H'))
 return total
def interval(numerators,denominators):
 # array of per-topic integer numerators, source unit = topic
 raw=np.array(numerators,dtype=np.int64)
 n,cols=raw.shape;den=np.array(denominators,dtype=float);assert den.shape==(cols,)
 record=np.empty((100000,cols),dtype=np.int64)
 rng=np.random.Generator(np.random.PCG64(SEED))
 for j in range(0,len(record),500):
  use=rng.integers(0,n,(500,n),dtype=np.int64)
  record[j:j+500]=raw[use].sum(axis=1)
 q=np.sort(record,axis=0)[[2499,97499],:]*100.0/n/den
 return [dict(n=n,num=int(k),den=int(n*d),pp=k*100/n/d,lower=l,upper=u) for k,d,l,u in zip(raw.sum(axis=0).tolist(),den.tolist(),q[0].tolist(),q[1].tolist())]
def hist(arr):return collections.Counter(map(str,arr))
def trial(rows,c=0,method='YY'):
 z=[profile(r,c,method) for r in rows]
 defs=[('mix-H','mix','H',STATES),('mix-B','mix','B',STATES),('B-H','B','H',STATES),('both-H','both','H',STATES),('both-B','both','B',STATES),('b-h','b','h',7),('base-history','base','history',1)]
 contrasts=dict(zip([t[0] for t in defs],interval([[p[x]-p[y] for _,x,y,_ in defs] for p in z],[d for _,_,_,d in defs])))
 from paired import paired
 for key,x,y,d in defs:
  if key in ('B-H','both-H','both-B','base-history'):
   contrasts[key]['exact']=paired([p[x]//d for p in z],[p[y]//d for p in z])
 totals={k:sum(t[k] for t in z) for k in z[0]}
 return dict(n=len(z),sum=totals,covered={k:totals[k]/STATES for k in ['H','B','both','mix']},overlap=hist(['both' if p['h']*p['b'] else 'onlyH' if p['h'] else 'onlyB' if p['b'] else 'none' for p in z]),distribution={k:hist([p[k] for p in z]) for k in ['h','b','unique']},contrasts=contrasts,meets=all(contrasts['mix-'+s]['lower']>0 for s in 'HB'))
def trials():
 for i,j in itertools.product(range(8),repeat=2):
  x=sum(int(bool(set(a).intersection(range(i))) or bool(set(b).intersection(range(j)))) for k in [3,4] for a in itertools.combinations(range(7),k) for b in itertools.combinations(range(7),7-k))
  assert hits(i,j)==x and hits(i,j)==hits(j,i)
 assert hits(0,0)==0 and hits(1,0)==1225 and hits(7,0)==2450
 assert interval([[1,0],[-1,0]],[1,1])[1]['upper']==0
 print('156800 exact 7-slot combinations and boundaries verified')
if __name__=='__main__':trials()
