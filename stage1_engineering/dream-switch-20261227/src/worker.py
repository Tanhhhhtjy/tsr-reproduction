"""One FP32 CPU pass, no gradients, sampling, answer keys, control queries, or custom repository code."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import fcntl
env()
t0=time.monotonic();cpu0=time.process_time()
assert not (R/'raw/closed.json').exists()
lock=(R/'work/infer.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
os.nice(19)
doc=current()
fr=sha(R/'protocol.json')
# No decoding and no quality flags read here. Verify sealed hashes, load just physical positions.
assert sys.argv[1:]==['masked'] and not (R/'SHA256SUMS').exists()
assert inventory()==read('checks/assets.json')['data']
layouts=read('checks/verified-layouts.json');jobs=read('inputs/jobs.json');batches=read('inputs/batches.json')
def perf():
 d=Path('/proc/stat').read_text().splitlines()[1:]
 return {int(row.split()[0][3:]):list(map(int,row.split()[1:9]))for row in d if row.startswith('cpu')}
def pool(n):
 valid=os.sched_getaffinity(0)
 before=perf();time.sleep(1);after=perf();weights=[]
 for node in sorted(Path('/sys/devices/system/node').glob('node[0-9]*/cpulist')):
  avail=set()
  for span in node.read_text().strip().split(','):
   d=span.split('-');avail|=set(range(int(d[0]),int(d[-1])+1))
  v=[]
  for i in avail&valid:
   sib=[int(x) for x in Path(f'/sys/devices/system/cpu/cpu{i}/topology/thread_siblings_list').read_text().strip().split(',')]
   if i==min(sib):
    v.append((sum(1-sum(after[j][k]-before[j][k]for k in (3,4))/max(1,sum(after[j])-sum(before[j])) for j in sib),i))
  h=sorted(v)[:n]
  if len(h)==n:weights.append((sum(a for a,b in h),[b for a,b in h]))
 return min(weights)[1]
def free():
 return int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])//1024
def metrics():
 return dict(pid=os.getpid(),wall=time.monotonic()-t0,cpu=time.process_time()-cpu0,peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,available=free(),load=list(os.getloadavg()),utc=now())
def stamp(phase,**info):
 row={**metrics(),**info,'stage':phase,'sha256':fr,'new_tokens':0,'gpu':0,'api':0,'fits':0}
 save('progress.json',row,True)
 with (R/'logs'/'run.jsonl').open('ab') as of:of.write(encode(row)+b'\n')
 print(phase,round(row['wall'],2),row.get('model'),row.get('completed'),row.get('eta'),flush=True)
stamp('preflight')
nt=doc['cores']
cpus=pool(nt)
os.sched_setaffinity(0,cpus)
assert nt<=8 and os.nice(0)==19 and len(os.sched_getaffinity(0))==nt and free()>81920
os.environ.update(MKL_NUM_THREADS=str(nt),OMP_NUM_THREADS=str(nt),MKL_DYNAMIC='FALSE',OPENBLAS_NUM_THREADS='1',KMP_BLOCKTIME='0',NUMEXPR_NUM_THREADS='1',OMP_WAIT_POLICY='PASSIVE')
import numpy as np,torch,transformers
from trie import build
torch.set_num_threads(nt);torch.set_num_interop_threads(1);torch.manual_seed(42)
torch.set_grad_enabled(False);torch.use_deterministic_algorithms(True)
assert not torch.cuda.is_initialized()
start=now();ledger=dict(threads=nt,cores=cpus,priority=os.nice(0),protocol=fr,start=start,engine='torch.FP32.CPU.sdpa',all_bindings=sha(R/'checks/assets.json'),run=str(R),command='../judge-stage1-20261119/rebuild/env/bin/python -IBu src/worker.py masked')
save('logs/receipt-%d.json'%os.getpid(),ledger)
def save_np(name,arr):
 p=R/name
 if p.exists():assert np.array_equal(np.load(p,allow_pickle=False).view(np.uint32),arr.view(np.uint32))
 else:
  tmp=(R/'work'/p.name).with_suffix('.part')
  with tmp.open('wb')as f:np.save(f,arr,allow_pickle=False);f.flush();os.fsync(f.fileno())
  assert not p.exists()
  tmp.replace(p)
 return sha(p)
def inference(model,ids,want,position=None,mask=None):
 kwargs={}
 if mask is not None:
  assert mask.shape==(len(ids),len(ids))
  kwargs['attention_mask']=torch.where(torch.from_numpy(mask),torch.tensor(0.,dtype=torch.float32),torch.tensor(torch.finfo(torch.float32).min))[None,None].contiguous()
  kwargs['position_ids']=torch.tensor([position],dtype=torch.long)
 y=model.model(input_ids=torch.tensor([ids],dtype=torch.long),use_cache=False,return_dict=True,**kwargs).last_hidden_state
 b=model.lm_head(y[0,want,:].contiguous())
 assert b.shape==(len(want),128256) and b.isfinite().all() and b.dtype==torch.float32
 return b.numpy()
def block(model,name,idx,sample):
 keys=batches[idx];x,p,m,z=build(keys,jobs)
 assert len(x)==layouts['stack'][idx]
 b=inference(model,x,z,p,m);witness=None
 if idx==sample['batch']:
  steps=sample['steps']
  point=[len(jobs[t])-1 for t in steps];seq=jobs[steps[-1]]
  ref=inference(model,seq,point)
  actual=b[[keys.index(t)for t in steps]]
  cmp=np.abs(ref-actual)
  ok=bool((ref.argmax(-1)==actual.argmax(-1)).all() and cmp.max()<=doc['tol'])
  witness=dict(path=steps,positions=point,flat=len(seq),max_diff=cmp.max(-1).tolist(),same_top=(ref.argmax(-1)==actual.argmax(-1)).tolist(),
              original=save_np(f'raw/{name}-check.npy',ref),passes=ok)
  assert ok,witness
 rec=dict(keys=keys,model=name,block=idx,layout_hash=digest(encode([x,p,z])+m.tobytes()),cells=len(x),
          shape=list(b.shape),vocab=save_np(f'raw/{name}-{idx}.npy',b),protocol=fr,witness=witness)
 return save(f'raw/{name}-{idx}.json',rec)
def run(name,sample):
 done={};total=0
 for i in range(len(batches)):
  p=R/f'raw/{name}-{i}.json'
  if p.exists():
   rec=read(p);assert rec['protocol']==fr and rec['keys']==batches[i] and rec['vocab']==sha(p.with_suffix('.npy'))
   done[p.name]=sha(p)
 stamp('loading',model=name,completed=len(store)+len(done))
 if len(done)==len(batches):return done
 assert free()>81920
 model=transformers.AutoModelForCausalLM.from_pretrained(M/name,local_files_only=True,trust_remote_code=False,use_safetensors=True,torch_dtype=torch.float32,low_cpu_mem_usage=True,attn_implementation='sdpa').eval().requires_grad_(False)
 assert not torch.cuda.is_initialized() and all(not p.is_cuda and p.dtype==torch.float32 and not p.requires_grad for p in model.parameters())
 stamp('ready',model=name,completed=len(store)+len(done))
 with torch.inference_mode():
  for idx in [sample['batch']]+[j for j in range(8)if j!=sample['batch']]:
   nm=f'{name}-{idx}.json'
   if nm in done:continue
   assert free()>40960 and not torch.cuda.is_initialized()
   s=time.monotonic()
   done[nm]=block(model,name,idx,sample)
   timings.append(time.monotonic()-s)
   n=len(store)+len(done);eta=(24-n)*sum(timings)/len(timings)
   stamp('written',model=name,block=idx,completed=n,total=24,elapsed=timings[-1],eta=round(eta))
 del model
 return done
timings=[];store={}
for i,name in enumerate(doc['names']):
 with torch.inference_mode():store.update(run(name,layouts['checks'][i]))
 import gc
 gc.collect()
assert len(store)==24 and not torch.cuda.is_initialized()
assert inventory()==read('checks/assets.json')['data']
raw={k.name:sha(k)for k in sorted((R/'raw').glob('*')) if k.is_file()}
assert len(raw)==51
save('raw/closed.json',dict(protocol=fr,keys=raw,utc=now(),flat=sum(x['ordinary']for x in [layouts]),rows=1152,blocks=store))
stamp('sealed',completed=24,eta=0)
save('resource-ledger.json',{**metrics(),**ledger,'gpu_seconds':0,'external_api':0,'training':0,'decode':0,'cells_shared':3*layouts['edges'],'cells_flat':layouts['ordinary'],'sealed':sha(R/'raw/closed.json'),'t':timings})
