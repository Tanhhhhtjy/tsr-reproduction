from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bounds import *
from fractions import Fraction
s=json.loads((R/'summary.json').read_bytes());v=get(R/'checks/cells.json',s['tables']);rows=get(R/'checks/rows.json',s['rows'])
cert=v['qualified']['certificate']
def direct(a):
 f={}
 for k in DIMS:
  w=[]
  for slot in ['H','B','?']:
   x=collections.Counter(r['H'][k]-r['B'][k]for i,r in rows.items()if i in a and r['stratum']==slot)
   w.append([x[d]for d in (-1,0,1)])
  f[k]=dict(total=sum(r['H'if i in a else'B'][k]for i,r in rows.items()),delta=w)
  assert f[k]['total']==v[k]['B']+sum(z-x for x,y,z in w)
 return f
ar=[direct(k)for k in (set(),set(rows),{i for i,r in rows.items()if r['stratum']=='H'},set(cert['H_for_low']),set(cert['H_for_high']))]
assert all(v[k]['bounds']['retain']['perfect'][0]==ar[2][k]['total']for k in v)
assert [ar[i]['qualified']['total']for i in [3,4]]==[31,55]
assert [ar[i]['supported']['total']for i in [3,4]]==[15,30]
def calc(g,l,u):
 a=[]
 for k in DIMS:
  vv=v[k]
  a.append([vv['B']+sum(vv['sums'][z][j][q]for z,j in zip('HB?',(g,l,u)))for q in range(2)])
 return a
assert all(calc(20,10,2)[j]==list(x)for j,x in enumerate(((31,55),(65,88),(18,38),(15,30),(9,15))))
def prob(g,l):
 return Fraction(sum(math.comb(g+l,j)for j in range(g,g+l+1)),2**(g+l))
out={'methods':dict(zip(['B','H','winner_then_B','example_1','example_2'],ar)), 'p':str(prob(20,10)),'gain':20,'loss':10,'undecided_swaps':2,'conserved':dict()}
for d in DIMS:
 out['conserved'][d]=sum(r['B'][d]and r['H'][d]for r in rows.values())
print(put('checks/examples.json',out))
