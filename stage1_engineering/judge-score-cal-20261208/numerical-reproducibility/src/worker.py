"""Numerical admission only. This module contains no optimizer, loss backward or update."""
from common import *
import signal,ctypes,re
parent=int(os.environ['LEASE_PID']);assert ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==parent
import torch
from peft import LoraConfig,get_peft_model
from transformers import AutoModelForCausalLM
from transformers.cache_utils import DynamicCache
from tokenizers import Tokenizer
from safetensors.torch import save_file
stage,shard,count=sys.argv[1].split('-');shard=int(shard);count=int(count)
assert stage in ('cal','witness') and 0<=shard<count and torch.cuda.device_count()==1
sel=read(D/'selection-seal.json');assert sel['protocol']==sha(D/'protocol-draft.json')
fname=f'{stage}-inputs.json';assert sha(D/'checks'/fname)==sel['files'][fname]
if stage=='witness':
    limits=read(D/'limits.json')
    assert limits['selection']==sha(D/'selection-seal.json') and limits['status']=='SEALED_BEFORE_WITNESS'
    assert sha(D/'limits.json')==read(D/'checks/limits-seal.json')['hash']
assert sha(D/'checks/negative-keys.json')==sel['files']['negative-keys.json']
neg=set(read(D/'checks/negative-keys.json'))
work=read(D/'checks'/fname);keys=sorted(work)[shard::count];out=D/'raw'/stage
out.mkdir(parents=True,exist_ok=True);torch.set_num_threads(1);torch.set_grad_enabled(False)
torch.use_deterministic_algorithms(True);torch.backends.cuda.matmul.allow_tf32=False;torch.manual_seed(20261130);torch.cuda.manual_seed_all(20261130)
base=AutoModelForCausalLM.from_pretrained(BASE,torch_dtype=torch.bfloat16,device_map={'':'cuda:0'},attn_implementation='sdpa',local_files_only=True,trust_remote_code=False,use_safetensors=True)
base.eval().requires_grad_(False)
tok=Tokenizer.from_file(str(BASE/'tokenizer.json'))
classes=('late_token','wrong_rope','wrong_mask')
def tens(x):return torch.tensor(x,device='cuda',dtype=torch.long)
def persist(k,kind,tensors):
    f=out/f'{k}-{kind}.safetensors'
    assert all(t.dtype==torch.bfloat16 and t.shape==(152064,) and torch.isfinite(t).all() for t in tensors.values())
    tmp=f.with_suffix('.part');save_file(tensors,str(tmp));tmp.replace(f);return sha(f)
def current(r,kind=None):
    n=len(r['x']);j=r['j'];inc=int(kind=='late_token');end=n+j+inc
    x=r['x']+r['ids'][:j+inc];m=r['m']+[1]*(j+inc);pos=list(range(end))
    if kind=='wrong_rope':pos[-1]-=1
    if kind=='wrong_mask':m[-2]=0
    return x,m,pos
def full(r,kind):
    x,m,pos=current(r,kind)
    xx,mm,pp=[tens(a)[None] for a in (x,m,pos)]
    bind=layout(xx[0].tolist(),mm[0].tolist(),pp[0].tolist())
    with torch.no_grad(),torch.autocast('cuda',torch.bfloat16):
        row=model(input_ids=xx,attention_mask=mm,position_ids=pp,use_cache=False,num_logits_to_keep=1).logits[0,0].detach().cpu().contiguous()
    return row,dict(binding=bind,position=len(x)-1)
def replay(k,r):
    n=len(r['x']);j=r['j'];ids=r['ids']
    kv=DynamicCache();mask=tens(r['m']+[1]*192)[None];pos=torch.arange(n+192,device='cuda');actual=[];tensors={};coord=None;mutations={}
    cur=tens(r['x'])[None]
    def tick(cur,am,pp,cp):
        nonlocal kv
        v=base(input_ids=cur,attention_mask=am,position_ids=pp,cache_position=cp,past_key_values=kv,use_cache=True,num_logits_to_keep=1)
        kv=v.past_key_values
        return v.logits[0,-1].detach()
    with torch.inference_mode():
        for i in range(192):
            cp=pos[:n] if i==0 else pos[n+i-1:n+i]
            val=tick(cur,mask[:,:n+i],cp[None],cp);cur=val.argmax().reshape(1,1);token=int(cur.item())
            if coord is None and 15<=token<=20 and re.search(r'Score:\s*\Z',tok.decode(actual,skip_special_tokens=False)):
                coord=i;tensors['clean']=val.cpu().contiguous()
            actual.append(token)
            if i>=len(ids) or token!=ids[i] or token in (151643,151645):break
        success=actual==ids and coord==j
        if k in neg and success:
            for kind in classes:
                x,m,pp=current(r,kind);sz=len(x)
                kv.crop(sz-1)
                # For all three perturbations the earlier KV state is the clean archived trajectory.
                # With the mask fault, only the final query sees the altered visibility.
                cp=pos[sz-1:sz]
                val=tick(tens(x[-1:])[None],tens(m)[None],tens(pp[-1:])[None],cp)
                tensors[kind]=val.cpu().contiguous()
                mutations[kind]=dict(position=sz-1,query_rope=pp[-1],binding=layout(x,m,pp))
    stop='EOS' if actual[-1] in (151643,151645) else ('CAP' if len(actual)==192 else 'MISMATCH')
    return dict(token_ids=actual,stop=stop,mark=coord,token_exact=(actual==ids),natural_row_hash=native(tensors['clean']) if 'clean' in tensors else None,score_position=None if coord is None else n+coord-1,expected_binding=r['full_binding'],layout=layout(r['x'],r['m'],range(n)),negative=mutations,row_file=persist(k,'inc',tensors) if tensors else None)
if stage=='witness':
    for k in keys:
        rec=replay(k,work[k]);write(out/(k+'-inc.json'),rec)
base.config.use_cache=False;base.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
torch.manual_seed(20261130);torch.cuda.manual_seed_all(20261130)
model=get_peft_model(base,LoraConfig(target_modules=['q_proj','v_proj'],r=16,lora_alpha=32,lora_dropout=0,bias='none',task_type='CAUSAL_LM')).train()
h=hashlib.sha256()
for name,t in sorted((n,p) for n,p in model.named_parameters() if p.requires_grad):
    h.update(name.encode());h.update(t.detach().cpu().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes())
assert h.hexdigest()=='2d753817472ac39427e8e861a200c7409e3edb0e64567b90957fa3585888504b'
for k in keys:
    r=work[k];tensors={};bindings={}
    for kind in ('clean',*classes) if stage=='witness' and k in neg else ('clean',):
        tensors[kind],bindings[kind]=full(r,kind)
    filehash=persist(k,'full',tensors);write(out/(k+'-full.json'),dict(bindings=bindings,row_file=filehash,adapter_init=h.hexdigest()))
write(out/f'worker-{shard}.json',dict(end=utc(),n=len(keys),shards=count,uuid=os.environ['CUDA_VISIBLE_DEVICES'],no_grad=not torch.is_grad_enabled(),peak_bytes=torch.cuda.max_memory_allocated(),selection=sha(D/'selection-seal.json'),limits=sha(D/'limits.json') if stage=='witness' else None))
