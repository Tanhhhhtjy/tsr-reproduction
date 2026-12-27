"""Unit tests of the tally. Artificial ranks, no evaluation prompts or inference."""
from pathlib import Path
import sys,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import *
assert not os.environ.get("CUDA_VISIBLE_DEVICES")
def row(t,g,y='N',length=(401,301),a='old',s=True):
 return dict(i=t,key=[str(idx) for idx in range(len(g))],g=list(g),chars=list(length),role=a,Y=g.count('Y'),N=g.count('N'),U=g.count('U'),prior=g[0],rival=1 if len(g)>1 else None,old_direct=None,k=len(g),R=y,all5=s)
test=[row('a','YY'),row('b','NN'),row('c','U',None,(1,)),row('d','NY'),row('e','NU'),row('f','YN','Y',(100,100),s=False),row('g','UYN','N',(201,201,50)),row('h','NY',None,(70,80))]
values={('d','0'):3,('d','1'):4,('e','0'):4,('e','1'):3,('f','0'):3,('f','1'):3,('g','0'):3,('g','1'):4,('g','2'):2,('h','0'):3,('h','1'):2}
a=scores_table(test,values)
assert [x['same_pool'] for x in a]==['YY','NN','no_pair','YN','NU','YN','YN','NY']
assert [x['outcome']['J1'] for x in a]==list('YNUYNY YN'.replace(' ',''))
assert a[5]['pick']==0 and a[5]['bottom']==1
c=history(a)['all']
assert c['scores']['J1']==dict(grades=Counter(Y=4,N=3,U=1),both=3)
assert c['versus']['H']['Y']['net']==2 and c['versus']['H']['Y']['p']==.25
assert c['versus']['H']['Y_with_N_R']['n']==6
assert c['R_and_positive']['U?']==1
m=matched(a)
assert m['all']['roots']==4 and m['near']['roots']==3 and m['omit_first']['roots']==1
assert m['near']['exact']=='1/2' and m['all']['exact']=='5/8'
assert fixed(a)['all']['n']==3
for n in range(26):
 for j in range(n+1):
  g=sum(math.comb(n,k) for k in range(j))
  assert ppos(j,n-j)==1-g/(2**n)
# Verify each real archive row admits tallying without any artificial NS/YY values for constant classes.
d=local('checks/vote-rows.json')
idx=[(z['i'],z['key']) for z in d]
assert len(set(k for k,u in idx))==253
plans={(r['root'],r['key']) for r in local('private/ties.json')}
need={(x['i'],k) for x in d for k,y in zip(x['key'],x['g']) if (x['role']=='old' and len(set(x['g']))>1) or (x['role']=='fresh' and y in ('N','Y'))}
assert need==plans and len(need)==818
write('checks/tally-tests.json',dict(verified=True,examples=len(test),all_discordant_small_N=351,selector_coverage=len(need),cases=['stable ties','single','same labels','opposite result','missing R','R-approved','uncertain','upper bound','length exactly 100','paired exact sign','all candidates scheduled if scored','no labels to scorer'],source=hfile(Path(__file__)),analysis=hfile(R/'src/analyze.py')))
print('OK tables, fixtures, bounds, exact comparisons, and complete coverage')

