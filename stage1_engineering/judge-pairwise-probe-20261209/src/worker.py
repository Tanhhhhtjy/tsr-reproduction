from paths import *
from pairprobe import BASE,CAP,tid_hash,digest
import signal,ctypes,fcntl
from isolate import restrict
def main(stage):
    import numpy as np
    uid=os.environ['CUDA_VISIBLE_DEVICES'];parent=int(os.environ['LEASE_PID'])
    assert ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==parent and uid.startswith('GPU-')
    seal=pin(); tasks=rows(stage)
    local=RUN/'work'/uid
    restrict(['/usr','/bin','/lib','/lib64','/etc','/sys','/dev','/proc','/opt','/tmp',sys.prefix,os.path.realpath(sys.executable),PY.parents[1],BASE,SRC,RUN/'inputs',RUN/'raw'/stage,local])
    try:(OUT/'private/labels.json').read_bytes()
    except PermissionError:pass
    else:raise RuntimeError('label isolation failure')
    import torch
    from transformers import AutoModelForCausalLM
    from transformers.cache_utils import DynamicCache
    from safetensors.torch import save_file
    torch.set_num_threads(1);torch.manual_seed(20261130);torch.use_deterministic_algorithms(True);torch.set_grad_enabled(False)
    m=AutoModelForCausalLM.from_pretrained(BASE,torch_dtype=torch.bfloat16,device_map={'':'cuda:0'},attn_implementation='sdpa',local_files_only=True,trust_remote_code=False,use_safetensors=True).eval().requires_grad_(False)
    assert not getattr(m,'peft_config',None)
    with torch.inference_mode():
        for r in sorted(tasks,key=key):
            k=key(r);folder=RUN/'raw'/stage/k;folder.mkdir(exist_ok=True);rc=folder/'receipt.json'
            if rc.exists():continue
            with (folder/'write.lock').open('a') as lock:
                try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:continue
                if rc.exists():continue
                t=time.monotonic()
                with np.load(RUN/'inputs'/(k+'.npz'),allow_pickle=False) as z: ids=z['ids'];mask=z['mask']
                n=len(ids)
                assert n==r['physical'] and n+CAP<=4096 and tid_hash(ids)==r['ids_i32le_sha'] and digest(mask.tobytes())==r['mask_u8_sha']
                pos=torch.arange(n+CAP,device='cuda');att=torch.tensor([mask.tolist()+[1]*CAP],device='cuda')
                cur=torch.tensor(ids.astype('int64'),device='cuda')[None,:];kv=DynamicCache();toks=[];raw=[]
                for j in range(CAP):
                    cp=pos[:n] if j==0 else pos[n+j-1:n+j]
                    o=m(input_ids=cur,attention_mask=att[:,:n+j],position_ids=cp[None,:],cache_position=cp,past_key_values=kv,use_cache=True,num_logits_to_keep=1)
                    kv=o.past_key_values;row=o.logits[0,-1].detach();cur=row.argmax().reshape(1,1)
                    toks.append(int(cur.item()));raw.append(row)
                    if toks[-1] in (151643,151645):break
                tensor=torch.stack(raw).cpu().contiguous()
                assert tensor.shape==(len(toks),152064) and torch.isfinite(tensor).all() and tensor.argmax(1).tolist()==toks
                log=folder/'logits.safetensors';tmp=folder/'logits.partial';save_file({'logits':tensor},str(tmp));tmp.replace(log)
                save(rc,dict(protocol=seal,key=k,layout=r,model='raw-Qwen2.5-14B-Instruct',uuid=uid,lease=os.environ['RUN_LEASE'],output_ids=toks,stop='EOS' if toks[-1] in (151643,151645) else 'CAP',raw_sha256=sha(log),dtype=str(tensor.dtype),seconds=time.monotonic()-t,peak_reserved=torch.cuda.max_memory_reserved(),utc=utc()))
if __name__=='__main__':main(sys.argv[1])
