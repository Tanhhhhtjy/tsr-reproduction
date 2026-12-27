"""Pure CPU invariants for the analysis; no real likelihoods read here."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import *
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
settings=protocol()
def toy(status,series,case='cross'):
 recs=[dict(grade=z,L=200-j*9,ref=j,token='item'+str(j),direct='over' if j==0 else None) if z!='-' else None for j,z in enumerate(status)]
 got=[t for t,x in enumerate(recs) if x]
 old=(got[-1] if case=='cross' and got else got[0] if got else None)
 varying=len(set(status)-set('-'))>1 or status=='UU' and case=='cross'
 row=dict(i='t',items=recs,default=old,case=case,kind='concept',R='N',scored=varying)
 v=[dict(uid='item'+str(j),topic='t',value=a,full=-a,trim=0,overlap=0) for j,a in enumerate(series)]
 return choose(row,v)
n=0
for z in ['YN','NY','UU','NN','YY','UN','NU','Y-','N-','--']:
 for v in [(0,0),(0,1),(1,0)]:
  a=toy(z,v)
  b=(z[int(v[0]<=v[1])] if z[1]!='-' else z[0])
  assert a['grade']['net']==b and a['pass2']['net']==int(b=='Y')
  assert a['pass2']['base']==int((z[1] if z[1]!='-'else z[0])=='Y')
  n+=1
a=[toy('YN',(1,0)) for _ in range(5)]
x=paired(a,'base')
assert x['favours'] and x['gained']==5 and x['p']==1/32 and x['CI']==[5,5]
assert not paired(a[:4],'base')['favours'] and not paired(a,'net')['favours']
assert paired([toy('UU',(1,0))],'base')['if_unresolved_can_pass']==[-1,1]
assert paired([toy('UY',(1,0))],'base')['if_unresolved_can_pass']==[-1,0]
assert paired([toy('UN',(1,0))],'base')['if_unresolved_can_pass']==[0,1]
a=toy('YN',(1,1),'same')
assert a['pick']['net']==a['pick']['base']==0
a=toy('YN',(0,1),'same')
assert a['pick']['net']==1 and a['pick']['raw']==0
a=toy('YNY',(0,1,2),'same')
assert a['pick']['net']==2 and a['pick']['raw']==0 and a['pick']['short']==2
b=local('checks/opportunity.json')
assert b['cross']['joint_minimum_for_two_sources']==64 and b['cross']['frontier_only_vs_B'][10]['need_gain']==20
assert all(tail(i,j)+tail(j+1,i-1)==1 for i in range(1,9) for j in range(8))
result=dict(status='PASS',choice_cases=n,thresholds=True,uncertainty_bounds=True,empty_fallback=True,roles=True,power=True,one_sided=True,protocol=hfile(R/'protocol.json'))
write('checks/tests.json',result)
print(canon(result))
