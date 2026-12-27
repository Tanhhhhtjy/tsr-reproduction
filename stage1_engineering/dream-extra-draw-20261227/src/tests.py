import itertools,sys
from fractions import Fraction
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from compare import calc,clash,sha,write
ct=combos=0
for n in range(1,7):
 for a in range(n+1):
  for b in range(n-a+1):
   f=calc(n,a,b);orig=[1]*a+[-1]*b+[0]*(n-a-b)
   tot=sorted(sum(w)for w in itertools.product(orig,repeat=n));ct+=1;combos+=len(tot)
   assert f['signed95']==[tot[(len(tot)*m-1)//40]for m in (1,39)]
   null=[sum(w)for w in itertools.product((-1,1),repeat=a+b)]
   assert str(Fraction(sum(abs(x)>=abs(a-b)for x in null),len(null)))==f['p_exact']
assert calc(139,0,1)['route']=='UNRESOLVED' and calc(139,8,0)['route']=='Mf1' and calc(139,0,8)['route']=='M1'
x=lambda g,k:dict(hash=k,ok=g,eligible=True)
a={'H':[x(False,1),x(False,2)],'B':[x(True,3)],'M1':x(True,1),'Mf1':x(True,3)}
assert clash(a,'H')=='001'
assert clash(a,'H',True)=='000'
assert clash(a,'H',False,0)=='011'
assert clash(a,'B')=='110' and clash(a,'HB')=='100'
print(write('checks/tests.json',dict(ok=True,distinct_cases=ct,brute_samples=combos,dedup_variants=5,code=sha(Path(__file__)))))
