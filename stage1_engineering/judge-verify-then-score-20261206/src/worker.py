"""Greedy native Qwen inference. The worker can read only blind layouts and base weights."""
from pathlib import Path
import sys,time,fcntl
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from shared import cuda_parent_guard
from isolate import restrict
from generate import greedy_rows
def main():
    cuda_parent_guard()
    pin=package_pin();p=read(P/'protocol-draft.json');assert p['generation']['cap']==CAP
    uid=os.environ['CUDA_VISIBLE_DEVICES'];work=P/'scratch'/uid
    allowed=['/usr','/lib','/lib64','/bin','/proc','/sys','/dev','/etc','/opt','/tmp',sys.prefix,os.path.realpath(sys.executable),ENV,BASE,SRC,P/'src',P/'inputs',P/'raw',work]
    restrict(allowed)
    try:(P/'truth.json').read_bytes()
    except PermissionError:pass
    else:raise RuntimeError('truth accessible')
    import numpy as np,torch
    from transformers import AutoModelForCausalLM
    from transformers.cache_utils import DynamicCache
    from safetensors.torch import save_file
    torch.set_num_threads(1);torch.manual_seed(20261130);torch.use_deterministic_algorithms(True);torch.set_grad_enabled(False)
    model=AutoModelForCausalLM.from_pretrained(BASE,torch_dtype=torch.bfloat16,device_map={'':'cuda:0'},attn_implementation='sdpa',local_files_only=True,trust_remote_code=False,use_safetensors=True).eval().requires_grad_(False)
    assert not any(w.requires_grad for w in model.parameters()) and not getattr(model,'peft_config',None)
    d=P/'inputs';assert all(sha(d/k)==h for k,h in p['new_package'].items())
    ids=np.memmap(d/'ids.bin',dtype='<i4',mode='r');mask=np.memmap(d/'mask.bin',dtype='u1',mode='r')
    rows=sorted(read(d/'index.json'),key=lambda r:digest(r['key']))
    with torch.inference_mode():
        for row in rows:
            key=row['key'];folder=P/'raw'/key;folder.mkdir(exist_ok=True);rc=folder/'receipt.json';logits=folder/'logits.safetensors'
            if rc.exists():continue
            with (folder/'write.lock').open('a') as lock:
                try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:continue
                if rc.exists():continue
                t=time.monotonic();n=row['length'];i=row['offset'];x=ids[i:i+n].tolist();m=mask[i:i+n].tolist()
                assert layout_hash(x,m)==row['layout'] and n+CAP<=4096
                pos=torch.arange(n+CAP,device='cuda');att=torch.tensor([m+[1]*CAP],device='cuda');cache=DynamicCache()
                def forward(current,positions,length):
                    nonlocal cache
                    cp=pos[positions.start:positions.stop]
                    y=model(input_ids=torch.tensor([current],device='cuda'),attention_mask=att[:,:length],position_ids=cp[None,:],past_key_values=cache,cache_position=cp,use_cache=True,num_logits_to_keep=1)
                    v=y.logits[0,-1].detach()
                    assert v.shape==(152064,)
                    cache=y.past_key_values
                    return v,int(v.argmax())
                toks,raw=greedy_rows(x,m,CAP,forward)
                tensor=torch.stack(raw).cpu().contiguous()
                assert tensor.shape==(len(toks),152064) and torch.isfinite(tensor).all() and tensor.argmax(1).tolist()==toks
                tmp=folder/'logits.partial'
                save_file({'logits':tensor},str(tmp));tmp.replace(logits)
                seal(rc,dict(key=key,group=row['group'],layout=row['layout'],protocol=pin,base=p['model']['manifest'],uuid=uid,lease=os.environ['LEASE_ID'],stop='EOS' if toks[-1] in EOS else 'CAP',output_ids=toks,cap=CAP,raw_sha256=sha(logits),dtype=str(tensor.dtype),seconds=time.monotonic()-t,peak_reserved=torch.cuda.max_memory_reserved(),utc=utc()))
                del cache,raw,tensor
if __name__=='__main__':main()
