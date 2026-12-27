"""Inference only: fixed tokens and original absolute positions. No optimizer or backward."""
import os,sys,time,ctypes,signal,hashlib,contextlib
from data import D,BASE,load,write
parent=int(os.environ['LEASE_PID'])
assert ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==parent
import torch
from transformers import AutoModelForCausalLM,AutoConfig
from transformers.cache_utils import DynamicCache
from safetensors.torch import save_file
torch.set_num_threads(1)
torch.set_grad_enabled(False);torch.use_deterministic_algorithms(True)
mode=sys.argv[1];fp=mode=='fp32';dtype=torch.float32 if fp else torch.bfloat16
torch.backends.cuda.matmul.allow_tf32=False
torch.backends.cudnn.allow_tf32=False
torch.manual_seed(20261130);torch.cuda.manual_seed_all(20261130)
if fp:
    assert torch.cuda.device_count()==2
    num=AutoConfig.from_pretrained(BASE,local_files_only=True).num_hidden_layers
    device_map={f'model.layers.{i}':int(i>=num//2) for i in range(num)}
    device_map.update({'model.embed_tokens':0,'model.rotary_emb':0,'model.norm':1,'lm_head':1})
else:device_map={'':'cuda:0'}
model=AutoModelForCausalLM.from_pretrained(BASE,torch_dtype=dtype,device_map=device_map,attn_implementation='sdpa',local_files_only=True,trust_remote_code=False,use_safetensors=True)
model.eval().requires_grad_(False)
assert all(t.dtype==dtype for t in model.parameters())
rows=load(D/'checks/replay-inputs.json')
run=D/'raw'/mode;run.mkdir(exist_ok=True)
meta={}
def tensor(x):
    return torch.tensor(x,device='cuda:0',dtype=torch.long)
def inputs(r):
    x=tensor(r['x']+r['prefix']);m=tensor(r['mask']+[1]*len(r['prefix']))
    return x,m,torch.arange(len(x),device='cuda:0')
def full(x,m,pos):
    return model(input_ids=x[None],attention_mask=m[None],position_ids=pos[None],use_cache=False,num_logits_to_keep=1).logits[0,0].detach().cpu().contiguous()
def incremental(r):
    n=len(r['x']);ids=r['prefix'];width=n+len(ids)
    seq=tensor(r['x']+ids);mask=tensor(r['mask']+[1]*192);pos=torch.arange(n+192,device='cuda:0')
    kv=DynamicCache();mismatch=[]
    for j,expected in enumerate(ids+[r['digit']]):
        start=0 if j==0 else n+j-1
        cp=pos[start:n+j]
        result=model(input_ids=seq[None,start:n+j],attention_mask=mask[None,:n+j],position_ids=cp[None],cache_position=cp,past_key_values=kv,use_cache=True,num_logits_to_keep=1)
        kv=result.past_key_values;logits=result.logits[0,-1]
        emitted=int(logits.argmax())
        if emitted!=expected:mismatch.append([j,expected,emitted])
    return logits.detach().cpu().contiguous(),mismatch
def persist(k,parts):
    f=run/(k+'.safetensors')
    assert all(t.shape==(152064,) and t.dtype==dtype and torch.isfinite(t).all() for t in parts.values())
    save_file(parts,str(f.with_suffix('.part')));f.with_suffix('.part').replace(f)
with torch.inference_mode():
    for k,r in rows.items():
        if not r['failed']:continue
        x,m,pos=inputs(r)
        a=full(x,m,pos)
        b,mis=incremental(r)
        code={'full':a,'incremental':b}
        if not fp:
            visible=m.bool()
            code['compact_original_rope']=full(x[visible],m[visible],pos[visible])
        persist(k,code)
        meta[k]={'tokens_compared':len(r['prefix'])+1,'greedy_argmax_mismatches_fixed_prefix':mis}
        write(run/'progress.json',{'done_raw':len(meta),'last':k})
if not fp:
    # Recreate the shape, mode, initialization and autocast of the *original* no-grad witness.
    from peft import get_peft_model,LoraConfig
    model.config.use_cache=False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    torch.manual_seed(20261130);torch.cuda.manual_seed_all(20261130)
    model=get_peft_model(model,LoraConfig(target_modules=['q_proj','v_proj'],r=16,lora_alpha=32,lora_dropout=0,bias='none',task_type='CAUSAL_LM')).train()
    trainables=sorted((n,p) for n,p in model.named_parameters() if p.requires_grad)
    h=hashlib.sha256()
    for name,t in trainables:
        h.update(name.encode());h.update(t.detach().contiguous().reshape(-1).cpu().view(torch.uint8).numpy().tobytes())
    assert h.hexdigest()=='2d753817472ac39427e8e861a200c7409e3edb0e64567b90957fa3585888504b'
    with torch.no_grad():
        for i,(k,r) in enumerate(rows.items(),1):
            with torch.autocast('cuda',torch.bfloat16):out=full(*inputs(r))
            persist('d0-'+k,{'d0':out})
            write(run/'progress.json',{'done_raw':len(meta),'done_d0':i})
write(run/'verification.json',{'torch':torch.__version__,'dtype':str(dtype),'adapter_init':None if fp else h.hexdigest(),'matmul_tf32':torch.backends.cuda.matmul.allow_tf32,'device_map':device_map,'gradient_updates':0,'peak_allocated':[torch.cuda.max_memory_allocated(i) for i in range(torch.cuda.device_count())],'rows':meta})
