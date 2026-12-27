"""No original ballots or learned outcomes."""
import os,sys,math,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from design import *
from paired import *
tests()
vectors=0
for n in range(1,8):
 for g in range(n+1):
  for l in range(n+1-g):
   a=[1]*g+[0]*(n-g);b=[0]*(n-l)+[1]*l;p=paired(a,b)
   assert p['gain']==g and p['loss']==l
   if n<=5:
    net=sorted(sum(z) for z in itertools.product([x-y for x,y in zip(a,b)],repeat=n))
    assert p['ci']==[100*net[math.ceil(k*len(net)/40)-1]/n for k in (1,39)]
   assert p['two_sided']==sum(abs(sum(s))>=abs(g-l) for s in itertools.product([1,-1],repeat=g+l))/2**(g+l)
   vectors+=1
assert not paired([1]*5,[0]*5)['directional'] and paired([1]*6,[0]*6)['directional']
assert not paired([0]*6,[1]*6)['directional']
assert paired([1]*148,[1]*148)['zero_change_95_upper']>0
assert not blocked('normal') and all(blocked(x) for x in ('','   ','a<|b','c|>','<<<','>>>','a\0b'))
for a in ('FIRST','SECOND','NEITHER',None):
 for b in ('FIRST','SECOND','NEITHER',None):
  assert resolve(a,b,'S')['choice']==('S' if a=='SECOND' and b=='FIRST' else 'B')
  if a==b and a in ('FIRST','SECOND'):assert resolve(a,b)['state']=='position'
assert make('actual task','abc','def','').count('<<<')==3 and make('actual task','abc','def','anything').count('<<<')==4
assert '\nSeparate working' not in make('actual task','abc','def')
assert make('task','a','b','draft').replace(EXTRA.format(scratch='draft'),'')==make('task','a','b')
print('passed',vectors,'McNemar cases, explicit enumeration through n=5, 32 paired order mappings, untrusted markers and prompt check, parse cases, directional boundaries')

