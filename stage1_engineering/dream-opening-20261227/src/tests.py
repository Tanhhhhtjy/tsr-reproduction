from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from supply import *
from same import collision,common
# 8 exact paired column types with one side binary and 3 values on the other possible.
opts=list(itertools.product('ab','ab'))
tests=0
for items in itertools.combinations_with_replacement(opts,7):
 x,y=map(tuple,zip(*items))
 t=per(x,y)
 assert t['delta']==t['b']-t['h']
 assert t['sq']==sum((x.count(i)-y.count(i))**2 for i in set(x+y))-2*(7-t['matched'])
 assert t['m4']==per(y,x)['m3']
 assert (t['m4']>=35 and t['m3']<=70)
 assert t['ht']+t['matched']==sum(x.count(i)*y.count(i) for i in set(x)&set(y))
 tests+=1
assert tests==120
t=per(tuple(range(7)),tuple(range(7)))
assert t['matched']==7 and t['sq']==t['ht']==t['h']==t['b']==0 and t['m4']==t['m3']==245
assert per('a'*7,'b'*7)['sq']==84
assert per('abcdeff','abcdefg')['matched']==6
assert per('aaabbbb','bbbaaaa')['sq']<0
rows=[('a',(1,2),0,'h','YY'),('b',(1,3),0,'b','NN')]
assert collision(rows,2)['has']==0
assert collision(rows,1)['same']==collision(rows,1)['bound']==1 and collision(rows,1)['excluding_match']==0
rows.append(('c',(1,3),1,'h','NN'))
assert collision(rows,1)['within']==1 and collision(rows,1)['bound_arm']==1
assert collision(rows[:2]+[('b',(1,3),4,'b','NN')],1)['off']==1
assert common((1,),(1,2))==1
n=0
for length in range(8):
 keys=list(range(length));score={k:['Y','Y'] if k==0 else ['Y','N']for k in keys if k<2}
 for fmt in itertools.product([0,1],repeat=length):
  left={k for k,z in enumerate(fmt) if z}
  obs=limit({'p':left},keys,score)
  poss=[]
  for tx in itertools.product((True,False),repeat=max(0,length-2)):
   c={i for i in keys if i==0 or i>1 and tx[i-2]}
   poss.append(bool(c&left))
  assert (obs['p_keep_min'],obs['p_keep_max'])==(min(poss),max(poss))
  n+=1
print(write('checks/tests.json',dict(pass_all=True,all_binary=tests,kept_sets=n,standalone=10,source=sha(Path(__file__)))))
