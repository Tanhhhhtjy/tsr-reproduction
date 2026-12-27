"""Original Qwen only. Input permissions limited to this stage's job file."""
from paths import *
import ctypes, signal, fcntl
from isolate import restrict
from design import prior, obj, sha as text_hash
import numpy as np

def scalar(model,task):
    import torch
    result={}
    batch=task['batch']
    width=max(len(r['ids']) for r in batch)
    ids=torch.full((len(batch),width),prior.tokenizer().pad_token_id,device='cuda',dtype=torch.long)
    mask=torch.zeros_like(ids)
    for i,r in enumerate(batch):
        n=len(r['ids'])
        ids[i,:n]=torch.tensor(r['ids'],device='cuda')
        mask[i,:n]=1
    h=model.model(input_ids=ids,attention_mask=mask,use_cache=False,return_dict=True).last_hidden_state
    last=h[torch.arange(len(batch),device='cuda'),mask.sum(1)-1]
    logits=model.lm_head(last).float().double()
    assert torch.isfinite(logits).all()
    for r,v in zip(batch,logits):
        n=2 if r['mode']=='R' else 6
        z=v[15:15+n];ln=v.logsumexp(0)
        result[r['id']]=dict(mode=r['mode'],six=v[15:21].tolist(),n=len(r['ids']),input_hash=r['input_hash'],
             protocol=task['screen_sha'],logsumexp=ln.item(),mass=(z-ln).exp().sum().item(),
             score=(z.softmax(0)*torch.arange(n,device='cuda')).sum().item())
    return dict(rows=result,generated_tokens=0)

def generate(model,task,folder,judge):
    import torch
    from transformers.cache_utils import DynamicCache
    from safetensors.torch import save_file
    ids=task['ids'];n=len(ids);cap=224 if judge else 768
    assert n+cap<=4096
    js=task['jobs'] if not judge else [None]
    size=len(js)
    if not judge:
        assert all(j['prompt_ids_sha256']==prior.tid_hash(ids) for j in js)
        samplers=[torch.Generator(device='cuda').manual_seed(j['seed']) for j in js]
    else:
        assert [prior.tid_hash(task[k]) for k in ('ids','mask','pos')]==task['layout']['binding']
    cur=torch.tensor([ids]*size,device='cuda')
    mask=torch.tensor([task['mask']+[1]*cap]*size,device='cuda')
    pos=torch.arange(n+cap,device='cuda');kv=DynamicCache()
    emitted=[[] for _ in js];done=set();rows=[]
    for t in range(cap):
        cp=pos[:n] if t==0 else pos[n+t-1:n+t]
        output=model(input_ids=cur,attention_mask=mask[:,:n+t],position_ids=cp[None,:].expand(size,-1),cache_position=cp,past_key_values=kv,use_cache=True,num_logits_to_keep=1)
        kv=output.past_key_values;logits=output.logits[:,-1]
        if judge:
            rows.append(logits[0].detach())
            nxt=[int(logits[0].argmax().item())]
        else:
            nxt=[]
            for i,j in enumerate(js):
                if i in done:
                    nxt.append(151643);mask[i,n+t]=0
                else:
                    p=(logits[i].float()/j['temperature']).softmax(-1)
                    nxt.append(int(torch.multinomial(p,1,generator=samplers[i]).item()))
        for i,token in enumerate(nxt):
            if i not in done:
                emitted[i].append(token)
                if token in (151643,151645):done.add(i)
        if len(done)==size:break
        cur=torch.tensor(nxt,device='cuda')[:,None]
    if judge:
        logits=torch.stack(rows).cpu().contiguous()
        assert logits.shape==(len(emitted[0]),152064) and logits.argmax(1).tolist()==emitted[0] and torch.isfinite(logits).all()
        f=folder/'logits.safetensors';tmp=folder/'logits.partial'
        save_file({'logits':logits},str(tmp));tmp.replace(f)
        l=task['layout']
        return dict(request_id=l['request_id'],pair_id=l['pair_id'],order=l['order'],layout_sha256=obj(l),raw_sha256=sha(f),output_ids=emitted[0],stop='eos' if done else 'cap',dtype=str(logits.dtype))
    result={}
    for i,j in enumerate(js):
        ts=emitted[i];txt=prior.tokenizer().decode(ts[:-1] if i in done else ts,skip_special_tokens=False,clean_up_tokenization_spaces=False)
        result[j['key']]=dict(job_sha256=obj(j),text_sha256=text_hash(txt.encode()),text=txt,output_ids=ts,stop='eos' if i in done else 'cap',seed=j['seed'],slot=j['slot'],temperature=j['temperature'],prompt_ids_sha256=prior.tid_hash(ids))
    return dict(generated=result,steps=t+1)

def main(stage):
    uid=os.environ['CUDA_VISIBLE_DEVICES'];parent=int(os.environ['LEASE_PID'])
    assert ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==parent and uid.startswith('GPU-')
    seal=pin();tasks=rows(stage)
    assert sha(RUN/'inputs'/f'{stage}.json')==read(RUN/'inputs'/f'{stage}.seal')['sha256']
    scratch=RUN/'work'/uid
    restrict(['/usr','/bin','/lib','/lib64','/etc','/sys','/dev','/proc','/opt','/tmp',sys.prefix,os.path.realpath(sys.executable),PY.parents[1],prior.BASE,SRC,OUT/'src',RUN/'raw'/stage,scratch])
    try:(OUT/'private/map-a.json').read_bytes()
    except PermissionError:pass
    else:raise PermissionError('isolation failure')
    import torch
    from transformers import AutoModelForCausalLM
    torch.set_num_threads(1);torch.manual_seed(20261130);torch.use_deterministic_algorithms(True);torch.set_grad_enabled(False)
    prior.tokenizer()
    model=AutoModelForCausalLM.from_pretrained(prior.BASE,torch_dtype=torch.bfloat16,device_map={'':'cuda:0'},attn_implementation='sdpa',local_files_only=True,trust_remote_code=False,use_safetensors=True).eval().requires_grad_(False)
    assert not getattr(model,'peft_config',None) and set(model.generation_config.eos_token_id)=={151643,151645}
    with torch.inference_mode():
        for task in tasks:
            k=key(task);folder=RUN/'raw'/stage/k;folder.mkdir(exist_ok=True);p=folder/'receipt.json'
            if p.exists():continue
            with (folder/'write.lock').open('a') as lock:
                try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:continue
                if p.exists():continue
                start=time.monotonic()
                result=scalar(model,task) if stage=='scalar' else generate(model,task,folder,stage=='comparison')
                save(p,dict(**result,protocol=seal,task_sha256=obj(task),key=k,model='Qwen2.5-14B-Instruct',uuid=uid,lease=os.environ['RUN_LEASE'],seconds=time.monotonic()-start,peak_reserved=torch.cuda.max_memory_reserved(),utc=utc()))
if __name__=='__main__':main(sys.argv[1])

