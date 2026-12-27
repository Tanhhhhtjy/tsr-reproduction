"""Separate read of seven archived ballot waves. Verify with exact integer mass functions."""
from pathlib import Path
import json,math,hashlib,sys
from fractions import Fraction
from collections import Counter
R=Path(__file__).resolve().parents[1];F=R.parent/'dream-fresh-20261216'
def fileh(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def get(s):return read(F/s)
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def grade(a):
 if not a:return '-'
 return states.get(a,'?')
def prob(g,b):
 m=g+b
 if not m:return 1
 w=math.comb(m,g)
 return float(Fraction(sum(math.comb(m,j) for j in range(m+1) if math.comb(m,j)<=w),2**m))
def interval(z):
 # Exact stratified empirical paired resampling, independent of the 100,000 draws.
 mass=[1];q=1;neg=0
 for typ in set(r['kind'] for r in z):
  d=Counter(r['action'] for r in z if r['kind']==typ)
  n=sum(d.values());neg+=n;q*=n**n
  for _ in range(n):
   p=[0]*(len(mass)+2)
   for j,v in enumerate(mass):
    p[j]+=d[-1]*v;p[j+1]+=d[0]*v;p[j+2]+=d[1]*v
   mass=p
 assert sum(mass)==q
 import itertools
 return [next(i-neg for i,s in enumerate(itertools.accumulate(mass)) if 40*s>=w*q) for w in [1,39]]
proof=read(R/'checks/reserve.json');records={r['root']:r for r in read(R/'checks/reserve-rows.json')}
assert fileh(R/'checks/reserve-rows.json')==proof['rows']
for path,pin in proof['pins'].items():assert fileh(R.parent.parent/path)==pin
a=get('checks/ballots.json');pre=get('checks/preblind.json')
assert pre['order']==fileh(F/'run/order.json') and pre['scores']==len(get('run/scores.json')) and pre['ratings']==fileh(F/'run/scores.json') and pre['complete']
states={};seen={}
for wave in range(1,8):
 k='q'+str(wave)
 path=F/('checks/'+k+'-joined.json');assert fileh(path)==a['hashes'][k]
 for id,v in read(path)['votes'].items():
  assert id not in seen or v==seen[id]
  seen[id]=v;states[id]={'YY':'Y','NN':'N'}.get(''.join(v),'U')
assert seen==get('run/votes.json')
active={x['id']:x['kind'] for x in get('inputs/questions.json') if x['id'] not in a['all_risk']}
assert len(active)==459 and set(records)==set(active)
scores={x['key']:x['score'] for x in get('run/scores.json')}
scheduled=get('run/order.json')
stats=[]
for i,typ in active.items():
 h=scheduled[i]['h']['order'];b=scheduled[i]['b']['order']
 assert all(sc[1:]==sorted(sc[1:],key=lambda k:digest('dream-fresh-extra/'+arm+'/'+i+'/'+k)) for arm,sc in [('h',h),('b',b)])
 keys=[h[0] if h else None,h[1] if len(h)>1 else None,b[0] if b else None,next((k for k in h[1:] if scores[k]==5),None)]
 t=records[i];assert t['keys']==dict(zip(['first','alt','later','same5'],keys))
 h1,h2,w2,top=map(grade,keys)
 assert [h1,h2,w2,top]==[t[k] for k in ['default','alt','next','same5']]
 assert h1!='?' and w2!='?' and (h1=='Y' or h2!='?')
 p=h1=='Y';l='Y' in (h1,h2);r='Y' in (h1,w2)
 s=[grade(k) for k in h]
 n=s.index('Y')+1 if 'Y'in s else 0
 assert '?' not in s[:n or len(s)]
 assert t['got_at']==n
 full= len(h)>1 and set(scores[k] for k in h)=={5.0}
 assert full==t['all5']
 assert t['kind']==typ
 stats.append(dict(root=i,default=h1,first=p,full=full,same=l,other=r,action=int(r)-int(l),kind=typ,coverage=n,tied=top,n=len(h),second=h2,late=w2))
proofs={}
for g,t in proof['summary'].items():
 z=[r for r in stats if g=='all' or r['kind']==g or r['default']==g or (g=='full' and r['full']) or (g=='other' and not r['full'])]
 a=sum(x['same'] for x in z);b=sum(x['other'] for x in z)
 d=Counter(x['action'] for x in z)
 assert len(z)==t['n'] and a==t['coverage_alt'] and b==t['coverage_next'] and t['first']==sum(x['first'] for x in z)
 assert (d[1],d[-1])==(t['only_later'],t['only_same'])
 assert abs(prob(d[1],d[-1])-t['exact2'])<1e-12
 assert sum(not x['first'] and x['same'] and x['other'] for x in z)==t['both_extra']
 assert sum(not (x['same'] or x['other']) for x in z)==t['neither']
 assert [sum(x['coverage'] in range(1,k+1) for x in z) for k in range(1,8)]==t['ceiling_at_seven']['cumulative']
 assert [sum(x['n']>=k and (x['coverage']==0 or x['coverage']>=k) for x in z) for k in range(1,8)]==t['checks_by_stage']
 assert [sum(x['first'] or x['tied'] in S for x in z) for S in [{'Y'},{'Y','?'}]]==[t['only_full_extra'][k] for k in ['low','high']]
 for key,field in [('extra','second'),('later','late'),('tied','tied')]:
  lo=sum((1 if x[field]=='Y' else int(x['first'] and x[field]=='-'))-int(x['first']) for x in z)
  hi=lo+sum(x[field]=='?' for x in z)
  assert [lo,hi]==[t['blind_swap_if_available'][key][j] for j in ['net_min','net_max']]
 ci=interval(z)
 assert max(abs(x-y) for x,y in zip(t['ci'],ci))<=1
 proofs[g]=dict(n=len(z),diff=b-a,exact_bootstrap_counts=ci,mc_counts=t['ci'],p=t['exact2'])
result=dict(verified=True,code=fileh(Path(__file__)),samples=len(stats),ballots=len(seen),matched_record_rows=len(records),waves=7,rows=fileh(R/'checks/reserve-rows.json'),checks=proofs)
path=R/'checks/reserve-independent.json'
if not path.exists():path.write_text(json.dumps(result,indent=1,sort_keys=True)+'\n')
assert read(path)==result
print('verified',len(stats),len(seen),proofs['all'],proofs['full'])

