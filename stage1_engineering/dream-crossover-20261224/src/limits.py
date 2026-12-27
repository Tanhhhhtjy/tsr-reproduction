"""Upper bounds only, after the frozen result. Does not change the readout or choose a coefficient."""
import pathlib,sys
from fractions import Fraction as F
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
plan()
bind(A/'LIMITS.md','0a318a375b79eeb7babb30a338426f96ddcc1f9db0acb52af50ad6f201fb1d5c')
bind(R/'checks/comparison.json','e104e5f656dda2802f88815f0b859e1ff1665b8e4111cbb255b53b00ddb8a011')
assert read('checks/independent.json')['independent_route']=='STOP_RELATIVE_CONTENT'
r=read('checks/comparison.json')
def sign_grid(x):
 lo=F(0);hi=F(1)
 for p,n in x:
  if max(p,n)<=0:return None
  if p<=0:hi=min(hi,n/(n-p))
  elif n<=0:lo=max(lo,n/(n-p))
 if lo>=hi:return None
 return lo,hi
def build(key):
 row=r[key]
 assert all(row['valid'])
 t=row['branch']
 return [(F(t['pass_q'][k])*sgn,F(t['fail_q'][k])*sgn) for k,sgn in [('first',1),('second',-1)]]
def check(x):
 i=sign_grid(x)
 if i:return (i[0]+i[1])/2
 return None
def rights(key,w):
 return min(n+(p-n)*w for p,n in grid[key])>0
def tally(group):
 rows={k:grid[k]for k in group}
 feasible={k:sign_grid(x)for k,x in rows.items()}
 probes=sorted(set([F(0),F(1)]+[z[0]for z in feasible.values()if z]))
 maxjoint=max(sum(bool(g and g[0]<=q<g[1])for g in feasible.values())for q in probes)
 # A successful strict ordering at a boundary persists in an open one-sided neighbourhood.
 # Independent enumeration tests exact endpoints and adjacent open intervals, including infeasible sources.
 brute=max(sum(rights(k,v)for k in group)for v in cuts)
 assert maxjoint==brute
 def cause(lines):
  return [i for i,(p,n)in enumerate(lines,1)if p<=0 and n<=0]
 veto={k:cause(z)for k,z in rows.items()if cause(z)}
 no_mix=[k for k in group if k not in veto and not feasible[k]]
 assert maxjoint<=len(rows)-len(veto)-len(no_mix)
 tab=[]
 for eps in [0,read('checks/D-witness.json')['delta_L'],protocol()['witness_max_L_diff']]:
  tol=2*F(eps)
  easy=hard=blocked=both_bad=0
  for k,z in rows.items():
   u=min(F(r[k]['first']),-F(r[k]['second']))
   easy+=u>-tol;hard+=u>tol
   blocked+=any(max(duo)<=-tol for duo in z)
   both_bad+=sum(max(duo)<=-tol for duo in z)
  if eps==0:assert hard==easy==sum(r[k]['joint']for k in group) and blocked==len(veto)
  tab.append(dict(component_epsilon=eps,equal_min=hard,equal_max=easy,dominated_sources=blocked,dominated_worlds=both_bad,monotone_cap=len(rows)-blocked))
 return dict(n=len(rows),dominated=veto,blocked=len(veto),monotone_cap=len(rows)-len(veto),feasible_each=sum(bool(v)for v in feasible.values()),inconsistent_weight=no_mix,uniform_cap=brute,sensitivity=tab)
grid={k:build(k)for k in r}
cuts={F(0),F(1)}
for x in grid.values():
 for p,n in x:
  if p!=n and 0<=n/(n-p)<=1:cuts.add(n/(n-p))
starts=sorted(cuts)
cuts=sorted(cuts.union((x+y)/2 for x,y in zip(starts,starts[1:])))
for k,z in grid.items():
 assert bool(sign_grid(z))==any(rights(k,w)for w in cuts)
 assert rights(k,F(1,2))==bool(r[k]['joint'])
for a in [-1,0,1]:
 for b in [-1,0,1]:
  for c in [-1,0,1]:
   for d in [-1,0,1]:
    z=[(F(a),F(b)),(F(c),F(d))]
    assert bool(sign_grid(z))==any(all(t*p+(4-t)*n>0 for p,n in z)for t in range(5))
sets={typ:[k for k,o in r.items()if typ in ('all',o['domain'],o['family'])]for typ in ['all','math','rule','add','remain','update','qualify']}
out={s:tally(x)for s,x in sets.items()}
conj=any(all(sum(rights(k,w)for k in sets[z])>=22 for z in ('math','rule'))for w in cuts)
for k,u in out.items():
 print(k,u['n'],u['blocked'],u['monotone_cap'],u['feasible_each'],u['uniform_cap'],[(v['equal_min'],v['equal_max'],v['monotone_cap'])for v in u['sensitivity']])
print('conjunction',conj,'bounds',save('checks/limits.json',dict(posthoc=True,strict=True,decision_unchanged=True,
  conditions='p=L_pass, n=-L_fail; higher is better. Dyadic stored differences. Equal weights use original computed score differences.',input=pins,counts=out,
  endpoints=len(starts),checks=len(cuts),fixtures=81,linear_both_domains=conj,script=sha(pathlib.Path(__file__)))))
