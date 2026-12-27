import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from metric import score,picks
import numpy as np,itertools,math
def case(x,y,z):return score(np.asarray([x,y,z],float))
m,j=case([-3,-3],[-2,-2],[-1,-1])
assert m['excess']==0 and m['raw']==0
m,j=case([-4,-2],[-3,-3],[-4,-2])
assert (m['raw'],m['expected'],m['excess'],m['turns'])==(1,.5,.5,2)
m,j=case([-4,-2],[-3,-3],[-2,-4])
assert (m['raw'],m['expected'],m['excess'],m['turns'])==(0,.5,-.5,0)
m,j=case([-3,-1],[-2,-3],[-3,-1]);assert m['excess']==0 and m['count_bins']==2
m,j=case([-2]*32,[-3]*32,[-2]*32)
assert m['window_ties']==9 and m['start']==0 and m['width']==24
g=np.random.default_rng(1223)
c=0
for n in range(1,8):
 x,z=-g.uniform(1,8,(2,n)); y=-g.uniform(1.4,2.06,n)
 t,d=case(x,y,z)
 a=y-x;b=z-y
 q=lambda a,b:math.fsum(min(abs(p),abs(r)) if p*r<0 else 0 for p,r in zip(a,b))/n
 null=[q(a,u)for u in itertools.permutations(b)]
 assert abs(t['expected']-math.fsum(null)/len(null))<1e-12 and abs(t['raw']-q(a,b))<1e-12
 c+=len(null)
u={'b':dict(t,more_likely=-1,L=6),'h':dict(t,more_likely=0,L=3)}
p=picks(['b','h'],u);assert p['excess']=='b' and p['L']=='h' and p['more_likely']=='h'
for bad in (np.zeros((2,10)),np.zeros((3,0)),np.full((3,1),np.nan),np.ones((3,7))):
 try:score(bad)
 except AssertionError:continue
 raise AssertionError
print(dict(negative_controls=4,arrangements=c,micro_cases=5,ties_checked=True))

