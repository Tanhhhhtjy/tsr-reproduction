"""No model scores. Exhaustive small-deck test including overlapping errors."""
from pathlib import Path
import sys,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from decision import *
freeze()
u=lambda c,t,i:dict(ids=[str(i)+str(j)for j in range(len(c))],votes=c,unit=str(i),T=t)
assert not table(5,0)['meets'] and table(6,0)['meets']and not table(0,10)['meets']
assert choose([],{})is None and choose(['1'],{})=='1'
assert choose(['a','b'],{'a':0,'b':0})=='a'
assert choose(['a','b','c'],{'a':0,'b':1,'c':1})=='b'
decks=[u(c,t,j) for j,(c,t) in enumerate([('Y?','Y'),('Y?','N'),('NNY','N'),('UNY','Y'),('Y','Y'),('','N'),('N','U'),('NU','Y'),('N?','N')])]
z=maps(decks);keys=[k for v in decks if len(v['ids'])>1 for k in v['ids']]
n=len(keys)
for bad in ({},{**dict.fromkeys(keys,True),'extra':True},dict.fromkeys(keys,1)):
 try:evaluate(decks,bad)
 except AssertionError:pass
 else:raise RuntimeError('invalid input')
cases=0;count=0
pool=[[[]for _ in range(5)]for _ in range(5)]
for vector in itertools.product([False,True],repeat=n):
 y=dict(zip(keys,vector));val=evaluate(decks,y,True);cases+=1
 vals=[p['quality']for p in val['rows']]
 assert val['known_approved']==vals.count('Y')and val['ceiling']==len([p for p in vals if p in ['?','Y']])
 assert val['A']+val['B']>=val['affected']
 pool[val['A']][val['B']].append(val)
 for config,x in z.items():
  w=worst(x,val['A'],val['B'])
  assert w['minimum']<=val['known_approved'] and (not w['meets']or val['comparison']['low'][config]['meets'])
for a in range(5):
 for b in range(5):
  cand=[p for i in range(a+1)for j in range(b+1)for p in pool[i][j]]
  for name in z:
   best=worst(z[name],a,b)
   assert min(p['known_approved'] for p in cand)==best['minimum']
   assert max(p['comparison']['low'][name]['l']for p in cand)==best['l']
   count+=1
d=read('checks/decks.json');idx=read('checks/request-index.json')
ba=evaluate(d,dict.fromkeys(idx,True));br=evaluate(d,dict.fromkeys(idx,False))
assert ba['comparison']==br['comparison'] and ba['known_approved']==br['known_approved']==178 and ba['unknown']==0
assert ba['B']==279 and br['A']==297 and ba['A']==br['B']==0
assert ba['route']==br['route']=='NO_ARCHIVE_SUPPORT'
print(save('checks/tests.json',dict(source=sha(Path(__file__)),n_cases=cases,extrema=count,unit='synthetic decisions: no model and no release',no_veto=ba,all_veto=br,invalid_checks=3)))
print('passed',cases,count)

