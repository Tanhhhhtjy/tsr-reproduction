"""Exhaustive coverage and counterexamples, including missing outcomes. No model or tasks."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from estimate import *
from itertools import combinations
from math import comb
from fractions import Fraction
def test_interval():
 cases=0;obs=0;partial=0;mincov={d:Fraction(1)for d in (40,400)}
 for N in range(1,13):
  for K in range(N+1):
   for n in range(N+1):
    hist=Counter(sum(i<K for i in s)for s in combinations(range(N),n))
    assert sum(hist.values())==comb(N,n)
    for x in range(n+1):
     assert sum(hist[v]for v in hist if v>=x)==tail(N,n,x,K)
    for denom in [40,400]:
     l=h=0
     for x,q in hist.items():
      low=lower(N,n,x,denom);high=N-lower(N,n,n-x,denom)
      assert low<=high
      if low>K:l+=q
      if high<K:h+=q
      obs+=q
      for known_yes in range(x+1):
       for known_no in range(n-x+1):
        a=lower(N,n,known_yes,denom);b=N-lower(N,n,known_no,denom)
        assert a<=low<=high<=b
        partial+=1
     size=comb(N,n)
     assert l*denom<=size and h*denom<=size
     mincov[denom]=min(mincov[denom],Fraction(size-l-h,size));cases+=1
 return dict(exact_population_cases=cases,draws=obs,partial_identification=partial,minimum={d:str(z)for d,z in mincov.items()})
def test_logic():
 assert outcomes({}, {}, False, False)['joint_best']=='?'
 assert outcomes({'H':'YY','R':'NN'}, {},False,False)['joint_best']=='?'
 assert outcomes({'H':'YY','R':'NN'}, {'H':'?'},False,False)['joint_best']=='f'
 assert outcomes({'H':'YY','R':'NN'}, {'H':'?'},False,True)['joint_best']=='?'
 assert outcomes({'H':'YY','B':'YY','R':'NN'}, {'H':'R','B':'B'},True,True)['joint_best']=='t'
 assert outcomes({'H':'NN','B':'YY','R':'NN'}, {'H':'H','B':'B'},False,False)['joint_best']=='f'
 assert outcomes({'H':'NN','B':'NN'}, {},True,True)['joint_best']=='f'
 assert outcomes({'R':'YY'}, {},True,True)['joint_best']=='f'
 assert outcomes({'R':'NY'}, {},True,False)['joint_best']=='f'
 assert outcomes({'R':'NY'}, {},True,True)['joint_best']=='?'
 assert outcomes({'H':'YY','B':'NY','R':'NN'}, {'H':'R','B':'B'},True,False)['joint_best']=='f'
 return 11
def test_draw():
 groups=0
 for l in range(2,9):
  base=set(range(l));J=set()
  for u in range(l):
   missing=set(range(u))
   kept=base-missing
   for held in combinations(sorted(kept),min(2,len(kept))):
    left=-1;gaps=[]
    for right in list(held)+[l]:
     g=set(range(left+1,right))
     gaps.append((g,len(g&missing)));left=right
    for size in range(l+1):
     target={i for i in range(l)if (3*i+1)%l<size}
     lo=sum(max(0,k-len(g-target))for g,k in gaps)
     hi=sum(min(len(g&target),k)for g,k in gaps)
     choices={len(target&set(o))for o in combinations(base-set(held),u)if all(len(set(o)&g)==k for g,k in gaps)}
     assert choices==set(range(lo,hi+1));groups+=1
 return groups
if __name__=='__main__':
 results=dict(coverage=test_interval(),logic=test_logic(),gaps=test_draw(),code=sha(Path(__file__)),verified=True)
 print(results);print(save('checks/tests.json',results))
