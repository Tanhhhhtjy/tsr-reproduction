"""Second calculation using target log probabilities and exact rational stopped paths."""
import json,hashlib,sys,os,collections,math
from fractions import Fraction as F
from pathlib import Path
import numpy as np
assert __debug__ and sys.flags.isolated and not os.getenv("CUDA_VISIBLE_DEVICES")
os.umask(0o077)
D=Path(__file__).resolve().parents[1]
P=D.parent.parent
T=D.parent/"dream-pair-shift-20261216"
B=D.parent/"dream-label-cost-20261227"
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p: json.loads(p.read_bytes())
target=D/'summary.json'
meta=read(target); inputs=read(D/'checks/inputs.json')
assert sha(D/'checks/raw-hashes.json')==inputs['inputs']
assert sha(D/'inputs/four-policies.json')==inputs['margins']
assert sha(D/'src/extract.py')==inputs['script'] and sha(D/'src/account.py')==meta['version']
assert sha(D/'checks/items.json')==meta['rows']
refs=read(D/'checks/raw-hashes.json')
for name,h in refs.items():assert sha(P/name)==h,name
assert sha(T/'SHA256SUMS')=='e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2'
assert sha(B/'SHA256SUMS')=='438446610c1be02ddcef5f0335bf9546d44d85bfaaa714f71e7d9441f56d3a77'
assert (sha(B/'checks/rows.json')+'  checks/rows.json') in (B/'SHA256SUMS').read_text().splitlines()
rows=read(T/'inputs/layouts.json')
ids=read(T/'inputs/mapping.json')
prev=read(B/'checks/rows.json')
prior=read(D/'checks/items.json')
exp=read(D/'inputs/four-policies.json')
assert sorted(rows)==sorted(ids)==sorted(prev)==sorted(prior)==sorted(exp)
assert len(set(tuple(r['prefix']) for r in rows.values()))==len(ids)==139
sids=sorted(ids,key=int)
sol=['base','tail','live','full','last','nl']
def check(a,b):
 a=np.asarray(a);b=np.asarray(b)
 assert a.shape==b.shape
 assert np.isfinite(a).all()and np.isfinite(b).all()
 np.testing.assert_allclose(a,b,rtol=2e-11,atol=2e-11)
g=[];q=[];ends=[];delta=[];fn=0
for sid in sids:
 row=rows[sid];x=ids[sid];item=prior[sid];proof=prev[sid]['v']
 assert 128001 in row['prefix']
 ab={k['answer']:np.asarray(k['suffix']) for k in row['candidates']}
 order=[k['answer']for k in row['candidates']];a,b=x['H'],x['R']
 assert a!=b and set(ab)=={a,b}
 cd=min(len(ab[a]),len(ab[b]));i=int(np.nonzero(ab[a][:cd]!=ab[b][:cd])[0][0])
 assert i==exp[sid]['split']
 arrays=[]
 for model in ('M1','Mf1'):
  arc=T/'raw'/model/(sid+'.npz')
  with np.load(arc,allow_pickle=False)as file:
   raw=file['log'].astype(float)
  L=len(ab[order[0]])
  assert raw.shape==(L+len(ab[order[1]]),4)
  values=dict(zip(order,np.split(raw,[L])))
  assert np.array_equal(values[a][:i],values[b][:i])
  assert np.array_equal(values[a][i,[1,3]],values[b][i,[1,3]])
  checkraw=np.max(abs(raw[:,0]-raw[:,1]-raw[:,2]))
  delta.append(checkraw)
  arrays.append(values);fn+=len(raw)
 per_pair=np.zeros(6);ll=np.zeros((2,2));ll[:,0]=1
 for h,t in ((a,1),(b,-1)):
  seq=ab[h]
  pos=np.flatnonzero(seq==128001)
  assert list(pos)==[len(seq)-3,len(seq)-1] and seq[-2]==198
  s=pos[0]+1
  assert s>i and exp[sid]['bounds'][int(t<0)]==s
  ends.append(len(seq))
  p=np.stack([a0[h][:,2]for a0 in arrays])
  actual=np.clip(np.cumsum(seq==128001)-(seq==128001),0,1).astype(bool)
  assert actual.sum()==2 and not actual[s-1]
  assert np.isfinite(p).all()and np.max(p)<=0
  c=np.stack([p[0],np.where(actual,p[1],p[0]),np.where(actual,p[0],p[1]),p[1],
   np.where(np.arange(len(seq))==len(seq)-1,p[1],p[0]),np.where(seq.size-2==np.arange(len(seq)),p[1],p[0])])
  assert np.array_equal(c[0,~actual],c[1,~actual]) and np.array_equal(c[2,~actual],c[3,~actual])
  per_pair+=t*(np.sum(c,axis=1)-p[0].sum())/10
  sens=1-np.exp(p)
  ll[:,0]+=sens[:,i+1:s].sum(axis=1)
  ll[:,1]+=sens[:,s:].sum(axis=1)
 check(per_pair,[exp[sid]['m'][s] for s in sol])
 check(per_pair[2:4],[proof['live'],proof['full']])
 check(per_pair[1],per_pair[4]+per_pair[5])
 check(ll,[[exp[sid]['units'][k][j]for j in ('active_units','extra_units')]for k in ('M1','Mf1')])
 y=proof['sign'];assert y==item['label']
 assert proof['old']==(item['origin']=='M0')and item['complete']==proof['clean'] and item['distinct']==proof['noearly']
 # Distinct second implementation, full 2-label loss table then lower/upper envelope.
 gains=np.log(2)-np.logaddexp(0,-np.outer([1,-1],per_pair))
 lo,hi=(gains.min(0),gains.max(0)) if not y else (gains[int(y==-1)],)*2
 for j,arm in enumerate(sol):
  k=item['arm'][arm]
  check([k['m'],k['train'],k['lo'],k['hi'],k['loss']],[per_pair[j],gains[0,j],lo[j],hi[j],np.log(2)-gains[0,j]])
 for u,v in enumerate(['reference','end']):
  scale=.2/(1+np.exp(per_pair[u*3]))
  check([item['analytic'][v+'_'+k]for k in ['live','tail']],ll[u]*scale)
 check(item['analytic']['end_recomputed_live'],ll[1,0]*.2/(1+np.exp(per_pair[2])))
 check(item['analytic']['scalar_ratio'],(1+np.exp(per_pair[3]))/(1+np.exp(per_pair[2])))
 g.append(np.stack([per_pair,gains[0],lo,hi]))
 q.append([True,proof['noearly'],proof['clean'],proof['old'],not proof['old'],y>0,y<0,y==0])
assert fn==142482 and len(ends)==278
G=np.array(g)
for k,mask in zip(('all','no_early','clean','M0','M1','supported','opposed','undecided'),np.asarray(q).T):
 table=meta['tables'][k];ss=G[mask];n=len(ss);assert n==table['n']
 for j,a in enumerate(sol):
  z=table['arms'][a];m,c,l,h=ss[:,:,j].mean(0)
  check([z['m'],z['train'],z['lo'],z['hi'],z['loss'],z['total_loss'],z['median_gain']],[m,c,l,h,math.log(2)-c,(math.log(2)-c)*n,np.median(ss[:,1,j])])
  # Check signs in the independently validated per-token differences, avoiding cancellation in long sentence sums.
  raw=np.array([exp[s]['m'][a]for s,include in zip(sids,mask)if include])
  assert z['gain_count']==sum(raw>0)and z['decrease_count']==sum(raw<0)
 _,t,l,f,_,_=ss[:,1,:].mean(0)
 check([table[v]for v in ('interaction','tail_first','tail_later','tail_half','visible_half','ratio_just_tail','ratio_if_averaged_over_orders')],[f-t-l,t,f-l,(t+f-l)/2,(l+f-t)/2,t/f,(t+f-l)/2/f])
 members=[prior[s]['analytic']for s,include in zip(sids,mask)if include]
 stats=table['analytic']
 for v in members[0]:check(stats[v],np.mean([w[v]for w in members]))
 for term in ['reference','end']:
  check(stats[{'reference':'reference','end':'endpoint'}[term]+'_fraction'],stats[term+'_tail']/(stats[term+'_tail']+stats[term+'_live']))
 check(stats['end_active_reweight_ratio'],stats['end_recomputed_live']/stats['end_live'])
 check(stats['median_end_reweight'],np.median([w['scalar_ratio']for w in members]))
rng=np.random.default_rng(2026122704)
draws=np.concatenate([rng.choice(G[:,1,1],size=(500,139),replace=True).mean(1)for _ in range(40)])
check(np.percentile(draws,[2.5,97.5]),meta['interval'])
assert meta['outcome']=='POSITIVE_AT_IDENTICAL_BEHAVIOR' and G[:,1,1].mean()>0
def next_prob(history,model):
 # A toy vocabulary with three ordinary tokens and 0=EOS. The prompt ends in 0.
 assert history[:2]==(2,0)
 w=[1+((a+1)*(3+sum((i+2)*(b+1)for i,b in enumerate(history)))+a*a+5*model)%17 for a in range(4)]
 return [F(x,sum(w)) for x in w]
def enumerate_paths(early,late,cap):
 paths={}
 def visit(g,m):
  if len(g)==cap or (len(g) and g[-1]==0):paths[g]=m;return
  w=next_prob((2,0)+g,late if 0 in g else early)
  for a,x in enumerate(w):visit(g+(a,),m*x)
 visit((),F(1))
 assert sum(paths.values())==1
 return paths
tests=[]
assert next_prob((2,0,0),0)!=next_prob((2,0,0),1)
for k in range(1,7):
 z={pair:enumerate_paths(*pair,k)for pair in [(0,0),(0,1),(1,0),(1,1)]}
 assert z[0,0]==z[0,1] and z[1,0]==z[1,1] and z[0,0]!=z[1,1]
 tests.append(dict(cap=k,distinct_outcomes=len(z[0,0]),unit_mass=True,late_swap_mismatches=0,positive_control=z[0,0]!=z[1,1]))
out=dict(verified=True,source_hashes=len(refs),positions=fn,completions=len(ends),records=len(rows),raw_logit_reconstruction_max_absolute=float(max(delta)),arms=sol,
  base_and_tail_live_and_full_equal_on_stopped_paths=True,toy_exact_checks=tests,terminal_paths_per_early_choice=sum(t['distinct_outcomes']for t in tests),tables=8,
  bootstrap=20000,main=float(G[:,1,1].mean()),interval=meta['interval'],script=sha(Path(__file__)),summary=sha(target))
dest=D/'checks/independent.json'
enc=(json.dumps(out,indent=2,sort_keys=True)+'\n').encode()
if dest.exists():assert dest.read_bytes()==enc
else:
 assert not (D/'SHA256SUMS').exists()
 with dest.open('xb')as f:f.write(enc)
print(len(rows),fn,out['main'],out['terminal_paths_per_early_choice'],out['raw_logit_reconstruction_max_absolute'],sha(dest))
