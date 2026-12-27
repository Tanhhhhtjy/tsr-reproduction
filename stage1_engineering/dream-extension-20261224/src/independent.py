"""Do not import the prefix enumerator. Count configurations by stratum."""
from pathlib import Path
from fractions import Fraction
from collections import Counter
from itertools import product
from math import comb, factorial
import csv,io,hashlib,json,sys,os
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1]; files={}
def sha(b):return hashlib.sha256(b).hexdigest()
def take(name,h):
 data=(R.parent/name).read_bytes()
 assert h==sha(data)
 files[name]=h
 return json.loads(data)if name.endswith('.json')else list(csv.DictReader(io.StringIO(data.decode())))
q=take('dream-fresh-20261216/counts/paired-cells.csv','12bac096878717c0c30b765847a70c3dd13227da67339b58203902dbe9a7e8ec')
ee=take('dream-slots-20261221/checks/early-rows.json','cd438462bdb75afaf3683eab3776db2bbbb5babd72694d61c1c6aec90ebac407')
mm=take('dream-peer-20261218/checks/mix-rows.json','21622f497a0fe20b19d9219ed04700100c29637e5c09a4db9caaca5d62c49e99')
pre={x['root']:x for x in ee};mix={x['root']:x for x in mm}
assert len(ee)==len(mm)==len(pre)==len(mix)==459 and set(pre)==set(mix)
strata=Counter();occ=Counter()
for k,x in pre.items():
 y=mix[k]
 a=x['h'];b=x['b']
 assert (a['win'],b['win'])==(y['simple_H'],y['simple_B'])
 assert (a['slot']!=None or b['slot']==None)
 assert y['select14']==(b['win'] if b['slot']!=None else a['win'])
 def classify(v):return '-'if v['slot']==None else str(v['win'])
 strata[classify(a)+classify(b)]+=1
 occ[y['group']]+=1
def lookup(t):return '-'if t=='EMPTY'else '1'if t=='SELECTED'else '0'
def supply(t):return t in ('MISSED','SELECTED')
s2=Counter();o2=Counter()
for row in q:
 h,t=row['M1'],row['Mf1']
 s2[lookup(h)+lookup(t)]+=int(row['questions'])
 o2[{(False,False):'neither',(True,False):'H_only',(False,True):'B_only',(True,True):'both'}[supply(h),supply(t)]]+=int(row['questions'])
assert s2==strata and o2==occ
s=json.loads((R/'results.json').read_bytes())
assert strata['--']==s['totals']['missing_both']
assert strata['1-']==s['totals']['good_H_when_T_absent']
assert strata['1-']+strata['0-']==s['totals']['affected_after_common_append']
def pvalue(g,l):
 power=Fraction(1,2)**(g+l);total=power
 for i in range(min(g,l)):
  power=power*(g+l-i)/(i+1);total+=power
 return min(1,total*2)
def check(r,n):
 b,g,l,z=n
 assert b+z+g+l==459
 assert [r.get(v,0)for v in ('both','gain','loss','neither')]==[b,g,l,z]
 assert r['H']==b+l and r['T']==b+g and r['delta']==g-l
 exact=pvalue(g,l)
 assert Fraction(r['exact'])==exact and float(exact)==r['p2']
h1,t1,a,b,c=strata['10'],strata['01'],strata['1-'],strata['0-'],strata['--']
w,n=strata['11'],strata['00']
check(s['initial'],(w,t1,h1+a,n+b+c))
check(s['historical'],(w+a,t1,h1,n+b+c))
check(s['put_T_last'],(w+h1+a,0,0,n+t1+b+c))
res={}
for tag in ('observed_vs_appended_H','identical_tail','unrestricted_tail_sensitivity'):
 d=Counter()
 for x,y in product(range(a+1),range(b+1)):
  if tag=='observed_vs_appended_H' and (x!=a or y>0):continue
  ways=comb(a,x)*comb(b,y)
  for cc,g,l,z in product(range(c+1),repeat=4):
   if cc+g+l+z!=c:continue
   if tag=='observed_vs_appended_H' and (cc+g):continue
   if tag=='identical_tail'and(g+l):continue
   mult=factorial(c)//(factorial(cc)*factorial(g)*factorial(l)*factorial(z))
   d[(w+x+cc,t1+y+g,h1+a-x+l,n+b-y+z)]+=ways*mult
 z=s[tag]
 assert z['completions']==sum(d.values())and len(d)==len(z['cells'])==z['distinct']
 for f in z['cells']:
  k=tuple(f[t]for t in ('both','gain','loss','neither'))
  check(f,k)
  assert d.pop(k)==f['multiplicity']
 assert not d
 for attr,v in z['extrema'].items():
  entries=sorted(Fraction(r['exact'])if attr=='p2'else r[attr]for r in z['cells'])
  assert [float(entries[0]),float(entries[-1])]==v
 res[tag]=[z['completions'],z['distinct'],z['extrema']['delta'],z['extrema']['p2']]
ap=s['coverage']
check(ap['seven'],[occ[t]for t in ('both','B_only','H_only','neither')])
assert ap['opportunity_delta']==[-occ['neither'],occ['B_only']]
assert ap['tie_if_rescued']==occ['B_only']and ap['strictly_surpass_if_rescued']==occ['B_only']+1
assert ap['H_tail_slots_max']==7*(occ['neither']+occ['B_only'])and ap['H_tail_slots_max']+ap['H_tail_slots_saved']==459*7
assert ap['same_extension']==[-occ['H_only'],occ['B_only']]
out=dict(code=sha(Path(__file__).read_bytes()),provenance=files,results=sha((R/'results.json').read_bytes()),counts=strata,opportunity=occ,verified=True,tables=res,n=459)
data=(json.dumps(out,sort_keys=True,separators=(',',':'))+'\n').encode()
f=R/'checks/independent.json'
if f.exists():assert f.read_bytes()==data
else:
 assert not (R/'SHA256SUMS').exists()
 with f.open('xb')as o:o.write(data)
print(sha(data),res)
