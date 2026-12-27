"""Recalculate with a closed combinatorial formula, disjoint witness certificates,
and direct sums of archived token-level values. No use of first implementation."""
import itertools,os,sys,collections,math,hashlib,json
from pathlib import Path
import numpy as np
import pyarrow as pa,pyarrow.compute as pc
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077);os.nice(15)
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
def sha(p):return hashlib.sha256((R/p).read_bytes()).hexdigest()
def load(p,v=None):
 if v:assert sha(p)==v
 return json.loads((R/p).read_bytes())
def check(x,y):
 assert abs(x-y)<2e-10,(x,y)
def manifest(name,h):
 parent=E/name
 assert sha(parent/'SHA256SUMS')==h
 index={str(Path(t[66:])):t[:64]for t in (parent/'SHA256SUMS').read_text().splitlines()}
 def get(file,array=False):
  path=parent/file
  assert sha(path)==index[file]
  if not array:return load(path)
  with np.load(path,allow_pickle=False)as z:return z['log'].astype(float)
 return get
s=manifest('dream-stop-invariance-20261227','bb788cc21f44a23da1e82b7a27fabcfdf2e628150aacb46361ac38a4d6420b8b')
d=manifest('dream-pair-shift-20261216','e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2')
x=manifest('dream-exposure-20261221','d51f548da309e17b09ff702e775c5ba1598042e3c16e5861b1242a4686ef93f9')
S=s('checks/footprint.json')
en=load('checks/inputs.json')
for p,b in en['bindings'].items():assert sha(P/p)==b
lengths=load('checks/lengths.json',en['rows'])
arr=load('checks/masks.json')
assert arr['original_inputs']==sha('checks/inputs.json')
blocks=load('checks/blocks.json',arr['blocks'])
ex=load('checks/actual.json')
assert ex['verified']and not(ex['cuda']or ex['weights'] or ex['training'])and ex['predictions']==sha('checks/masks.json')
assert ex['source']==sha(E/'judge-stage1-20261119/rebuild/env/lib/python3.10/site-packages/trl/trainer/dpo_trainer.py')
for path,name,key in [(arr,'layout','program'),(ex,'actual','program'),(en,'inputs','program')]:
 assert path[key]==sha('src/'+name+'.py')
# Distinct route to the trimming condition: run a one-line mask for each visible position.
def ids(b,jj):
 n0=max(b[k][0]for k in jj)+max(max(b[k][1:])for k in jj)
 filled=[[1]*(b[k][0]+t) + [0]*(n0-b[k][0]-t)for k in jj for t in b[k][1:]]
 length=n0
 for pos in range(n0-1,-1,-1):
  if any(row[pos] for row in filled):break
  length=pos-1
 flags={}
 for i,j in enumerate(jj):
  nh=sum(filled[2*i][length:]);nr=sum(filled[2*i+1][length:])
  assert {nh,nr}<={0,1}
  flags[j]=nh+nr*2
 return flags
def estimate(b,i):
 # A target can lose an ending only if it has maximal joint length and
 # there is another member outside the rectangle of its two separate lengths.
 p,*y=b[i];w=max(y)
 eligible=[(t,max(z)) for j,(t,*z)in enumerate(b)if j!=i and t+max(z)<=p+w]
 c=sum(t<=p and s<=w for t,s in eligible)
 n=math.comb(len(eligible),3)-math.comb(c,3)
 k=int(y[0]==w)+2*int(y[1]==w)
 result=[4495-n,0,0,0];result[k]=n
 return result
scope=x('checks/prior-order.json')|dict(Mf1=x('checks/schedule.json'))
rows=0;aligned=0
counts=collections.Counter()
for stage,order in scope.items():
 name=S['archives'][stage];assert sha(P/name)==S['input_hashes'][name]
 with pa.ipc.open_stream(str(P/name),options=pa.ipc.IpcReadOptions(included_fields=[3,4,5]))as reader:df=reader.read_all()
 cols=[pc.list_value_length(c).to_pylist()for c in df.columns]
 view=[[c[k['processed']]for c in cols]for k in order if k['step']]
 assert lengths[stage]==view
 assert max(map(max,view))<2048
 for j,p in enumerate(blocks[stage]):
  span=view[32*j:32*(j+1)]
  assert p['single']==[[0]*32,0]
  assert p['random4'][0]==[estimate(span,i)for i in range(32)]
  for tag,groups in [('four',[range(4*a,4*a+4)for a in range(8)]),('rank',[range(a,32,8)for a in range(8)])]:
   seen={};num=0
   for group in groups:
    sig=ids(span,group)
    seen.update(sig);num+=any(sig.values())
   assert p[tag]==[[seen[t]for t in range(32)],num]
  rows+=32
  # Every ordered row keeps the first EOS no matter which of its tails is kept.
  for i,z in enumerate(span):
   assert min(z[1:])>=8
   for t,name in enumerate(["chosen","rejected"],1):
    if z[t]==8:
     assert z[3-t]>8
     counts[stage+"_"+name+"_only_frame"]+=1
     assert all(not v or not(j&t) for j,v in enumerate(p["random4"][0][i]))
   for m,hist in enumerate(p['random4'][0][i]):
    if hist:
     counts['positive_patterns']+=1
     for k in range(2):
      assert z[k+1]-int(bool(m&(1<<k)))>=z[k+1]-2
  aligned+=1
 for typ in ['single','four','rank','random4']:
  denominator=4495 if typ=='random4'else 1
  item=arr['tables'][stage][typ]
  hist=[0]*4
  batches=sum(t[typ][1]for t in blocks[stage])
  for t in blocks[stage]:
   for lab in t[typ][0]:
    if typ=='random4':hist=[n+m for n,m in zip(hist,lab)]
    else:hist[lab]+=1
  a,b,c,v=hist
  assert item['histogram']==hist and batches==item['affected_batches_num']
  for key,raw in [('affected_pairs',b+c+v),('chosen',b+v),('rejected',c+v),('both',v),('removed',b+c+2*v)]:
   check(item[key],raw/denominator)
  if typ!='random4':assert ex['totals'][stage][typ+'_removed']==b+c+2*v
for name,tab in arr['tables']['total'].items():
 for k in ('pairs','affected_pairs','chosen','rejected','both','removed','batches','affected_batches'):
  check(tab[k],sum(arr['tables'][j][name][k]for j in scope))
assert rows==12736 and aligned==398
details=load('checks/effect.json')
assert details['raw']==sha('checks/actual.json')and details['source']==sha('src/effect.py')
archive=load('checks/counterfactual139.json',details['rows'])
mapping=d('inputs/mapping.json');toks=d('inputs/layouts.json')
index={str(k['i']):k['position'] for k in scope['Mf1']if k['step'] is not None}
assert len(archive)==139 and set(archive)==set(mapping)==set(toks)
costs={};covered=0
for sid,r in archive.items():
 pos=index[sid];k,j=divmod(pos,32)
 assert r['position']==pos and r['step']==k+1 and r['source']==mapping[sid]['source']
 assert r['counts']==blocks['Mf1'][k]['random4'][0][j]
 assert all(r[tag]==blocks['Mf1'][k][tag][0][j]for tag in ['single','four','rank'])
 tags=[z['answer']for z in toks[sid]['candidates']];lens=[len(z['suffix'])for z in toks[sid]['candidates']]
 lp={}
 for m in ['Mf1','M1']:
  aa=d('raw/'+m+'/'+sid+'.npz',True)
  assert aa.shape==(sum(lens),4)
  covered+=len(aa)
  lp[m]=dict(zip(tags,np.split(aa[:,2],[lens[0]])))
 h,q=mapping[sid]['H'],mapping[sid]['R']
 assert [len(toks[sid]['prefix']),len(lp['M1'][h]),len(lp['M1'][q])]==lengths['Mf1'][pos]
 def value(a,b):
  def d0(model):
   return np.sum(lp[model][h][:len(lp[model][h])-a],dtype=np.float64)-np.sum(lp[model][q][:len(lp[model][q])-b],dtype=np.float64)
  return float((d0('Mf1')-d0('M1'))/10)
 ms=[value(*mask)for mask in [(0,0),(1,0),(0,1),(1,1)]]
 np.testing.assert_allclose(ms,r['margin'],atol=2e-10,rtol=0)
 check(r['visible'],value(2,2))
 costs[pos]=np.logaddexp(0.,-np.array(ms))
 for idx,freq in enumerate(r['counts']):
  if freq:assert np.sign(ms[idx])==np.sign(ms[0])
assert covered==142482
for sub,pool in [('all',list(archive.values())),('clean',[r for r in archive.values()if r['complete']])]+[(c,[r for r in archive.values()if r['source']==c])for c in ['Mi','M0']]:
 report=details['results'][sub]
 assert len(pool)==report['n']
 for tag in ['single','four','rank','random4','through_eos']:
  group=report['tables'][tag]
  delta=0.;raw=0.;changes=0.;los=0.;diffs=0.;flips=0.
  for r in pool:
   m=r['margin'][0]
   if tag=='through_eos':w=[1];z=[r['visible']]
   else:
    w=[v/4495 for v in r['counts']]if tag=='random4'else [int(j==r[tag])for j in range(4)]
    z=r['margin']
   los+=np.logaddexp(0.,-np.array(z))@np.array(w)
   changes+=sum(a for v,a in zip(z,w) if abs(v-m)>1e-10)
   diffs+=sum(a*abs(v-m) for v,a in zip(z,w))
   flips+=sum(a for v,a in zip(z,w)if np.sign(v)!=np.sign(m))
   raw+=np.dot(w,z)
  for name,num in [('loss',los/len(pool)),('gap',raw/len(pool)),('changed',changes),('abs_diff',diffs/len(pool)),('flips',flips)]:
   check(group[name],num)
joint=load('checks/joint.json');sets=load('checks/joint-certificates.json',joint['certificates'])
assert sha('src/joint.py')==joint['source']and joint['plan']==sha(P/'analysis'/R.name/'BOUNDARY.md')
seen=0;bins=collections.Counter()
def mask(b,g,k):
 # Joint-length ties hit only when some partner exceeds one of the separate widths.
 p,h,r=b[k];w=max(h,r)
 if any(b[i][0]+max(b[i][1:])>p+w for i in g):return 0
 if all(b[i][0]<=p and max(b[i][1:])<=w for i in g):return 0
 return int(h==w)+2*int(r==w)
def impossible(b,req):
 # Independently eliminate unsupported patterns with necessary group feasibility and exact covers.
 by_id={t:[] for t in req}
 for group in itertools.combinations(range(32),4):
  inter=set(req)&set(group)
  if not inter:continue
  if all(mask(b,group,j)==req[j]for j in inter):
   for j in inter:by_id[j].append(frozenset(group))
 def finish(remaining,used):
  if not remaining:return True
  first=min(remaining,key=lambda k:len(by_id[k]))
  return any(finish(remaining-option,used|option)for option in by_id[first] if not option&used)
 return not finish(set(req),set())
for sid,c in sets.items():
 start=(int(sid)-1)*32;span=lengths['Mf1'][start:start+32]
 known={p-start for p in costs if start<=p<start+32}
 assert sorted(known)==c['monitored']
 perms=list(itertools.product(*[[n for n,hist in enumerate(estimate(span,k))if hist]for k in sorted(known)]))
 assert len(perms)==c['independent']
 for v in perms:
  key=''.join(map(str,v));need=dict(zip(sorted(known),v))
  if key not in c['witness']:
   assert impossible(span,need)
   bins['absent']+=1
   continue
  z=c['witness'][key];arms=[]
  for item in z['groups']:
   group=[i for i in range(32)if (item>>i)&1]
   assert len(group)==4;arms.extend(group)
   for i in set(group)&known:assert mask(span,group,i)==need[i]
  assert sorted(arms)==list(range(32))
  check(z['loss_sum'],sum(costs[start+k][q]for k,q in need.items()))
  bins['certificates']+=1
 seen+=len(known)
assert seen==139 and joint['sum_possible']==bins['certificates']and joint['sum_independent']==sum(bins.values())
for fn,key in [(min,'min_loss'),(max,'max_loss')]:
 a=sum(fn(c['loss_sum']for c in s1['witness'].values())for s1 in sets.values())/139
 check(joint[key],a)
 counter=sum(fn(costs[r['position']][u]for u,v in enumerate(r['counts'])if v)for r in archive.values())/139
 check(counter,a)
z=dict(verified=True,steps=aligned,retained_pairs=rows,combinations_rebuilt=rows*4495,independent_rule='sum length ceiling minus componentwise ceiling',certificates=bins,logprobs=covered,
       counts=counts,pins={k:sha(k)for k in ['checks/masks.json','checks/effect.json','checks/joint.json','checks/actual.json','src/audit.py']})
p=R/'checks/independent.json';b=(json.dumps(z,sort_keys=True)+'\n').encode()
if p.exists():assert p.read_bytes()==b
else:
 assert not (R/'SHA256SUMS').exists()
 with p.open('xb')as f:f.write(b)
print('verified',seen,z)
