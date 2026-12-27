"""Independent finite check using the stored two-vote log ratios themselves (not the margins)."""
import pathlib,sys,math,json,hashlib
from fractions import Fraction as Q
from collections import Counter
root=pathlib.Path(__file__).resolve().parents[1];prior=root.parent/'dream-polarity-20261224'
def get(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(prior/'SHA256SUMS')=='bc0cf191b91373228bb916b8dc359bfabaf6bea342c623e48c761ece71aab605'
manifest={str(pathlib.Path(t[66:])):t[:64]for t in (prior/'SHA256SUMS').read_text().splitlines()}
assert sha(prior/'checks/pairs.json')==manifest['checks/pairs.json']
left=get(prior/'checks/pairs.json')['B']
right=get(root/'checks/pairs.json')
assert sha(root/'checks/pairs.json')==get(root/'checks/gate.json')['files']['score']
links=get(root/'private/D.json');spec=get(root/'checks/limits.json');r=spec['counts']
metrics={};cuts={Q(0),Q(1)}
for uid,pos in links.items():
 x,y=left[pos['previous']],right[uid]
 if pos['world']=='B':x,y=y,x
 # Compare right and wrong log-odds from the two raw readouts on this same source.
 pass_d=Q(x['pass_q']['L'])-Q(y['pass_q']['L'])
 nofail_d=Q(y['fail_q']['L'])-Q(x['fail_q']['L'])
 if pass_d*nofail_d<0:cuts.add(abs(nofail_d)/(abs(nofail_d)+abs(pass_d)))
 metrics.setdefault(pos['key'],{})[pos['world']]=(pass_d,nofail_d)
seq=sorted(cuts)
# Integer comparisons for each interval with the mediant of adjacent rational events.
points=seq+[Q(a.numerator+b.numerator,a.denominator+b.denominator)for a,b in zip(seq,seq[1:])]
assert len(points)==spec['checks']
by_domain={}
for typ,o in r.items():
 def belongs(k):
  fam=k.split('-')[0]
  return typ in ['all',fam,'math'if fam in ('add','remain')else'rule']
 where=[k for k in metrics if belongs(k)]
 assert len(where)==o['n']
 pairs={k:[metrics[k]['A'],metrics[k]['B']]for k in where}
 for w in o['sensitivity']:
  z=Q(w['component_epsilon'])
  veto={};min_ok=max_ok=0
  for k,ab in pairs.items():
   low=min((x+y)/2 for x,y in ab)
   min_ok+=int(low>2*z);max_ok+=int(low> -2*z)
   indices=[i+1 for i,(a,b)in enumerate(ab)if a<= -2*z and b<= -2*z]
   if indices:veto[k]=indices
  assert w['equal_min']==min_ok and w['equal_max']==max_ok
  assert w['monotone_cap']==len(pairs)-len(veto)
  assert w['dominated_worlds']==sum(map(len,veto.values()))
  if not z:assert veto==o['dominated']
 def passset(z):
  u,v=z.numerator,z.denominator-z.numerator
  return {k for k,ab in pairs.items()if all(u*x+v*y>0 for x,y in ab)}
 groups=[passset(q)for q in points]
 collect=set().union(*groups)
 assert len(collect)==o['feasible_each']
 assert max(map(len,groups))==o['uniform_cap']
 assert set(pairs)-collect-set(o['dominated'])==set(o['inconsistent_weight'])
 if typ in ('math','rule'):by_domain[typ]=groups
assert spec['linear_both_domains']==any(len(a)>=22 and len(b)>=22 for a,b in zip(by_domain['math'],by_domain['rule']))
data=dict(ok=True,method='rational arithmetic on the four underlying L values, every breakpoint and interval mediant; no model call',cuts=len(cuts),cells=len(points),groups=len(r),limits=sha(root/'checks/limits.json'),script=sha(pathlib.Path(__file__)))
z=(json.dumps(data,sort_keys=True,separators=(',',':'))+'\n').encode()
out=root/'checks/limits-verified.json'
if out.exists():assert out.read_bytes()==z
else:
 assert not(root/'SHA256SUMS').exists()
 with out.open('xb')as f:f.write(z)
print('PASS',data)
