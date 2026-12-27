import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
"""Receive only anonymous inputs. No reference, choices, answer review or optimization."""
import fcntl,resource,traceback
from threads import free,nodes
flag=sys.argv[1]
assert flag in ('gpu','cpu') and not (R/'raw/outputs.json').exists()
lock=(R/'run/worker.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
doc=protocol()
assert read('checks/preflight.json')['ok'] and read('checks/assets.json')==check_assets()
jobs=read('inputs/jobs.json')
assert len(jobs)==256
runstart=now();start=time.monotonic()
def wall():return time.monotonic()-start
def mem():return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2)
def stat(stage,**kw):
 z=dict(stage=stage,utc=now(),wall_s=wall(),rss_MiB=mem(),**kw)
 if flag=='cpu':progress(stage,wall_s=z['wall_s'],rss_MiB=mem(),engine=flag,pid=os.getpid(),**kw)
 print(json.dumps(z),flush=True)
def row(uid,seq,stop):
 k=jobs[uid]
 assert seq and len(seq)<=k['cap']
 v=seq[:-1] if seq[-1]==128001 else seq
 assert all(0<=i<128256 and i!=128001 for i in v)
 val=tok.decode(v,skip_special_tokens=False,clean_up_tokenization_spaces=False)
 return dict(uid=uid,gen=seq,finish=stop,text=val,hash=digest(val),cap=k['cap'])
if flag=='gpu':
 identity=os.environ['CUDA_VISIBLE_DEVICES']
 assert identity.startswith('GPU-') and ',' not in identity and int(os.environ['LEASE_PID'])==os.getppid()
 import torch,pynvml,vllm
 from vllm.platforms import cuda as vc
 pynvml.nvmlInit()
 try:
  handle=pynvml.nvmlDeviceGetHandleByUUID(identity)
  assert pynvml.nvmlDeviceGetUUID(handle)==identity
  physical=pynvml.nvmlDeviceGetIndex(handle)
 finally:pynvml.nvmlShutdown()
 def phys(i=0):
  assert int(i)==0
  return physical
 vc.device_id_to_physical_device_id=phys
 assert torch.cuda.device_count()==1 and 'A800' in torch.cuda.get_device_name(0)
 assert vllm.__version__=='0.6.4.post1'
 torch.manual_seed(42);torch.set_grad_enabled(False)
 tok=loadtok()
 engine=vllm.LLM(model=str(M),tensor_parallel_size=1,trust_remote_code=False,**doc['engine'])
 uid=sorted(jobs)
 params=[vllm.SamplingParams(temperature=0.,top_p=1.,max_tokens=jobs[k]['cap'],seed=42,skip_special_tokens=False) for k in uid]
 stat('gpu-loaded',uuid=identity)
 outs=engine.generate([{'prompt_token_ids':jobs[k]['ids']} for k in uid],params,use_tqdm=True)
 rows=[]
 for k,v in zip(uid,outs):
  assert v.finished and list(v.prompt_token_ids)==jobs[k]['ids'] and len(v.outputs)==1
  y=v.outputs[0]
  assert y.finish_reason in ('stop','length')
  rows.append(row(k,list(y.token_ids),y.finish_reason))
 assert len(rows)==len(outs)==256 and int(os.environ['LEASE_PID'])==os.getppid()
 meta=dict(uuid=identity,lease=os.environ['RUN_LEASE'],runtime='vllm '+vllm.__version__)
else:
 assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
 os.nice(15)
 env();cores=nodes(doc['cpu_cores']);os.sched_setaffinity(0,cores)
 assert free()>90000 and len(cores)<=18
 os.environ.update(MKL_NUM_THREADS=str(len(cores)),OMP_NUM_THREADS=str(len(cores)),OPENBLAS_NUM_THREADS='1',OMP_WAIT_POLICY='PASSIVE')
 stat('CPU_LOAD',cores=cores,eta_s=1800)
 import torch,transformers
 from transformers.cache_utils import DynamicCache
 torch.set_num_threads(len(cores));torch.set_num_interop_threads(1)
 torch.use_deterministic_algorithms(True)
 torch.manual_seed(42);torch.set_grad_enabled(False)
 tok=loadtok()
 assert tok.eos_token_id==128001 and not torch.cuda.is_initialized()
 model=transformers.AutoModelForCausalLM.from_pretrained(M,local_files_only=True,trust_remote_code=False,use_safetensors=True,torch_dtype=torch.float32,low_cpu_mem_usage=True,attn_implementation='sdpa').eval().requires_grad_(False)
 assert all(not t.is_cuda and not t.requires_grad and t.dtype==torch.float32 for t in model.parameters())
 stat('CPU_READY',cores=cores,nice=os.nice(0))
 seqs={k:r['ids']for k,r in jobs.items()}
 def lp(v):return len(os.path.commonprefix([seqs[k]for k in v]))
 batches=[]
 for cap in (64,128):
  keys=sorted((k for k in jobs if jobs[k]['cap']==cap),key=lambda k:(seqs[k],k))
  assert len(keys)==128
  for i in range(0,128,64):batches.append(keys[i:i+64])
 rows=[];receipts={};checked=[]
 def infer(ids,mask,cache=None,last=True):
  pos=(mask.cumsum(-1)-1).clamp(min=0)[:,-ids.size(1):].contiguous()
  state=model.model(input_ids=ids,attention_mask=mask,position_ids=pos,past_key_values=cache,use_cache=cache is not None,return_dict=True).last_hidden_state
  if not last:return
  logits=model.lm_head(state[:,-1].contiguous())
  assert logits.isfinite().all() and logits.shape[1]==128256 and logits.dtype==torch.float32
  return logits
 with torch.inference_mode():
  for batchindex,keys in enumerate(batches):
   part='raw/part-%d.json'%batchindex
   if (R/part).exists():
    oldb=read(part)
    assert [r['uid']for r in oldb['rows']]==keys and oldb['protocol']==doc['decision']
    rows.extend(oldb['rows']);receipts[part]=sha(R/part);continue
   assert free()>50000
   start_b=wall();b=len(keys);cap=jobs[keys[0]]['cap']
   prefix=lp(keys);w=max(len(seqs[k])for k in keys)
   stat('CPU_PREFILL',batch=batchindex+1,prefix=prefix,width=w,sealed=len(rows),n=256,cap=cap)
   cache=DynamicCache()
   ids=torch.tensor([seqs[keys[0]][:prefix]],dtype=torch.long)
   infer(ids,torch.ones_like(ids),cache,False)
   cache.batch_repeat_interleave(b)
   tail=torch.zeros((b,w-prefix),dtype=torch.long);mask=torch.zeros((b,w),dtype=torch.long);mask[:,:prefix]=1
   for j,k in enumerate(keys):
    u=seqs[k][prefix:];assert len(u)>0
    tail[j,-len(u):]=torch.tensor(u);mask[j,-len(u):]=1
    assert int(mask[j].sum())==len(seqs[k])
   logits=infer(tail,mask,cache)
   index=min(range(b),key=lambda j:len(seqs[keys[j]]))
   ref=torch.tensor([seqs[keys[index]]],dtype=torch.long)
   full=infer(ref,torch.ones_like(ref))
   diff=float((logits[index]-full[0]).abs().max())
   witness=dict(diff=diff,argmax_equal=int(logits[index].argmax())==int(full[0].argmax()),index=index,pad=w-len(seqs[keys[index]]))
   assert diff<=doc['witness_tol'] and witness['argmax_equal'],witness
   stat('CPU_DECODE',batch=batchindex+1,step=0,witness=witness,sealed=len(rows),time_batch=wall()-start_b)
   active=list(range(b));seq=[[] for _ in keys]
   multi=[0]*b
   for step in range(cap):
    pick=logits.argmax(-1)
    tied=(logits==logits.amax(-1,keepdim=True)).sum(-1)>1
    next_active=[];pos=[]
    for jj,j in enumerate(active):
     t=int(pick[jj])
     multi[j]+=int(tied[jj]);seq[j].append(t)
     if t!=128001 and step+1<cap:next_active.append(j);pos.append(jj)
    if not next_active:break
    if len(next_active)<len(active):
     ix=torch.tensor(pos,dtype=torch.long)
     cache.batch_select_indices(ix)
     pick=pick[ix];mask=mask[ix]
    active=next_active
    mask=torch.cat([mask,torch.ones((len(active),1),dtype=torch.long)],dim=1)
    logits=infer(pick[:,None].contiguous(),mask,cache)
    if (step+1)%10==0:stat('CPU_DECODE',batch=batchindex+1,step=step+1,active=len(active),sealed=len(rows),time_batch=wall()-start_b)
   result=[row(k,x,'stop' if x[-1]==128001 else 'length')for k,x in zip(keys,seq)]
   info=dict(rows=result,witness=witness,prefix=prefix,width=w,cap=cap,multi=multi,sec=wall()-start_b,protocol=doc['decision'])
   receipts[part]=save(part,info)
   rows.extend(result);del cache,logits
   stat('CPU_BATCH_SEALED',batch=batchindex+1,sealed=len(rows),n=256,eta_s=round(wall()*(256-len(rows))/len(rows)))
 assert not torch.cuda.is_initialized()
 meta=dict(uuid=None,lease=None,cores=cores,nice=os.nice(0),receipts=receipts,runtime='CPU FP32 SDPA',training=0)
assert len(rows)==256 and set(k['uid'] for k in rows)==set(jobs)
out=dict(start=runstart,elapsed=wall(),cpu_s=time.process_time(),peak_mib=mem(),end=now(),n=len(rows),arm='split',protocol=sha(R/'protocol.json'),jobs=sha(R/'inputs/jobs.json'),rows=rows,pid=os.getpid(),**meta)
save('raw/outputs.json',out)
stat('WRITTEN',n=len(rows))
