"""Sealed measurements. No generation, labels, adapters, optimization, remote I/O or GPU."""
import os, sys, pathlib, resource, fcntl, traceback
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
env()
start=time.monotonic()
start_dt=now()
os.nice(15)
lock=(R/'work'/'runner.lock').open('a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
spec=protocol()
mode=sys.argv[1]
assert mode=='prose'
stages='F'
assert (Z/'raw/outputs.json').is_file()
with (Z/'work/worker.lock').open('r')as lease:
 fcntl.flock(lease,fcntl.LOCK_SH|fcntl.LOCK_NB)
 fcntl.flock(lease,fcntl.LOCK_UN)
from tree import batches,split,steps
assert not (R/f'checks/{mode}-end.json').exists()
def free():
 return int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])//2**10
def counts():
 stats=Path('/proc/stat').read_text().splitlines()[1:]
 return {int(l.split()[0][3:]):list(map(int,l.split()[1:9])) for l in stats if l.startswith('cpu')}
def nodes():
 d0=counts();time.sleep(.5);d1=counts()
 busy={i:1-((d1[i][3]-v[3])+d1[i][4]-v[4])/max(1,sum(d1[i])-sum(v)) for i,v in d0.items()}
 valid=os.sched_getaffinity(0)
 result=[]
 for f in sorted(Path('/sys/devices/system/node').glob('node[0-9]*/cpulist')):
  cpus=set()
  for r in f.read_text().strip().split(','):
   v=r.split('-')
   cpus.update(range(int(v[0]),int(v[-1])+1))
  scores=[]
  for i in cpus & valid:
   t=Path('/sys/devices/system/cpu/cpu%d/topology/thread_siblings_list'%i).read_text().strip()
   sib=list(map(int,t.split(',')))
   if i==min(sib):
    scores.append((sum(busy[j]for j in sib),i))
  use=sorted(scores)[:spec['max_cores']]
  if len(use)==spec['max_cores']:result.append((sum(p for p,i in use),[i for p,i in use]))
 assert result
 return sorted(min(result)[1])
cores=nodes()
os.sched_setaffinity(0,cores)
nthreads=len(cores)
assert sorted(os.sched_getaffinity(0))==cores and nthreads<=12
os.environ.update(OMP_NUM_THREADS=str(nthreads),MKL_NUM_THREADS=str(nthreads),OPENBLAS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
assert free()>=81920
assets=check_assets()
import torch,numpy as np,transformers
from transformers.cache_utils import DynamicCache
from metric import pair
import importlib.metadata
assert all(importlib.metadata.version(k)==v for k,v in assets['versions'].items())
torch.set_num_threads(nthreads)
torch.set_num_interop_threads(1)
torch.set_grad_enabled(False)
torch.manual_seed(42)
torch.use_deterministic_algorithms(True)
assert not torch.cuda.is_initialized()
model_name=str(M)
definition=read('inputs/definition.json')
receipt=dict(pid=os.getpid(),cores=cores,threads=nthreads,start=start_dt,versions=assets['versions'],model=definition['model'],physical_weights=assets['files'],torch='fp32/cpu/eval/SDPA',mode=mode,protocol=read('freeze.json')['sha256'],nice=os.nice(0),cuda_initialized=False,card_seconds=0,api=0,train_steps=0,completions=0)
name='logs/'+mode+'-'+str(os.getpid())
def usage():
 return dict(ts=now(),wall=time.monotonic()-start,cpu=time.process_time(),rss_peak_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,free_mib=free())
def progress(stage,**kw):
 x=dict(stage=stage,**kw,**usage())
 print(x,flush=True)
 save('progress.json',dict(**receipt,**x),replace=True)
 with (R/(name+'.jsonl')).open('ab')as f:f.write(canon(x)+b'\n')
save(name+'.json',receipt)
def coords(mask):
 return (mask.cumsum(-1)-1).clamp(min=0)
def positions(mask,xs):
 p=coords(mask)
 if 'gap' in xs[0]:
  a,b=torch.tensor([x['gap']for x in xs]).T
  p+= (p>=a[:,None])*(b-a)[:,None]
 else:assert all('gap'not in x for x in xs)
 return p
def end(ids,mask,cache,xs):
 pos=positions(mask,xs)[:,-ids.size(1):].contiguous()
 r=model.model(input_ids=ids,attention_mask=mask,position_ids=pos,past_key_values=cache,use_cache=cache is not None,return_dict=True)
 out=model.lm_head(r.last_hidden_state[:,-1,:].contiguous())
 assert out.size()==(len(ids),128256) and out.isfinite().all()and out.dtype==torch.float32
 return out.reshape(-1,2,128256).numpy()

def shared(xs):
 cache=DynamicCache()
 mask=torch.empty((1,0),dtype=torch.long)
 groups=split(xs)
 for at,stage in enumerate(groups):
  if at>0:
   factor=(len(stage)//len(mask));assert factor*len(mask)==len(stage)
   cache.batch_repeat_interleave(factor)
   mask=mask.repeat_interleave(factor,dim=0)
  w=max(map(len,stage));inp=torch.zeros((len(stage),w),dtype=torch.long)
  bit=torch.zeros_like(inp)
  for j,u in enumerate(stage):
   inp[j,-len(u):]=torch.tensor(u);bit[j,-len(u):]=1
  mask=torch.cat([mask,bit],dim=1)
  if at==3:
   assert torch.equal(mask.sum(-1),torch.tensor([len(x['pre'])+len(v)for x in xs for v in x['tail']]))
   return end(inp,mask,cache,[x for x in xs for _ in range(2)])
  result=model.model(input_ids=inp,attention_mask=mask,position_ids=coords(mask)[:,-w:].contiguous(),past_key_values=cache,use_cache=True,return_dict=True)
  assert cache.get_seq_length()==mask.size(1) and result.past_key_values is cache
  del result
def direct(x):
 ids=torch.tensor([x['pre']+t for t in x['tail']],dtype=torch.long)
 assert 'gap'not in x
 return end(ids,torch.ones_like(ids),None,[x,x])[0]
def raw(p,a):
 dest=R/p;dest.parent.mkdir(exist_ok=True)
 assert a.dtype==np.float32 and a.shape==(2,128256)and np.isfinite(a).all()
 if dest.exists():
  assert np.array_equal(a,np.load(dest,allow_pickle=False))
 else:
  f=R/'work'/(dest.name+'.'+str(os.getpid()))
  with f.open('xb')as buf:
   np.save(buf,a,allow_pickle=False);buf.flush();os.fsync(buf.fileno())
  f.replace(dest)
 return sha(dest)
def witness(s,uid,x,obs):
 full=direct(x)
 disk=raw('checks/'+s+'-direct.npy',full)
 w=dict(uid=uid,full=disk,delta=float(np.max(np.abs(obs-full))),delta_L=max(abs(pair(obs,definition['codes'])[k]['L']-pair(full,definition['codes'])[k]['L'])for k in ['pass_q','fail_q']),
        top_equal=bool(np.array_equal(obs.argmax(-1),full.argmax(-1))))
 w['ok']=w['top_equal']and w['delta']<=spec['witness_max_logit_diff']and w['delta_L']<=spec['witness_max_L_diff']
 save('checks/'+s+'-witness.json',w)
 assert w['ok'],'technical witness'

def measure(s):
 x=read('inputs/'+s+'.json');pin=read('checks/'+s+'-binding.json')
 assert sha(R/f'inputs/{s}.json')==pin['layout']and sha(R/'inputs/definition.json')==pin['definition']
 groups=read('inputs/groups.json')
 assert sha(R/'inputs/groups.json')==pin['groups']
 units=list(batches(groups,x,spec['questions_per_batch']));dir0=R/'raw'/s;dir0.mkdir(exist_ok=True)
 n=0;tokenwork=0;compute=time.monotonic()
 sizes=[steps(split([x[q]for q in u])) for u in units]
 assert [list(t)for t in sizes]==spec['batch_shapes']
 receipts={};total=sum(b for a,b in sizes)
 for i,u in enumerate(units):
  k=f'raw/{s}/batch-{i:03d}.json';r=R/k
  if r.exists():
   g=read(k)
   assert g['uids']==u and all(sha(dir0/(uid+'.npy'))==g['rows'][uid]for uid in u)
   for a,b in pin['witness'].items():
    if b in u:assert read('checks/'+a+'-witness.json')['ok']
   n+=len(u);receipts[k]=sha(r);total-=g['padded'];continue
  assert free()>40960
  ts=now();t=time.monotonic()
  z=shared([x[q]for q in u])
  for tag,b in pin['witness'].items():
   if b in u:witness(tag,b,x[b],z[u.index(b)])
  files={uid:raw(dir0/(uid+'.npy'),z[j])for j,uid in enumerate(u)}
  num,pad=sizes[i];n+=len(u);tokenwork+=pad
  g=dict(start=ts,**usage(),uids=u,rows=files,elapsed=time.monotonic()-t,stage=s,tokens=num,padded=pad,layout=pin['layout'],hostfile=name+'.json')
  receipts[k]=save(k,g)
  speed=tokenwork/(time.monotonic()-compute)
  progress('reading-'+s,items=n,of=len(x),primary_positions=2*n,batch=i+1,batches=len(units),eta_to_seal_sec=round((total-tokenwork)/speed),tokens_per_sec=speed)
 assert n==len(x)
 att={t:sha(R/f'checks/{t}-witness.json')for t in pin['witness']}
 seal=dict(files=receipts,uid_count=n,directions=2*n,layout=pin['layout'],witness=att,protocol=receipt['protocol'])
 sig=save('checks/'+s+'-seal.json',seal)
 progress('sealed-'+s,sha256=sig)
 return True
try:
 progress('loading')
 model=transformers.AutoModelForCausalLM.from_pretrained(model_name,local_files_only=True,trust_remote_code=False,use_safetensors=True,torch_dtype=torch.float32,attn_implementation='sdpa',low_cpu_mem_usage=True).eval().requires_grad_(False)
 assert all(p.device.type=='cpu'and p.dtype==torch.float32 and not p.requires_grad for p in model.parameters())
 assert torch.get_num_threads()==len(cores)
 progress('ready')
 finished=''
 with torch.inference_mode():
  for s in stages:
   ok=measure(s)
   finished+=s
   if not ok:break
 assert not torch.cuda.is_initialized()
 progress('sealed-'+mode,finished=finished)
 save('checks/'+mode+'-end.json',dict(finished=finished,runtime=receipt,resources=usage(),seals={k:sha(R/f'checks/{k}-seal.json')for k in finished}))
except Exception as ex:
 progress('technical-incomplete',why=type(ex).__name__)
 raise
