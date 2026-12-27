"""Inspect the vendor safetensors, then load native BF16 weights once. No call to forward or generate."""
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[1];modelpath=root/'assets/qwen'
from safetensors import safe_open
from transformers import AutoConfig,AutoModelForCausalLM
from accelerate import init_empty_weights
import torch
meta=json.loads((root/'evidence/qwen-acquisition.json').read_bytes())
cfg=AutoConfig.from_pretrained(modelpath,local_files_only=True,trust_remote_code=False)
with init_empty_weights(): empty=AutoModelForCausalLM.from_config(cfg,trust_remote_code=False,torch_dtype=torch.bfloat16,attn_implementation='sdpa')
shape={k:list(v.shape) for k,v in empty.state_dict().items()}; del empty
idx=json.loads((modelpath/'model.safetensors.index.json').read_bytes())
count=0;total=0;seen=set()
for name in sorted(set(idx['weight_map'].values())):
    with safe_open(modelpath/name,'pt',device='cpu') as f:
        for key in f.keys():
            arr=f.get_slice(key)
            assert key not in seen and idx['weight_map'][key]==name and arr.get_shape()==shape[key] and arr.get_dtype()=='BF16'
            seen.add(key);count+=1
            import math
            total+=2*math.prod(arr.get_shape())
assert seen==set(shape) and total==idx['metadata']['total_size']
e=root/'evidence';(e/'shard-check.json').write_text(json.dumps(dict(verified=True,tensors=count,data_bytes=total,all_BF16=True,all_shapes_and_index_entries_matched=True,shards=8,revision=meta['revision']),indent=2)+'\n')
def query(flags):return subprocess.check_output(['nvidia-smi',flags,'--format=csv,noheader,nounits'],text=True).strip().splitlines()
devs=query('--query-gpu=index,uuid,name,memory.free,memory.total');procs=query('--query-compute-apps=gpu_uuid,pid')
uuid=os.environ.get('CUDA_VISIBLE_DEVICES'); rows=[v.split(', ') for v in devs];r=next(v for v in rows if v[1]==uuid)
assert 'A800' in r[2] and int(r[3])>=38500 and all(not row.startswith(uuid) for row in procs)
start=time.time()
# Guard against unintended model calls even if future loader internals change.
def noforward(*args,**kwargs):raise RuntimeError('zero-forward asset phase')
hook=torch.nn.modules.module.register_module_forward_pre_hook(noforward)
from threading import Thread,Event
stop=Event()
def watch():
    while not stop.wait(2):
        live=query('--query-compute-apps=gpu_uuid,pid')
        if any(x.startswith(uuid+', ') and int(x.split(', ')[1])!=os.getpid() for x in live):
            (e/'occupancy-error.json').write_text(json.dumps(dict(uuid=uuid,reason='shared GPU arrived during load',elapsed=time.time()-start)))
            os._exit(73)
Thread(target=watch,daemon=True).start()
torch.cuda.init()
assert torch.cuda.device_count()==1 and torch.cuda.is_bf16_supported()
torch.cuda.set_device(0)
torch.cuda.reset_peak_memory_stats(0)
m=AutoModelForCausalLM.from_pretrained(modelpath,local_files_only=True,trust_remote_code=False,use_safetensors=True,torch_dtype=torch.bfloat16,device_map={'':'cuda:0'},attn_implementation='sdpa').eval()
torch.cuda.synchronize()
assert sum(p.numel() for p in m.parameters())==total//2 and all(p.device.type=='cuda' and p.dtype==torch.bfloat16 for p in m.parameters())
measured=dict(uuid=uuid,seconds=time.time()-start,wall_start=start,allocated_bytes=torch.cuda.max_memory_allocated(),reserved_bytes=torch.cuda.max_memory_reserved(),model=m.__class__.__name__,parameters=total//2,gpu_free_and_total_bytes_after=torch.cuda.mem_get_info(),gpu_inventory_before=devs,compute_uuids_before=procs,model_forward_calls=0,scope='native full unquantized weight residency, no logits/KV/decoding allocation measured')
del m
torch.cuda.empty_cache();stop.set();hook.remove();measured['elapsed_through_release']=time.time()-start
(e/'gpu-residency.json').write_text(json.dumps(measured,indent=2)+'\n')
