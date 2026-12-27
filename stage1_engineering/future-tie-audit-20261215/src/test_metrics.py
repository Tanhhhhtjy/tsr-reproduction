import sys,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import verdict,boot,stats,paired
from math import ceil
assert [verdict(z) for z in ('YN','NY','NU','YU','UU','NN','YY','XU','YX')]==list('SSUUUNYXX')
for n in range(1,6):
 for s in range(n+1):
  for t in range(n-s+1):
   x=[1]*s+[-1]*t+[0]*(n-s-t)
   v=sorted(map(sum,itertools.product(x,repeat=n)))
   assert boot(s,t,n)==[v[ceil(k*len(v)/40)-1]/n for k in (1,39)]
assert paired(7,7,0)['exact_p']==1/64 and paired(8,4,4)['exact_p']==1 and paired(12,0,0)['exact_p']==1
assert not boot(0,0,0)
for a,b in itertools.product('YNSU',repeat=2):
 z=stats([dict(pair=a+b)])
 cases=lambda t:[0,1] if t in 'US' else [int(t=='Y')]
 ds=[v-u for u,v in itertools.product(cases(a),cases(b))]
 assert z['net_completion_bounds']==[min(ds),max(ds)]
 assert z['clear']['gain']==int(a+b=='NY') and z['clear']['loss']==int(a+b=='YN')
 assert z['confirmed']['net']==int(b=='Y')-int(a=='Y')
x=stats([dict(pair=k) for k in ('YY','NY','YN','NN','UY','SY','SS','NU')])
assert x['complete']==4 and x['uncertain']==4 and x['confirmed']['net']==2 and x['clear']['net']==0
print('labels, 55 exact bootstrap distributions, paired tests, all 16 transitions and uncertain completions: passed')
