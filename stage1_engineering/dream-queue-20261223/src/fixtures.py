import sys,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from queues import *
plan()
def tag(n,flags):
 return dict(n=n,flags=flags,first_ok=len(flags) if flags and flags[-1]==2 else 0)
a=tag(7,[1,0,2]);b=tag(6,[1,1,1,2]);c=tag(0,[])
assert visit({'H':a,'T':b},'HTHTHTH')==(1,5,16,112,0,128+64+32+32+16,2,7)
assert visit({'H':a,'T':b},'THTHTHT')==(1,6,8,120,0,128+64+32+16+16+8,3,7)
assert visit({'H':c,'T':b},'THTHTHT')==(0,0,0,0,128,0,0,0)
assert visit({'H':c,'T':b},'THTHTHT',False)[:5]==(1,4,16,112,0)
assert visit({'H':a,'T':c},'THTHTHT')==visit({'H':a,'T':c},'H'*7,True,True)
n=0
for k in range(1,8):
 for ys in itertools.product(range(2),repeat=k):
  for good in (False,True):
   z=list(ys[:-1])+[2] if good else list(ys)
   d={'H':tag(k,z),'T':c}
   x=visit(d,'H'*k)
   hits=discord=none=reads=0
   for flips in itertools.product((0,1),repeat=k):
    for m,t in zip(z,flips):
     reads+=1
     if m==2:hits+=1;break
     if m==1 and t:discord+=1;break
    else:none+=1
   assert x[2:6]==tuple(z*(128>>k)for z in [hits,discord,none,reads]);n+=1
assert len(scripts())==128
assert interval({'x':Counter([1]*2),'y':Counter([-1]*1)})==[1,1]
assert interval({'x':Counter([1,-1])})==[-2,2]
save('checks/fixtures.json',dict(verified=True,exhaustive_single=n,orders=128))
print(n,'single-ticket queue tests; zero seats, short queue, early success, charge and bootstrap pass')

