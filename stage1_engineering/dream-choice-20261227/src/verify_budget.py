"""Rebuild from raw historical codes and scalar interface. Count samples one row at a time."""
import os,sys,hashlib,json
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction
assert sys.flags.isolated and __debug__ and not os.getenv("CUDA_VISIBLE_DEVICES")
home=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def inp(p,expected):
 assert digest(home/p)==expected
 return json.loads((home/p).read_bytes())
got=inp('checks/quota-composition.json','31bdeb1f325010d328e949893b8fcaea38a75294a54cdb8cbdedd07ac003057d')
a=inp('../dream-roles-20261222/checks/linked.json','d3c57ab3f1f9cedf175a4d79cb7b2cf259287d1a26e3500bb704daf71ff9ef12')
z=inp('../dream-opportunity-20261216/private/links.json','db704ead945340974627e2086a9c0c27c2753e379653291d0123b0fa09fc28e1')
prices={'native':'1ae511d0c530148c5dc2f290c43e6f138ffb7288cf7374a0f3918f2d01c20e24','similarity':'094c9766b695264f5aab309665530618435114ea79ff25d45faccb14b2f955e8'}
assert len(a)==139 and set(a)=={q for q,r in z.items()if 'R'in r['tags']}
def tag(k):
 return hashlib.sha256(b'dream-pair-risk-20261224\0'+bytes.fromhex(z[k]['q']+z[k]['tags']['R'])).hexdigest()
def origin(k):return 'M1'if a[k]['origin']=='Mi'else 'M0'
def vote(k,s):
 v=a[k]['votes']['R>'+s] # use inverse votes
 return 1 if min(t or 0 for t in v)>0 else -1 if max(t or 0 for t in v)<0 else 0
def counts(indices,labels):
 return {v:sum(labels[x]==k for x in indices)for k,v in [(1,'reverse'),(0,'open'),(-1,'forward')]}
tops=[];nobs=0;ncells=0
for method,sha in prices.items():
 obj=inp('checks/score-'+method+'.json',sha)
 pick=[i for i in a if sum(obj[tag(j)]>obj[tag(i)]for j in a)<14]
 target=got['methods'][method]
 assert len(pick)==len(target['selected_R'])==14 and {tag(i)for i in pick}==set(target['selected_R'])
 assert dict(Counter(map(origin,pick)))==target['origin']
 tops.append(set(pick))
 for s in ['B','H','union']:
  signs={i:(max(vote(i,'B'),vote(i,'H'))if s=='union'else vote(i,s))for i in a}
  r=target['lists'][s]
  assert r['observed']==counts(pick,signs)and r['population']==counts(a,signs)
  for d,L in r['compare'].items():
   bins=defaultdict(list)
   for i,t in a.items():
    if d=='uniform':h='*'
    elif d=='origin':h=origin(i)
    else:
     y=t['d'][s]['L']-t['d']['R']['L']
     h='/'.join([origin(i),str(int(t['d']['R']['s'])),str((y>0)-(y<0))])
    bins[h].append(i)
   assert bins.keys()==L['cells'].keys()
   dist=Counter({0:1});avg=Counter()
   for name,items in bins.items():
    ncells+=1
    top=set(items).intersection(pick)
    t=len(top)
    assert L['cells'][name]==dict(size=len(items),taken=t,population=counts(items,signs),selected=counts(top,signs))
    table={(0,n):q for n,q in dist.items()}
    for i in items:
     avg[signs[i]]+=Fraction(t,len(items))
     b=Counter(table)
     for (j,y),num in table.items():
      if j<t:b[(j+1,y+int(signs[i]==1))]+=num
     table=b
    dist=Counter({n:q for (j,n),q in table.items()if j==t})
   for g,k in [(1,'reverse'),(0,'open'),(-1,'forward')]:assert Fraction(L['expected'][k]['fraction'])==avg[g]
   assert list(map(Fraction,L['pmf']))==[Fraction(dist[j],sum(dist.values()))for j in range(15)]
   assert Fraction(L['tail']['fraction'])==Fraction(sum(v for k,v in dist.items()if k>=r['observed']['reverse']),sum(dist.values()))
   nobs+=1
  for mode,group in [('both',tops[0]&tops[-1]),('native_only',tops[0]-tops[-1]),('similarity_only',tops[-1]-tops[0])]:
   if len(tops)==2:
    v=got['intersection'][mode]
    assert v['n']==len(group)and v['counts'][s]==counts(group,signs)
assert len(tops)==2 and nobs==16
report=dict(verified=True,exact_tables=nobs,probabilities=15*nobs,cells=ncells,topics=len(a),quota=14,source=digest(Path(__file__)),check=digest(home/'checks/quota-composition.json'),shared=len(tops[0]&tops[1]))
f=home/'checks/independent-quota.json'
blob=(json.dumps(report,sort_keys=True)+'\n').encode()
if f.exists(): assert f.read_bytes()==blob
else:
 assert not(home/'SHA256SUMS').exists()
 with f.open('xb')as file:file.write(blob)
print(report)
