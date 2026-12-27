"""No text. Exhaustive small examples and an independent resampling implementation."""
import sys,itertools,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from merge import accounting,extremes,trial
from coverage import trial,hits,profile
from recount import reform
from availability import components
def example(h,b,uncertain=False):
 result={}
 for j,k in enumerate(['H','B']):
  rows=[]
  for u in range(7):
   good=u<(b if j else h)
   m='YN' if uncertain and u==6 else 'YY' if good else 'NN'
   rows.append(dict(answer=k+str(u),normalized=k+str(u),prior_key=k if not u else None,votes=m,score=5 if not u else 4))
  result[k]=rows
 return result
def run():
 calc=reform(None)
 groups=[]
 for h,b in itertools.product(range(8),repeat=2):
  r=example(h,b);groups.append(r)
  k=profile(r)
  assert k['mix']==hits(h,b)==calc((1<<h)-1+(((1<<b)-1)<<7))
  assert abs(components(r)['delta']-(b-h)/7)<1.e-10
 assert accounting(groups)['imbalance']==0 and abs(accounting(groups)['mix_minus_best'])<65
 a=[example(i%8,(i*3)%8,True) for i in range(5)]
 result=trial(a)
 import numpy as np
 idx=np.random.Generator(np.random.PCG64(20261216)).integers(5,size=(100000,5),dtype=np.int64)
 diff=[profile(r)['mix']-profile(r)['H'] for r in a]
 values=np.sort(np.asarray(diff)[idx].sum(1))
 assert np.allclose([values[j]*100/(2450*5) for j in (2499,97499)],[result['contrasts']['mix-H'][k] for k in ('lower','upper')])
 assert extremes([example(0,0,True)])['both']==dict(low=0,high=1)
 assert trial([example(0,0)])['covered']=={'H':0.,'B':0.,'mix':0.,'both':0.}
 assert trial([example(7,7)])['covered']=={'H':1.,'B':1.,'mix':1.,'both':1.}
 print('PASS 64 profiles by all combinations, 100000 resamples, no-hit/all-hit, bounded uncertain outcomes')
if __name__=='__main__':run()
