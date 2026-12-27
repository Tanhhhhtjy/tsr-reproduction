"""Recheck the specified physical GPU before a seeded kernel in the reused environment."""
import json
import os
import platform
import subprocess
from importlib.metadata import version
cmd=['nvidia-smi','--query-gpu=index,uuid,memory.used,utilization.gpu','--format=csv,noheader,nounits']
s=subprocess.check_output(cmd,text=True)
idx,uuid,used,util=next(x.split(', ') for x in s.splitlines() if x.startswith('4, '))
if int(used)>64 or int(util)!=0:
    raise SystemExit('GPU 4 busy, skip witness')
os.environ['CUDA_VISIBLE_DEVICES']=uuid
import torch
print('node',platform.node(),'python',platform.python_version(),'GPU physical',idx,'used',used,'util',util,'torch',torch.__version__,'cuda',torch.version.cuda)
print(json.dumps({p:version(p) for p in ('transformers','tokenizers','openai','httpx','socksio')}))
print('driver',subprocess.check_output(['nvidia-smi','-i',idx,'--query-gpu=driver_version','--format=csv,noheader'],text=True).strip())
def kernel():
    g=torch.Generator(device='cuda').manual_seed(42)
    x=torch.randn(8,8,device='cuda',generator=g)
    return (x@x).cpu()
a=kernel();b=kernel()
if not torch.equal(a,b) or not bool(a.isfinite().all()): raise RuntimeError('kernel mismatch')
print('WITNESS',tuple(a.shape),torch.cuda.get_device_name(),float(a.sum()),'repeat_exact',torch.equal(a,b))
