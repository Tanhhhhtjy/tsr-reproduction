import sys,itertools,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from event import counts
# All two-answer pairs satisfying denominator positivity on the 1/20-simplex.
n=0
for d in range(3,14):
 grid=[(F(i,d),F(j,d),F(d-i-j,d))for i in range(1,d-1)for j in range(1,d-i)]
 for a,b in itertools.product(grid,repeat=2):
  p,q,t=a;r,s,z=b
  want=abs(p*s-q*r)/(r+s)
  exact=sum(abs(x-y)for x,y in zip(a,b))/2
  x,y=bounds(*map(math.log,[p,q,r,s]))
  assert abs(math.exp(x)-float(want))<1e-12 and abs(math.exp(y)-float(exact))<1e-12
  # Do not restrict the total mass on the two answers. Check other feasible ratios.
  for delta in [F(1,20),F(1,2),F(19,20),p+q]:
   prop=(r*delta/(r+s),s*delta/(r+s),1-delta)
   val=sum(abs(x-y) for x,y in zip(a,prop))/2
   assert val>=want
   if delta==p+q:assert val==want
  n+=1
# Three outcomes per step (EOS may be the first differing token); all strings to depth 3.
end=2
def leaves(pref=()):
 if len(pref)==3 or (pref and pref[-1]==end):return [pref]
 return sum([leaves(pref+(t,))for t in range(3)],[])
rng=random.Random(20261227);F0=leaves()
P0=[];pc=0;alts=0
for _ in [0,1]:
 law={}
 for pref in {q[:t]for q in F0 for t in range(len(q))}:
  curr=[rng.randint(1,7)for _ in range(3)]
  law[pref]=[F(v,sum(curr))for v in curr]
 P0.append(law)
def dist(a,b):return sum(abs(x-y)for x,y in zip(a,b))/2
for u,v in itertools.combinations(F0,2):
 paths=[u,v];prefix=os.path.commonprefix(paths);j=len(prefix)
 assert u[j]!=v[j]
 inp=[[[math.log(law[h[:k]][h[k]])for k in range(len(h))]for h in paths] for law in P0]
 out,_=effect(j,inp)
 for label,height in [('one',1),('split',j+1),('all',3)]:
  pools=[];full=[]
  for law in P0:
   total=defaultdict(F);all0={}
   for l in F0:
    w=math.prod(law[l[:k]][l[k]]for k in range(len(l)))
    left=l[:height];all0[l]=w
    first=next((k for k in range(1,len(left)+1) if all(left[:k]!=x[:k]for x in paths)),None)
    key=(1,left[:first-1])if first else (0,left)
    total[key]+=w
   assert sum(total.values())==1;pools.append(total);full.append(all0)
  a,b=pools
  assert set(a)==set(b)
  coarsened=dist([a[k]for k in a],[b[k]for k in a])
  assert abs(float(coarsened)-out[label])<1e-12
  assert coarsened<=dist(full[0].values(),full[1].values())
  pc+=1
 # use canonical but identical suffix distributions inside unseen bins
 assert all(x>=0 for x in out.values());alts+=1
# Non-injective display removes differences, cannot strengthen decoded-text bounds.
A={'ab':.8,'a+b':.1,'c':.1};B={'ab':.1,'a+b':.8,'c':.1}
assert abs(dist(A.values(),B.values())-.7)<1e-15 and A['ab']+A['a+b']==B['ab']+B['a+b']
# Extremely small observed tails. Loss equality; TV is positive far below float range.
assert bounds(-2500,-2800,-2600,-2904)[0]<-2500
assert counts([0,1,1])['interval']==[2,2]
assert pp7(.5)==1-.5**7 and pp7(0)==0 and pp7(1)==1
# Both can go down while the ratio moves toward the assigned answer.
t=point('toy',[[1,128001],[0,128001]],[[[math.log(.5),math.log(.1)],[math.log(.25),math.log(.1)]],[[math.log(.45),math.log(.1)],[math.log(.1),math.log(.1)]]],math.log(2.25))
assert not t['h_up'] and t['r_down']and t['change']>0
print(write('checks/tests.json',dict(program=sha(Path(__file__)),passed=True,simplex_pairs=n,other_laws=n*4,tree_cases=alts,partition_tests=pc,noninjective_display=True,underflow=True,relative_gain_absolute_loss=True)))
