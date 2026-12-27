"""Alternative approach: Arrow record batches, exact integer tuples, prefix occurrence and graph incidences.
Do not import the first program or use its inverse maps for the archived probabilities."""
from pathlib import Path
import sys,os,hashlib,json,math,collections
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077);os.nice(12)
import numpy as np,pyarrow as pa
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads((R/p).read_bytes())
G=read('checks/graphs.json');A=read('checks/no-role.json');Z=read('checks/normalized.json')
for x,f in [(G,'graph'),(A,'identity_free'),(Z,'proof')]:assert x['code'if f!='graph'else'source']==sha(R/'src'/(f+'.py'))
for f,art in [('input','inputs'),('numeric-bind','origin')]:
 p=R/'checks'/(f+'.json')
 assert sha(p)==(G if art=='inputs'else A)[art]
 for k,t in read(p).items():assert sha(P/k)==t
I=E/'dream-stop-invariance-20261227';x=read(I/'checks/footprint.json')
K=E/'dream-exposure-20261221'/'checks';order=read(K/'prior-order.json');order['Mf1']=read(K/'schedule.json')
by=collections.defaultdict(list);sem=collections.defaultdict(list)
n=0;keywords=set();contexts=set()
for arm,p in x['archives'].items():
 seen={i['processed']for j,i in enumerate(order[arm])if j<32*(len(order[arm])//32)}
 stream=pa.ipc.open_stream(str(P/p),options=pa.ipc.IpcReadOptions(included_fields=[3,4,5]))
 assert stream.schema.names==['prompt_input_ids','chosen_input_ids','rejected_input_ids']
 j=0
 for chunk in stream:
  vals=chunk.to_pydict()
  for t,a,b in zip(*vals.values(),strict=True):
   tokens=[]
   for z in (a,b):
    seq=tuple(t+z)
    assert len(seq)<2048
    end=[m for m in range(len(t),len(seq))if seq[m]==128001]
    assert end==[len(seq)-3,len(seq)-1]
    assert seq[len(t):len(t)+5]==(27,91,78191,91,397)
    assert seq[-2]==198 and seq[-3:-1]==(128001,198)
    # Scan every earlier active target for the site's two preceding tokens.
    # Any hit must be the first assistant-head target with the prompt as context.
    for m in range(len(t),len(seq)-1):
     if seq[m-2:m]==(128001,198):
      assert m==len(t)and seq[m]==27
      contexts.add(seq[:m])
    assert seq[len(t)+3:len(t)+5]==(91,397)
    tokens.append(seq[:-1]);keywords.add(seq[:-1]);n+=len(z)
   by[arm].append((*tokens,tuple(t)))
   if j in seen:sem[arm].append(by[arm][-1])
   j+=1
 assert j==len(order[arm])
assert len(keywords)==G['integrity']['states']and not(keywords&contexts)and n==x['combined']['all']['scored']
counts=0;maxerr=0.;roles={}
for key,u in (('all',by),('active',sem)):
 u['combined']=[item for v in u.values()for item in v]
 for arm,v in u.items():
  a,b,p=zip(*v)
  left=set(a);right=set(b)
  both=left&right
  # Only one shared state is possible here. Inspect its two neighbourhoods.
  assert len(both)==int(arm=='combined')
  assert all(t!=k for t,k in zip(a,b))
  adj=collections.defaultdict(set)
  for i,j in zip(a,b):adj[i].add(j)
  special=set().union(*(adj[r]for r in both))
  assert not special&left
  # There is no directed cycle. A source, a middle state and a terminal state suffice.
  cls=lambda k:2 if k in special else int(k in right)
  h=G['groups'][key][arm]
  assert h['pairs']==len(v)and h['arcs']==sum(map(len,adj.values()))and not h['arcs_on_cycles']
  assert h['distinct_states']==len(left|right)and h['changed_states']==len(right)and h['distinct_prompts']==len(set(p))
  assert h['uniform_limit_possible']and h['self_loops']==0
  assert h['shared_roles']==len(both)and h['longest_path']==1+int(bool(both))
  histogram=collections.Counter(str(cls(z))for z in left|right)
  assert histogram==h['depths']
  steps=np.asarray([cls(k)-cls(t)for t,k in zip(a,b)])
  assert np.all(steps==1)and h['edge_gaps']=={'1':len(v)}
  for s in [0,1,2,4,6]:
   d=h['examples'][str(s)]
   # probability under logistic pair normalizer is 2**s/(1+2**s)
   ideal=-math.log(2**s/(2**s+1))
   anti=math.log(1+2**s)
   maxerr=max(maxerr,abs(d['mean_loss']-ideal),abs(d['increase_if_opposed']+math.log(2)-anti))
  roles[arm+'_'+key]=dict(depth=histogram,edges=len(v))
  counts+=len(v)
assert maxerr<2e-14
D=E/'dream-pair-shift-20261216'
files=read(D/'inputs/mapping.json');layouts=read(D/'inputs/layouts.json')
old0=read('checks/fixed139.json');assert sha(R/'checks/fixed139.json')==A['rows']
assert len(old0)==139
z={}
for k in old0:
 pair=layouts[k]['candidates'];which=[t['answer']for t in pair]
 i=files[k];sides=[which.index(i[j])for j in ['H','R']]
 with np.load(D/'raw/M1'/(k+'.npz'),allow_pickle=False)as mat:
  f=mat['log'].astype(float)
 ends=np.cumsum([len(x['suffix'])for x in pair])-1
 assert f.shape==(ends[1]+1,4)
 # Alternative use indexed vector, not per-document split. Ratio on the probability scale.
 last=f[ends[sides],2]
 assert np.all(last<0)and np.all(last>-300)
 vals=np.exp(last);q=vals*vals
 m=np.log((q[0]*vals[1]/(q[1]*vals[0]))**.1)
 L=np.logaddexp(-m,0)
 check=old0[k];sign=.0
 for val,k1 in zip([m,L,np.log(2)-L,*last],['margin','loss','gain','chosen','rejected']):
  sign=max(sign,abs(val-check[k1]))
 assert sign<2.e-13;maxerr=max(sign,maxerr)
 z[int(k)]=(float(L),i['source'])
 source=check['source'];assert source=={'M0':'M0','Mi':'M1'}[i['source']]
for group,source in [('all',None),('M0','M0'),('M1','Mi')]:
 t=A['groups'][group]
 losses=np.array([z[u][0] for u in sorted(z)if not source or z[u][1]==source])
 assert len(losses)==t['n'] and np.sum(losses<math.log(2))==t['improved']
 assert abs(math.log(2)-losses.mean()-t['gain'])<1.e-14
 gen=np.random.Generator(np.random.PCG64(20261227))
 values=[]
 for i in range(20):
  sub=gen.choice(losses,(1000,len(losses)),replace=True)
  values.extend(np.log(2)-sub.mean(1))
 values.sort()
 for u,c in zip((.025,.975),t['boot95']):
  m=(len(values)-1)*u;d=int(m);p=values[d]+(m-d)*(values[d+1]-values[d])
  assert abs(p-c)<1.e-13
assert Z['paths']==sum((3**(m+1)-1)//2 for m in range(1,7)) and Z['negative_control_changed']>0
from fractions import Fraction as Q
for s,recs in Z['exact_target_ratios'].items():
 for name,values in recs.items():
  assert len(values)==3
  if name=='square':
   assert all(0<Q(u)<1 for u in values);continue
  target={'constant':1,'regular':2**(10*int(s)),'reverse':Q(1,2**(10*int(s)))}[name]
  assert all(Q(v)/Q(w)==target for v,w in zip(values,values[1:]))
record=dict(verified=True,counts=roles,training_targets=n,nonfinal_collision=0,max_numerical_diff=maxerr,source_m1=139,resamples_each=20000,physical_weight_loads=0,model_runs=0,training=0,api=0,gpu=0,
 inputs={f:sha(R/'checks'/(f+'.json'))for f in ['graphs','no-role','normalized']},checker=sha(Path(__file__)))
file=R/'checks/independent.json'
b=(json.dumps(record,sort_keys=True,indent=1,ensure_ascii=False)+'\n').encode()
if file.exists():assert file.read_bytes()==b
else:
 assert not (R/'SHA256SUMS').exists()
 with file.open('xb')as w:w.write(b)
print('verified',counts,maxerr)
