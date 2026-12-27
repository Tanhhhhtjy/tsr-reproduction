"""Certify every interval and zero crossing from an independent polynomial construction."""
import sys,itertools,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from descartes import *
z=load_strengths()
metadata=get('checks/isolated.json');check(R/'checks/events.json',metadata['events'])
for f,h in metadata['files'].items():check(R/'src'/(f+'.py'),h)
r=get('checks/events.json');claims=r['comparisons'];cuts=r['cuts']
assert len(cuts)>0 and len(claims)==1754
job=ties('private/ties');raw=ties('raw/read');arr={j['id']:j['digit_logits'] for j in raw['rows']}
xx={}
for e in job:
 vals=arr[e['id']]
 assert all(y*16==int(y*16)for y in vals)
 v=list(map(lambda y:int(y*16),vals))
 assert v==z[e['root']]['rows'][e['key']]
 xx.setdefault(e['root'],{})[e['key']]=v
L=[Fraction(q['lower'])for q in cuts];U=[Fraction(q['upper'])for q in cuts]
assert all(a<b for a,b in zip(L,U)) and all(x<y for x,y in zip(U,L[1:]))
co=Counter();old_t1=[];st=time.monotonic()
step=Fraction(1,16);term=Fraction(1);v0=term
for n in range(1,32):
 term=term*step/n;v0+=term
v1=v0+2*term*step/32
# Bracket exp(1/16) rationally, check its sign at every root-neighborhood boundary it enters.
eq=0;events=defaultdict(list)
for h,(root,q) in enumerate(sorted(xx.items())):
 names=sorted(q)
 for i,j in itertools.combinations(range(len(q)),2):
  row=claims[eq];assert (row['root'],row['i'],row['j'])==(root,i,j)
  p=power_polys(q[names[i]],q[names[j]])
  results=[inspect_poly(t)for t in p]
  assert list(results[0])==[row['near_infinity_T'],len(row['points'])]
  assert [list(t)for t in results[1:]]==row['thresholds']
  sign=results[0][0]
  for n in row['points']:
   events[n].append(eq)
   assert at(p[0],L[n])==sign and at(p[0],U[n])==-sign
   sign=-sign
  dom=1 if results[1:]==[(1,0)]*4 else -1 if results[1:]==[(-1,0)]*4 else 0
  assert dom==row['dominator']
  # Legacy T=1 identity. Use integer evaluations of both rational bounds when necessary.
  p0=results[0][0]
  for n in row['points']:
   if U[n]<=v0:p0=-p0
   elif L[n]<v1:
    assert at(p[0],v0)==at(p[0],v1)
    p0=at(p[0],v0)
  old_t1.append(p0)
  co['differences']+=1;co['thresholds']+=4;co['identical']+=int(not p[0]);co['max_degree']=max(co['max_degree'],max(p[0],default=0)-min(p[0],default=0))
  eq+=1
 if h%50==0:print('checked',h,eq,round(time.monotonic()-st,1),flush=True)
assert eq==len(claims)and len(events)==len(cuts)
# All joint roots used here are the very same polynomial up to scale and powers of x.
for k,c in enumerate(cuts):
 assert sorted(c['pairs'])==events[k]
 tests=set()
 for idx in events[k]:
  a=claims[idx];f=xx[a['root']];nm=sorted(f)
  pr=power_polys(f[nm[a['i']]],f[nm[a['j']]])[0]
  tests.add(tuple((u-min(pr),Fraction(coef,pr[min(pr)]))for u,coef in sorted(pr.items())))
 assert len(tests)==1
co['unique_boundaries']=len(cuts);co['nonempty_thermal_states']=2*len(cuts)+1
co['shared_points']=sum(len(f)>1 for f in events.values())
print(co,'seconds',round(time.monotonic()-st,2))
s=save('checks/legacy-order.json',old_t1)
h=record('checks/lock.json',dict(independent=True,method='Integer Descartes shift and rational splitting; no quality table',number=co,
                 legacy=s,files=used,source={f:sha(R/'src'/(f+'.py'))for f in ('descartes','confirm')},isolation=sha(R/'checks/isolated.json')))
print('sealed',h)

