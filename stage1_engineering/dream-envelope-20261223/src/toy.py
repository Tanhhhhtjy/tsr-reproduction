"""No archived inputs or outcomes. Exercise ties, special and interior points."""
import sys,random,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import fan,duality
seed=20261223
rng=random.Random(seed)
trial=[
 [[(1,2,4),(5,6,9)]],
 [[(3,1,0),(0,4,1),(1,0,5)],[(19,10,11),(4,23,18)]],
 [[(4,1,2),(2,4,1),(1,2,4)]],
 [[(10,7,9)]],
 [[(3,7,8),(-1,3,6),(19,1,-5)],[(4,13,-7),(5,19,-1)]]]
trial.extend([[[tuple(rng.randrange(-100000,100000)for h in range(3))for j in range(1+i%4+q%3)]for i in range(1+q%7)]for q in range(24)])
cnt=Counter()
for X in trial:
 a,d=fan.compute(X,lambda *arg:None)
 b,h=duality.all_sets(X)
 assert a==b
 for k,v in h.items():assert all(d[k][s]==t for s,t in v.items())
 for w in itertools.product(range(-5,6),repeat=3):
  o=bytes(next(j for j,val in enumerate(v) if val==max(v))for v in [[sum(r*t for r,t in zip(w,u))for u in topic]for topic in X])
  assert o in a['any'];cnt['integer_probes']+=1
  if min(w)>=0:assert o in b['nonnegative']
  if sum(w)==0:assert o in b['updates']
  if not any(w):assert o==bytes(len(X))
 cnt['problems']+=1
 cnt['equal_sets']+=3
# Deliberate lower-dimensional candidate: exact fail-closed rather than silently changing rays.
try:fan.compute([[(4,1,1),(1,4,1),(1,1,4)]],lambda *args:None)
except ValueError as e:
 assert 'flat winner' in str(e);cnt['flat_guard']+=1
else:raise AssertionError
# Reject an unsupported simultaneous vertex, no epsilon.
try:fan.compute([[(3,1,0),(0,4,1),(1,0,5)],[(19,10,11),(4,22,16)]],lambda *args:None)
except ValueError as e:
 assert 'shared vertex' in str(e);cnt['expected_guard']+=1
else:raise AssertionError
# A 1D section with different subjects crossing at the exact same t.
A=[[(1,0,0),(0,1,0)],[(0,2,0),(2,0,0)]]
z=set();duality.trajectory(A,(1,0,0),(0,1,0),None,z)
assert z=={bytes([0,1]),bytes([1,0]),bytes([0,0])};cnt['shared_tie_1D']+=1
# Scores that differ by one bit above the FP64 mantissa.
x=2**70
assert fan.direct([[(x,0,0),(x+1,0,0)]],(1,0,0))==bytes([1]);cnt['bit_probe']+=1
print(dict(cnt))
save('checks/toy.json',dict(seed=seed,passed=True,counts=cnt))

