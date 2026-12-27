from pathlib import Path
import sys,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from generate import greedy_rows
from shared import cuda_parent_guard,EOS
from isolate import restrict
def main(job):
    cuda_parent_guard()
    plan=read(P/'plan.json'); spec=plan['jobs'][job]; step=spec['step'];keyhash=sha(P/'plan.json')
    assert keyhash=='46d7d7ef967c1eb6b4347f3f98d2aa8e191e923cd0177200e0b6ee4097d6c969'
    target=P/'receipts'/job;target.mkdir(parents=True,exist_ok=True)
    work=P/'scratch'/job; adapter=RUN/f'checkpoints/{step:04}/adapter'
    paths=['/usr','/bin','/lib','/lib64','/etc','/sys','/dev','/proc','/opt','/tmp',sys.prefix,os.path.realpath(sys.executable),ENV,BASE,S/'resume/src',P/'src',P/'plan.json',target,work,adapter]
    splits=set(s for s,k,t in spec['requests'])
    restrict(paths+[RUN/'packages'/s for s in splits])
    try:(S/'private/held-pairs.json').read_bytes()
    except PermissionError:pass
    else:raise RuntimeError('held truth visible')
    import numpy as np,torch
    from transformers import AutoModelForCausalLM
    from transformers.cache_utils import DynamicCache
    from safetensors.torch import save_file
    from peft import PeftModel
    hashes=plan['checkpoints'][str(step)]
    assert sha(adapter/'adapter_model.safetensors')==hashes['adapter'] and sha(adapter/'adapter_config.json')==hashes['config']
    torch.set_num_threads(1);torch.manual_seed(20261130);torch.use_deterministic_algorithms(True);torch.set_grad_enabled(False)
    model=AutoModelForCausalLM.from_pretrained(BASE,torch_dtype=torch.bfloat16,device_map={'':'cuda:0'},attn_implementation='sdpa',local_files_only=True,trust_remote_code=False,use_safetensors=True)
    net=PeftModel.from_pretrained(model,adapter,is_trainable=False).eval().requires_grad_(False)
    assert not any(p.requires_grad for p in net.parameters())
    banks={}
    for split in splits:
        d=RUN/'packages'/split
        assert all(sha(d/name)==v for name,v in plan['blind_packages'][split].items())
        banks[split]=({x['key']:x for x in read(d/'index.json')},np.memmap(d/'ids.bin',dtype='<i4',mode='r'),np.memmap(d/'mask.bin',dtype='u1',mode='r'))
    with torch.inference_mode():
        for i,(split,key,mode) in enumerate(spec['requests'],1):
            idx,ids,mask=banks[split];row=idx[key]; name=mode+'-'+key;f=target/(name+'.json');blob=target/(name+'.safetensors')
            binding=dict(plan=keyhash,adapter=hashes['adapter'],step=step,job=job,split=split,mode=mode,key=key,layout=row['layout'])
            if f.exists():
                prev=read(f);assert prev['binding']==binding and sha(blob)==prev['tensor_sha'];continue
            start=row['offset'];n=row['length'];x=ids[start:start+n].tolist();m=mask[start:start+n].tolist()
            assert n+10<=4096 and layout_hash(x,m)==row['layout']
            pos=torch.arange(n+10,device='cuda');att=torch.tensor([m+[1]*10],device='cuda');kv=DynamicCache()
            def forward(current,positions,attended):
                nonlocal kv
                cp=pos[positions.start:positions.stop]
                with torch.autocast('cuda',dtype=torch.bfloat16):
                    y=net(input_ids=torch.tensor([current],device='cuda'),attention_mask=att[:,:attended],position_ids=cp[None,:],past_key_values=kv,cache_position=cp,use_cache=True,num_logits_to_keep=1)
                v=y.logits[0,-1].detach();assert v.shape==(152064,) and torch.isfinite(v).all()
                kv=y.past_key_values
                return v.cpu().contiguous(),int(v.argmax())
            tokens,rows=greedy_rows(x,m,10,forward)
            tmp=blob.with_suffix('.tmp');save_file({'logits':torch.stack(rows)},str(tmp));tmp.replace(blob)
            seal(f,dict(binding=binding,output_ids=tokens,stop='EOS' if tokens[-1] in EOS else 'CAP',uuid=os.environ['CUDA_VISIBLE_DEVICES'],tensor_sha=sha(blob)))
            if i%8==0 or i==len(spec['requests']):write(work/'progress.json',dict(done=i,total=len(spec['requests']),time=utc(),job=job))
    print(job,'complete',len(spec['requests']),flush=True)
if __name__=='__main__':main(sys.argv[1])
