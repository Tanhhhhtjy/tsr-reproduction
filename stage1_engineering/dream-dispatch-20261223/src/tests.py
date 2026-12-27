import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from dispatch import *
plan()
p=grid();idx={k:j for j,k in enumerate(p)}
tests=0
def trial(t,h,chosen,n):
 global tests
 d=[dict(s=(q+[None]*7)[k],w=10,v=0)for q in (t,h)for k in range(7)]
 r=row(d,p)
 assert r['top']==chosen and n==r['one']
 assert r['index'][idx['s127']]==r['index'][idx['h0t7']] and r['index'][idx['s000']]==r['index'][idx['h7t0']]
 tests+=1
trial([0],[0],0,14);trial([2],[4],7,14);trial([5,5],[5],0,1)
trial([None]*6+[5],[5],6,7);trial([None,4],[5],7,8);trial([],[4,5],8,9)
trial([],[0],7,14);trial([4,4],[4],0,14);trial([],[],-1,14)
for i in range(14):
 q=[None]*14;q[i]=5;trial(q[:7],q[7:],i,i+1)
assert all(len(j)==7 and {t%7 for t in j}==set(range(7))for a,j in p.items()if a[0]=='s')
assert (set(p['h3t4']) & set(p['h4t3']))=={0,1,2,7,8,9}
print('fixtures',tests,'grid',len(p))
save('checks/tests.json',dict(verified=True,tests=tests,orders=len(p)))
