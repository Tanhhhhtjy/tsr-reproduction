"""Recover the three pair results and single grades independently, then subset-count the possibilities."""
import os,sys,hashlib,json,collections,math,itertools
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'src'))
import oldballots as src
from scipy.stats import binom
import numpy as np
assert __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
os.nice(12)
h=src.h
def pull(k,sha):
 assert h(R/k)==sha
 return src.read(k)
s=src.read('summary.json')
assert s['code']==h(R/'src/bounds.py')
for p,sha in pull('checks/origins.json',s['bind']).items():assert h(R.parents[1]/p)==sha
def subsets(changes):
 # Keep at every chosen count the number of the subsets achieving each value.
 group=[{0:1}]
 for val in changes:
  group.append({})
  for c in reversed(range(1,len(group))):
   for d,n in group[c-1].items():
    group[c][d+val]=group[c].get(d+val,0)+n
 assert all(sum(x.values())==math.comb(len(changes),j)for j,x in enumerate(group))
 return group
t=src.check_old()
r=pull('checks/rows.json',s['rows']);assert len(t)==len(r)==139
outcomes=pull('checks/cells.json',s['tables'])
for i,z in t.items():
 assert r[i]['stratum']==z['win']['BH']
 for k in 'HB':
  own=z['grade'][k];other=z['grade']['R'];y=z['win'][k+'R']
  criteria={'qualified':own=='Y','wins_R':y==k,'loses_R':y=='R',
    'supported':(own,other,y)==('Y','N',k),'opposite':(own,other,y)==('N','Y','R')}
  assert r[i][k]==criteria
shape=(40,48,54);index=np.indices(shape);g,l,u=index;right=47+g-l
pv=binom.sf(g-1,g+l,.5);success=pv<=.05
assert not np.isnan(pv).any()
checked=0;proof={}
for dim,v in outcomes.items():
 base=sum(a['B'][dim]for a in r.values())
 assert v['B']==base and v['H']==sum(a['H'][dim]for a in r.values())
 groups=[];ways=1
 for st in 'HB?':
  z=[a['H'][dim]-a['B'][dim]for a in r.values()if a['stratum']==st]
  dp=subsets(z);groups.append(dp)
  ways*=sum(sum(q.values())for q in dp)
  assert v['counts'][st]=={str(a):z.count(a)for a in [-1,0,1]}
  assert [[min(x),max(x)]for x in dp]==v['sums'][st]
 assert ways==1<<139
 # Cartesian product; each endpoint attained independently on each stratum.
 lo,hi=(base+sum(np.array(list(map(fn,ar)))[index[j]]for j,ar in enumerate(groups))for fn in [min,max])
 assert np.all(lo<=hi)and lo.shape==shape
 checked+=lo.size
 for k in ('retain','free'):
  keep=(u==0)if k=='retain'else (u>=0)
  m=v['bounds'][k];ok=keep&success
  assert m['pass_cells']==np.sum(success[:,:,0])
  assert m['possible_on_pass']==[int(lo[ok].min()),int(hi[ok].max())]
  for acc in range(87):
   cell=keep&(right==acc)
   assert m['accuracy'][acc]==[int(lo[cell].min()),int(hi[cell].max())]
  assert m['accuracy'][86]==m['perfect']
  bad=lo<=base if dim in ('qualified','supported','wins_R')else hi>=base
  mx=int(right[bad&keep].max())
  assert m['guarantee_at_least']==(mx+1 if mx<86 else None)
 cert=v['certificate']
 for variant in ('low','high'):
  q=set(cert['H_for_'+variant]);sig=tuple(sum(r[i]['stratum']==c for i in q)for c in 'HB?')
  assert sig==(cert['g'],cert['l'],cert['u'])and success[sig]
  actual=sum(d['H'if i in q else'B'][dim]for i,d in r.items())
  assert actual==(lo if variant=='low'else hi)[sig]==cert[variant[:2]]
 assert np.max((hi-lo)[success])==cert['same_count_gap']
 proof[dim]=dict(exact_upper=float(pv[sig]),swaps=len(q),net=cert['g']-cert['l'],known_right=int(right[sig]))
assert checked==518400
record=dict(verified=True,sources=len(t),distinct_choices=str(ways),ballots=len(src.grade)+len(src.edge),
  distinct_cells=s['entries'],metric_cells=checked,metric_endpoints=checked*2,by_accuracy=2*87*5,
  exact_test=proof,raw_files=len(src.refs),summary=h(R/'summary.json'),code=h(Path(__file__)),ballot_code=h(R/'src/oldballots.py'))
x=(json.dumps(record,ensure_ascii=False,indent=1,sort_keys=True)+'\n').encode()
p=R/'checks/independent.json'
if p.exists():assert p.read_bytes()==x
else:
 assert not (R/'SHA256SUMS').exists()
 with p.open('xb')as fp:fp.write(x)
print(checked,proof['qualified'])
