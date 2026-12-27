"""Boundary and permutation checks independent of model outputs and votes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import paired,flags
from independent import audit
assert paired(59,0,0)['bootstrap95_pp']==[0,0] and paired(59,0,0)['exact_p']==1
assert paired(8,0,8)['bootstrap95_pp']==[-100,-100] and paired(8,8,0)['exact_p']==1/128
assert flags('YY',True)=='pass' and flags('YY',False)=='ineligible'
assert flags('NN',True)=='fail' and flags('YN',True)=='undecided' and flags('XU',False)=='withdraw'
m=0
for n in [1,3,4,5,9,10,19,34,44,59]:
 for u in range(n+1):
  for v in set([0,n-u,(n-u)//2]):
   p,ci=audit([1]*u+[-1]*v+[0]*(n-u-v))
   a=paired(n,u,v)
   assert p==a['exact_p'] and ci==a['bootstrap95_pp']
   assert a['net']==-paired(n,v,u)['net'];m+=1
print('PASS: paired metrics incl zero discordance, label rules and',m,'independent exact distributions')
