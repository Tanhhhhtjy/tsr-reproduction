import os,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));from common import *
model=sys.argv[1];folder=F/'raw'/model;folder.mkdir(exist_ok=True,parents=True)
root=B0 if model=='B0' else BASE
sys.path.insert(0,str(E/'judge-visibility-probe-20261129/formal/src'))
from isolate import restrict
allow=['/usr','/lib','/lib64','/bin','/proc','/sys','/dev','/etc','/opt','/tmp',sys.prefix,os.path.realpath(sys.executable),root,PY.parents[1],F/'protocol.json',F/'inputs'/(model+'.json'),F/'src',F/'working',folder]
if model=='Cal':allow.append(CAL)
abi=restrict(allow)
import torch
from transformers import AutoModelForCausalLM,AutoTokenizer
from transformers.cache_utils import DynamicCache
from safetensors.torch import save_file
torch.set_num_threads(1);torch.manual_seed(20261201)
tok=AutoTokenizer.from_pretrained(root,local_files_only=True,trust_remote_code=False)
m=AutoModelForCausalLM.from_pretrained(root,local_files_only=True,trust_remote_code=False,use_safetensors=True,device_map={'':'cuda:0'},torch_dtype=torch.bfloat16,attn_implementation='sdpa')
eos=m.generation_config.eos_token_id
if isinstance(eos,int):eos=[eos]
if model=='Cal':
    from peft import PeftModel
    m=PeftModel.from_pretrained(m,CAL,is_trainable=False)
m.eval().requires_grad_(False); rows=load_inputs(model)
decode=lambda seq:tok.decode(seq,skip_special_tokens=False,clean_up_tokenization_spaces=False)
@torch.inference_mode()
def one(row):
    key=row['key'];rp=folder/(key+'.json');tp=folder/(key+'.safetensors')
    if rp.exists():
        prev=read(rp);assert prev['protocol']==PIN and prev['tensor_sha']==sha(tp);return
    start=time.time();xi,mi,pos=row['xyz'];n=len(xi);assert pos==list(range(n))
    forced=row['ext'];natural=row['mode']=='natural'
    cap=({'Q':24,'D':10,'S':44}[row['arm']] if natural else len(forced)+1)
    mask=torch.tensor([mi+[1]*cap],device='cuda');abspos=torch.arange(n+cap,device='cuda');cp=abspos[:n];x=torch.tensor([xi],device='cuda')
    kv=DynamicCache();draw=[];raw=[];fed=[]
    for j in range(cap):
        with torch.autocast('cuda',dtype=torch.bfloat16,enabled=model=='Cal'):
            ans=m(input_ids=x,attention_mask=mask[:,:n+j],position_ids=cp[None,:],cache_position=cp,past_key_values=kv,use_cache=True,num_logits_to_keep=1)
        kv=ans.past_key_values;v=ans.logits[0,-1];top=int(v.argmax())
        if natural or j==cap-1:raw.append(v.detach().cpu().contiguous())
        draw.append(top)
        if natural and top in eos or j==cap-1:break
        next_id=top if natural else forced[j];fed.append(next_id)
        x=torch.tensor([[next_id]],device='cuda');cp=abspos[n+j:n+j+1]
    temp=tp.with_suffix('.tmp');save_file({'logits':torch.stack(raw)},str(temp));temp.replace(tp)
    put(rp,dict(model=model,key=key,sid=row['sid'],mode=row['mode'],protocol=PIN,input_pin=read(F/'protocol.json')['inputs'][model],lease=os.environ['RUN_LEASE'],uuid=os.environ['CUDA_VISIBLE_DEVICES'],started=start,ended=time.time(),bytes=tp.stat().st_size,tensor_sha=sha(tp),
                input_n=n,cap=cap,fed=fed,argmax_ids=draw,output_text=decode(draw[:-1] if natural and draw[-1] in eos else draw) if natural else None,
                natural_eos=(draw[-1] in eos) if natural else None,full_logit_steps=list(range(len(draw))) if natural else [cap-1],landlock=abi,peak_reserved=torch.cuda.max_memory_reserved(),peak_allocated=torch.cuda.max_memory_allocated()))
start=time.time()
for i,r in enumerate(rows,1):
    one(r)
    if i%5==0 or i==len(rows):put(F/'working'/'worker-progress.json',dict(model=model,lease=os.environ['RUN_LEASE'],rows=i,total=len(rows),eta_seconds=(time.time()-start)*(len(rows)-i)/i,at=time.time()))
print('completed',model,len(rows),flush=True)
