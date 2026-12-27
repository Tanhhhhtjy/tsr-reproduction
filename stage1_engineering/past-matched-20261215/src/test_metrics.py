from pathlib import Path
import itertools,sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent));from measure import label,exact,compare
for x,y in itertools.product([-2,-1,0,1,2,'X','U'],repeat=2):
 assert label(x,y)==label(y,x)
assert label(-1,1)=='split' and label(1,1)=='chosen_slight' and label(-2,-1)=='other_mixed' and label(-2,'X')=='risk'
assert exact(0,0)==exact(1,2)==1 and exact(6,0)==.03125
def mk(p,d):return dict(label=p,delta=d,order='LR')
r=[dict(L=2499,risk=False,pairs={'a':mk('other_clear',-3),'b':mk('chosen_slight',10)},fixed='a'),dict(L=2000,risk=True,pairs={'b':mk('chosen_slight',0)},fixed='b')]
u=compare(r)
assert u['nearest']['reversed']==1 and u['opportunity']==1 and u['both']==1
assert compare(r,True)['nearest']['n']==0 and compare(r,True)['b']['n']==1
print('labels, exact paired tails, safety withdrawal, rule vs availability and no cap refill OK')
