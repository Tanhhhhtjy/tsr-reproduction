"""Batch-one raw Qwen sampling. No truth file supplied; RNG scope is one direction/draw."""
import ctypes,fcntl,os,re,signal,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_util import *
def main():
    libc=ctypes.CDLL(None)
    assert libc.prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==int(os.environ['LEASE_PID'])
    u=os.environ['CUDA_VISIBLE_DEVICES'];assert u.startswith('GPU-') and ',' not in u
    pin=protocol();p=read(P/'protocol.json');d=P/'pilot';seal=read(d/'input-seal.json')
    fp=d/'inputs.json';assert hash_file(fp)==seal['inputs_sha'] and seal['protocol']==pin
    work=d/'scratch'/u
    old_src=P.parent/'judge-direct-verifiable-20261204/resume/src'
    sys.path.insert(0,str(old_src));from isolate import restrict
    allow=['/usr','/lib','/lib64','/bin','/proc','/dev','/sys','/etc','/opt','/tmp',sys.prefix,os.path.realpath(sys.executable),ENV,BASE,P/'runtime',fp,work,d/'raw',d/'working']
    abi=restrict(allow)
    try:(P/'data/new-held-sources.json').open('rb').close()
    except PermissionError:pass
    else:raise RuntimeError('unsealed worker filesystem')
    import torch,transformers
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from transformers.cache_utils import DynamicCache
    from safetensors.torch import save_file
    torch.manual_seed(20261130);torch.use_deterministic_algorithms(True);torch.set_num_threads(1);torch.set_grad_enabled(False)
    t=time.monotonic()
    model=AutoModelForCausalLM.from_pretrained(BASE,torch_dtype=torch.bfloat16,attn_implementation='sdpa',device_map={'':'cuda:0'},use_safetensors=True,local_files_only=True,trust_remote_code=False).eval().requires_grad_(False)
    tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    put(d/'working'/(u+'.json'),dict(stage='weights_loaded',utc=utc(),uuid=u,load_seconds=time.monotonic()-t,abi=abi,torch=torch.__version__,transformers=transformers.__version__))
    rows=read(fp)
    # All workers share the same bounded manifest; nonblocking locks prevent duplicate draws.
    with torch.inference_mode():
        for row in rows:
            key=row['key'];folder=d/'raw'/key;folder.mkdir(exist_ok=True)
            for jdraw,seed in enumerate(row['seeds']):
                receipt=folder/f'{jdraw}.json'
                if receipt.exists():continue
                with (folder/f'{jdraw}.lock').open('a') as lock:
                    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    except BlockingIOError:continue
                    if receipt.exists():continue
                    start=time.monotonic();rng=torch.Generator(device='cuda:0').manual_seed(seed)
                    x=torch.tensor(row['x'],device='cuda:0')[None];n=x.shape[-1]
                    positions=torch.arange(n+192,device='cuda:0')
                    mask=torch.tensor(row['m']+[1]*192,device='cuda:0')[None]
                    cache=DynamicCache();tokens=[];first=None;score_sha=None
                    for step in range(192):
                        cp=positions[:n] if step==0 else positions[n+step-1:n+step]
                        y=model(input_ids=x,attention_mask=mask[:,:n+step],position_ids=cp[None],cache_position=cp,past_key_values=cache,use_cache=True,num_logits_to_keep=1)
                        cache=y.past_key_values;v=y.logits[0,-1];assert v.shape==(152064,)
                        sampled=torch.multinomial(torch.softmax(v.float()/0.8,dim=-1),1,generator=rng)
                        tid=int(sampled.item())
                        if first is None and 15<=tid<=20 and re.search(r'Score:\s*\Z',tok.decode(tokens,skip_special_tokens=False,clean_up_tokenization_spaces=False)):
                            first=step;sf=folder/f'{jdraw}.safetensors';tmp=sf.with_name(sf.name+'.partial')
                            save_file({'logits':v.detach().cpu().contiguous()},str(tmp));tmp.replace(sf);score_sha=hash_file(sf)
                        tokens.append(tid)
                        if tid in (151643,151645):break
                        x=sampled.view(1,1)
                    put(receipt,dict(key=key,draw=jdraw,seed=seed,output_ids=tokens,stop='EOS' if tokens[-1] in (151643,151645) else 'CAP',binding=row['binding'],protocol_sha=pin,base_manifest=seal['model_manifest'],first=first,score_sha=score_sha,uuid=u,lease=os.environ['LEASE_ID'],seconds=time.monotonic()-start,utc=utc(),peak_reserved=torch.cuda.max_memory_reserved(),peak_allocated=torch.cuda.max_memory_allocated()))
                    del cache,y,v
if __name__=='__main__':main()
