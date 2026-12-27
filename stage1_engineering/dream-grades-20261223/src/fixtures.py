import sys,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import poly as a,descartes as b
from fractions import Fraction
plan()
tests=[({0:6,1:-5,2:1},2),({0:14,1:-5,2:1},0),({1:1,0:-1},0),({0:3,1:-8,2:4},1),({7:1,6:-3,5:2},1),({},0)]
for p,n in tests:
 t=a.normal(a.clean(p));s,pts=a.roots(t)
 assert len(pts)==n and (s,n)==b.inspect_poly(p)
 for l,r,side in pts:assert b.at(p,l)==side and b.at(p,r)==-side
s=[(2,3,5,8,13),(3,5,7,10,17),(9,8,7,6,5),(0,0,0,0,0),(1,1,1,1,1)]
cnt=Counter()
for x,y in itertools.product(s,repeat=2):
 for k,p in enumerate(b.power_polys(x,y)):
  f=a.score(x,y,k);sg,roots=a.roots(f)
  assert (sg,len(roots))==b.inspect_poly(p)
  for u in (Fraction(5,4),Fraction(3,2),Fraction(7,2),Fraction(2),Fraction(17)):
   def v(row):
    w=[u**q for q in row]
    return sum(t*(i if k==0 else i>k)for i,t in enumerate(w,1))/sum(w)
   assert (a.ev(f,u)if f else 0)==a.sgn(v(x)-v(y))==b.at(p,u)
   cnt['ratio_checks']+=1
  cnt['counts']+=1
cnt['polynomials']=len(tests)
save('checks/fixtures.json',dict(passed=True,tests=cnt))
print(cnt)

