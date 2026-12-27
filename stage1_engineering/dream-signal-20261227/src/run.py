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
assert mode=='signal'
stages='FN'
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
def batches(items):
 batch=[];tokenbudget=spec['batch_tokens']
 for u in sorted(items,key=lambda u:(len(items[u]['pre']),u)):
  if (len(batch)>=spec['batch_size']or (len(batch)+1)*len(items[u]['pre'])>tokenbudget)and batch:
   yield batch;batch=[]
  batch.append(u)
 if batch:yield batch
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
 w=max(len(x['pre'])for x in xs)
 inp=torch.zeros((len(xs),w),dtype=torch.long)
 mask=torch.zeros_like(inp)
 for j,k in enumerate(xs):
  u=k['pre'];inp[j,-len(u):]=torch.tensor(u);mask[j,-len(u):]=1
 tail=torch.tensor([v for k in xs for v in k['tail']],dtype=torch.long)
 cache=DynamicCache()
 result=model.model(input_ids=inp,attention_mask=mask,position_ids=positions(mask,xs),past_key_values=cache,use_cache=True,return_dict=True)
 assert cache.get_seq_length()==w and result.past_key_values is cache
 del result
 cache.batch_repeat_interleave(2)
 fullmask=torch.cat([mask.repeat_interleave(2,dim=0),torch.ones_like(tail)],dim=1)
 assert torch.equal(fullmask.sum(-1),torch.tensor([len(x['pre'])+len(v)for x in xs for v in x['tail']]))
 return end(tail,fullmask,cache,[x for x in xs for _ in range(2)])
def direct(x):
 ids=torch.tensor([x['pre']+t for t in x['tail']],dtype=torch.long)
 if 'gap' not in x:return end(ids,torch.ones_like(ids),None,[x,x])[0]
 # Compare compact representation with a full-length input masking the actual words.
 lo,hi=x['gap']
 u=read('inputs/null-check.json')
 assert u['null']==digest(canon(x))
 ref=read('inputs/F.json')[u['full']]
 assert ref['pre'][:lo]+ref['pre'][hi:]==x['pre'] and ref['tail']==x['tail']
 ids=torch.tensor([ref['pre']+t for t in ref['tail']],dtype=torch.long)
 mask=torch.ones_like(ids);mask[:,lo:hi]=0
 p=torch.arange(ids.shape[1]).expand_as(ids)
 out=model.model(input_ids=ids,attention_mask=mask,position_ids=p,use_cache=False,return_dict=True)
 return model.lm_head(out.last_hidden_state[:,-1,:].contiguous()).numpy()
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
def measure(s,rest):
 x=read('inputs/'+s+'.json');pin=read('checks/'+s+'-binding.json')
 assert sha(R/f'inputs/{s}.json')==pin['layout']and sha(R/'inputs/definition.json')==pin['definition']
 units=list(batches(x));dir0=R/'raw'/s;dir0.mkdir(exist_ok=True)
 n=0;dtot=0;tokenwork=0;compute=time.monotonic()
 steps={};total=sum(len(k['pre'])+2*len(k['tail'][0])for k in x.values())
 for i,u in enumerate(units):
  k=f'raw/{s}/batch-{i:03d}.json';r=R/k
  if r.exists():
   g=read(k)
   assert g['uids']==u and all(sha(dir0/(uid+'.npy'))==g['rows'][uid]for uid in u)
   if i==0:assert read('checks/'+s+'-witness.json')['ok']
   n+=len(u);steps[k]=sha(r);total-=g['tokens'];continue
  assert free()>40960
  ts=now();t=time.monotonic();z=shared([x[q]for q in u])
  if i==0:witness(s,u[0],x[u[0]],z[0])
  files={uid:raw(dir0/(uid+'.npy'),z[j])for j,uid in enumerate(u)}
  num=sum(len(x[v]['pre'])+2*len(x[v]['tail'][0])for v in u)
  n+=len(u);tokenwork+=num
  g=dict(start=ts,**usage(),uids=u,rows=files,elapsed=time.monotonic()-t,stage=s,tokens=num,padded=len(u)*(max(len(x[v]['pre'])for v in u)+2*len(x[u[0]]['tail'][0])),layout=pin['layout'],hostfile=name+'.json')
  steps[k]=save(k,g)
  speed=tokenwork/(time.monotonic()-compute)
  progress('reading-'+s,items=n,of=len(x),primary_positions=2*n,batch=i+1,batches=len(units),eta_to_seal_sec=round((total-tokenwork+rest)/speed),tokens_per_sec=speed)
 assert n==len(x)
 seal=dict(files=steps,uid_count=n,directions=2*n,layout=pin['layout'],witness=sha(R/f'checks/{s}-witness.json'),protocol=receipt['protocol'])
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
   ok=measure(s,read('checks/N-binding.json')['tokens'] if s=='F' else 0)
   finished+=s
   if not ok:break
 assert not torch.cuda.is_initialized()
 progress('sealed-'+mode,finished=finished)
 save('checks/'+mode+'-end.json',dict(finished=finished,runtime=receipt,resources=usage(),seals={k:sha(R/f'checks/{k}-seal.json')for k in finished}))
except Exception as ex:
 progress('technical-incomplete',why=type(ex).__name__)
 raise
