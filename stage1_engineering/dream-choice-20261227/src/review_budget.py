"""Exploratory exact allocation diagnostic. No text or model access."""
from pathlib import Path
import sys,math,collections,json,hashlib,os
from fractions import Fraction as F
from math import comb as binom
assert sys.flags.isolated and __debug__ and not os.getenv("CUDA_VISIBLE_DEVICES")
root=Path(__file__).resolve().parents[1]
plan='../../analysis/dream-choice-20261227/QUOTA.md'
urls={plan:'9ea28371976f7f23e6e2dc270dda24859a6e3343296ae7ba6eb8f022de8345c6',
'checks/rows.json':'e5283e8f4fdaac703fb4d69c880e5958b4ad84b894c2874deec87157e0573720',
'checks/readouts.json':'f5630fbb41501dd7a99f0e0a71c97550e62a3aa1289a00d78355480ad4da6091',
'checks/quota.json':'8a6f5c39d9498d6cd8140c3535ce41a39622bc9a0422d03e5c427e6cad56cca1',
'../dream-pair-risk-20261224/checks/coded.json':'e45b092ecd9913a991ed3ea5da9a1661dc47e2a8abd3b35010cbecabb2be635d'}
ds={}
for k,h in urls.items():
 b=(root/k).read_bytes()
 assert hashlib.sha256(b).hexdigest()==h
 if k.endswith('json'):ds[Path(k).stem]=json.loads(b)
ii=sorted(ds['rows'],key=int)
r=[ds['rows'][i]for i in ii]
assert len(ii)==139
ALL=set(range(139))
R=[v['key']['R'] for v in r]
assert len(set(R))==len(R)
for m in 'HB':
 for x,y in zip(r,ds['coded'][m]):
  assert y['y']=={'?':'open',m:'forward','R':'reverse'}[x['win'][m+'R']]
  assert x['origin']==('M1'if y['origin']=='Mi'else y['origin'])
  assert y['longer']==(x['length'][m]>x['length']['R'])-(x['length'][m]<x['length']['R'])
# No reliance on unordered set iteration for lookup.
Y={j:[ds['coded'][m][j]['y'] for m in 'HB'] for j in ALL}
CATS=['reverse','forward','open']
def lab(m,j):
 if m!='union':return ds['coded'][m][j]['y']
 return 'reverse'if 'reverse'in Y[j]else 'forward'if Y[j]==['forward']*2 else 'open'
def ct(m,g):return {v:sum(lab(m,j)==v for j in g)for v in CATS}
def display(p):return {'fraction':str(p),'value':float(p)}
def compare(m,take,k):
 cells=collections.defaultdict(set)
 for j in ALL:
  tag=[r[j]['origin']]
  if k=='old_strata':
   v=ds['coded'][m][j]
   tag+=[str(v['small']),str(v['longer'])]
  cells['/'.join(tag) if k!='uniform'else '*'].add(j)
 pmf=[F(1)]
 expect={c:F(0)for c in CATS}; details={}
 for label,ids in sorted(cells.items()):
  c=ct(m,ids);sub=take&ids;t=len(sub);n=len(ids)
  details[label]=dict(size=n,taken=t,population=c,selected=ct(m,sub))
  for z in CATS:expect[z]+=F(c[z]*t,n)
  a=c['reverse'];mass=[F(binom(a,i)*binom(n-a,t-i),binom(n,t))for i in range(t+1)]
  assert sum(mass)==1
  new=[F(0)]*(len(pmf)+t)
  for i,p in enumerate(pmf):
   for h,b in enumerate(mass):new[i+h]+=p*b
  pmf=new
 assert len(pmf)==15 and sum(pmf)==1 and sum(expect.values())==14
 assert sum(i*t for i,t in enumerate(pmf))==expect['reverse']
 seen=ct(m,take)['reverse']
 return dict(cells=details,expected={c:display(expect[c])for c in CATS},pmf=[str(p)for p in pmf],tail=display(sum(pmf[seen:])))
out=dict(pins=urls,post_hoc=True,descriptive_only=True,source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),quota=14,
 union={'reverse':'R wins either','forward':'both exemplars win','open':'all other outcomes'},methods={})
ss=[]
for method,col in [('native','s'),('similarity','w')]:
 x=[ds['readouts'][a][col]for a in R]
 order=sorted(ALL,key=x.__getitem__,reverse=True)
 assert x[order[13]]>x[order[14]] and all(math.isfinite(v)for v in x)
 take=set(order[:14]);ss.append(take)
 rec=dict(selected_R=[R[j]for j in order[:14]],origin=collections.Counter(r[j]['origin']for j in take),lists={})
 for m in ('H','B','union'):
  obs=ct(m,take)
  if m!='union':
   assert all(obs[c]==F(ds['quota'][method]['measures'][m]['neg'][c]['exact'])for c in CATS)
  rec['lists'][m]=dict(population=ct(m,ALL),observed=obs,
     compare={k:compare(m,take,k)for k in (['uniform','origin']+(['old_strata']if m!='union'else []))})
 out['methods'][method]=rec
out['intersection']={k:dict(n=len(ids),counts={m:ct(m,ids)for m in ('H','B','union')})for k,ids in (
 ('both',ss[0]&ss[1]),('native_only',ss[0]-ss[1]),('similarity_only',ss[1]-ss[0]))}
p=root/'checks/quota-composition.json'
blob=(json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
if p.exists():assert p.read_bytes()==blob
else:
 assert not(root/'SHA256SUMS').exists()
 with p.open('xb')as f:f.write(blob)
print(hashlib.sha256(blob).hexdigest())
for method,rec in out['methods'].items():
 print(method,rec['origin'])
 for e,v in rec['lists'].items():
  print(e,v['observed'],[(k,round(t['expected']['reverse']['value'],3),round(t['tail']['value'],4))for k,t in v['compare'].items()])
print(out['intersection'])
