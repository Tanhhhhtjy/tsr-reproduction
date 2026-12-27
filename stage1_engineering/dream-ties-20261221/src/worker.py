import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from policy import *
assert __name__=='__main__' and sys.argv[1]=='read'
uid=os.environ['CUDA_VISIBLE_DEVICES']
assert uid.startswith('GPU-') and ',' not in uid
lease=os.environ['RUN_LEASE']
def alive():assert int(os.environ['LEASE_PID'])==os.getppid()
def main():
 alive();doc=protocol()
 sys.path.insert(0,str(S))
 import j1,transformers,torch,numpy as np
 assert torch.cuda.device_count()==1 and 'A800' in torch.cuda.get_device_name()
 conf=local('checks/assets.json')
 assert conf['torch']==torch.__version__ and conf['transformers']==transformers.__version__
 torch.manual_seed(42);torch.use_deterministic_algorithms(True)
 m=transformers.AutoModelForCausalLM.from_pretrained(M,local_files_only=True,torch_dtype=torch.bfloat16,attn_implementation='eager',trust_remote_code=False).eval().requires_grad_(False).to('cuda:0')
 assert not m.training and not any(p.requires_grad for p in m.parameters())
 jobs=local('inputs/jobs.json');tokens=local('inputs/ids.json')
 t0=time.monotonic()
 def get(j,repeat=False):
  alive();k=j['id'];assert k in tokens
  ids=tokens[k];assert sha(canon(ids))==j['bind'] and len(ids)==j['n'] and len(ids)<4096
  name=k+('_repeat' if repeat else '')
  meta='raw/'+name+'.json';path=R/'raw'/(name+'.npy')
  if (R/meta).exists():
   rec=local(meta)
   assert rec['sha256']==hfile(path) and rec['id']==k and rec['bind']==j['bind']
   return rec
  if not path.exists():
   with torch.inference_mode():
    x=torch.tensor([ids],dtype=torch.long,device='cuda:0')
    x0=m(input_ids=x,use_cache=False).logits[0,-1]
    assert not x0.requires_grad
    assert x0.dtype in (torch.bfloat16,torch.float32)
    a=x0.float().cpu().numpy().copy()
    del x0,x
   w=R/'tmp'/(name+'.'+str(os.getpid()))
   with w.open('xb') as f:np.save(f,a,allow_pickle=False)
   w.replace(path)
  else:a=np.load(path,allow_pickle=False)
  assert a.shape==(128256,) and a.dtype==np.float32 and np.all(np.isfinite(a))
  d=doc['digits'];res=j1.read_logits(torch.from_numpy(a),d)
  rec=dict(**j,**res,row=rel(path),digit_logits=a[d].tolist(),sha256=hfile(path),repeat=repeat,lease=lease,utc=utc(),position=len(ids)-1)
  write(meta,rec);return rec
 rows=[]
 for i,j in enumerate(jobs):
  if i==32:
   assert local('checks/controls.json')['success']
  a=get(j)
  if not i:
   b=get(j,True);assert a['sha256']==b['sha256'] and a['expected']==b['expected']
  rows.append(a)
  if (i+1)%10==0 or i in (0,31,849):
   w=dict(n=i+1,total=len(jobs),elapsed=time.monotonic()-t0,phase='controls' if i<32 else 'development',reserved=torch.cuda.max_memory_reserved(),allocated=torch.cuda.max_memory_allocated())
   write('run/counter.json',w,False);print(canon(w),flush=True)
  if i==31:
   controls=witness(rows,local('inputs/control-criterion.json'))
   write('checks/controls.json',controls)
   if not controls['success']:break
 ok=local('checks/controls.json')['success']
 assert len(rows)==(850 if ok else 32)
 write(receipt('read'),dict(n=len(rows),rows=rows,control_ok=ok,valid=health(rows[32:]) if ok else None,arm='read',lease=lease,protocol=hfile(R/'protocol.json'),uuid=uid,elapsed=time.monotonic()-t0,training=False,generated=0,api=0),pretty=False)
 print('SEALED',len(rows),'no text generation',flush=True)
main()
