from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from tables import *
S=0;D=0
def exact(z):
 n,g,b,v=z
 return [sum(k<b for k in bag) for bag in itertools.combinations(range(n),g)]
for n,m in [(0,3),(3,3),(4,5),(5,4),(6,3)]:
 for g,b,a,e in itertools.product(range(n+1),range(n+1),range(m+1),range(m+1)):
  u=(n,g,b);w=(m,a,e)
  one=exact(u+(0,));two=exact(w+(0,))
  by=Counter(t+s for t in one for s in two);D+=len(one)*len(two)
  for p,q in itertools.product(set(one),set(two)):
   result=test([u+(p,),w+(q,)])
   assert F(result['tail'])==F(sum(r for t,r in by.items() if t>=p+q),sum(by.values()))
   assert all(result['exact_mass'][k]==v for k,v in by.items())
   S+=1
print(write('checks/tests.json',dict(passed=True,tables=S,draws=D,code=sha(Path(__file__)))))
