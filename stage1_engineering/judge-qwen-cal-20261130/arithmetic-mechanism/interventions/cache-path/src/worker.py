import sys,os,time
from pathlib import Path
K=Path(__file__).resolve().parents[1];sys.path.insert(0,str(K.parent/'src'));from common import *
mod=sys.argv[1].removeprefix('cache_');pin='c3a719a530f0a9350a70b1e315f01916053d2a9b0bc79435f4d1de2648396ae2'
folder=K/'raw'/mod;folder.mkdir(exist_ok=True)
sys.path.insert(0,str(E/'judge-visibility-probe-20261129/formal/src'))
from isolate import restrict
inv=K/'inputs'/(mod+'.json')
allow=['/usr','/lib','/lib64','/bin','/proc','/sys','/dev','/etc','/opt','/tmp',sys.prefix,os.path.realpath(sys.executable),PY.parents[1],BASE,F/'src',K/'src',inv,K/'protocol.json',F/'working',folder]
if mod=='Cal':allow.append(CAL)
abi=restrict(allow)
import torch
from transformers import AutoModelForCausalLM
from transformers.cache_utils import DynamicCache
from safetensors.torch import save_file
torch.set_num_threads(1);torch.manual_seed(20261201)
assert sha(K/'protocol.json')==pin and sha(inv)==read(K/'protocol.json')['inputs'][mod]
m=AutoModelForCausalLM.from_pretrained(BASE,local_files_only=True,use_safetensors=True,trust_remote_code=False,device_map={'':'cuda:0'},torch_dtype=torch.bfloat16,attn_implementation='sdpa')
if mod=='Cal':
    from peft import PeftModel
    m=PeftModel.from_pretrained(m,CAL,is_trainable=False)
m.eval().requires_grad_(False)
def call(kv,x,pos,mask):
    with torch.autocast('cuda',dtype=torch.bfloat16,enabled=mod=='Cal'):
        res=m(input_ids=x,attention_mask=mask,position_ids=pos[None,:],cache_position=pos,past_key_values=kv,use_cache=True,num_logits_to_keep=1)
    return res.past_key_values,res.logits[0,-1]
@torch.inference_mode()
def one(row):
    k=row['key'];rp=folder/(k+'.json');tp=rp.with_suffix('.safetensors')
    if rp.exists():assert read(rp)['tensor_sha']==sha(tp) and read(rp)['pin']==pin;return
    start=time.time();hist={};pref={};all_logits={};j=row['index'];ext=row['ext']
    for lab,xyz in zip('UA',row['xy']):
        ids,mi,po=xyz;n=len(ids);mask=torch.tensor([mi+[1]*len(ext)],device='cuda');pos=torch.arange(n+len(ext),device='cuda')
        x=torch.tensor([ids],device='cuda');cp=pos[:n];kv=DynamicCache();vlist=[]
        for i,t in enumerate(ext):
            kv,v=call(kv,x,cp,mask[:,:n+i]);vlist.append(v.detach().cpu().contiguous())
            x=torch.tensor([[t]],device='cuda');cp=pos[n+i:n+i+1]
        pref[lab]=[int(v.argmax()) for v in vlist];all_logits['prefix_'+lab]=torch.stack(vlist)
        hist[lab]=kv
    maxleft=torch.zeros((),device='cuda');glyph_diff=[];layercontrasts=[]
    for (uk,uv),(ak,av) in zip(hist['U'],hist['A']):
        pairs=[(uk,ak),(uv,av)]
        for a,b in pairs:
            maxleft=torch.maximum(maxleft,(a[...,:j,:]-b[...,:j,:]).abs().amax().float())
        glyph_diff.append([float((a[...,j,:]-b[...,j,:]).abs().amax()) for a,b in pairs])
        layercontrasts.append([float((a[...,j+1:,:]-b[...,j+1:,:]).abs().amax()) for a,b in pairs])
    for g in 'UA':
        for other in 'UA':
            ctx=DynamicCache()
            for layer,((gk,gv),(ok,ov)) in enumerate(zip(hist[g],hist[other])):
                kvec,vvec=ok.clone(),ov.clone()
                kvec[...,j,:].copy_(gk[...,j,:]);vvec[...,j,:].copy_(gv[...,j,:])
                ctx.update(kvec,vvec,layer)
            assert ctx.get_seq_length()==n+2
            _,v=call(ctx,torch.tensor([[ext[-1]]],device='cuda'),pos[-1:],mask)
            all_logits[g+other]=v.detach().cpu().contiguous()
    tmp=tp.with_suffix('.tmp');save_file(all_logits,str(tmp));tmp.replace(tp)
    put(rp,dict(key=k,pin=pin,native_prefix=pref,glyph_index=j,prepared_cache_length=n+2,immediately_before_final_space=True,layer_count=len(hist['U']),dtype=str(uk.dtype),left_of_glyph_max_abs=float(maxleft),glyph_max_abs_KV_by_layer=glyph_diff,after_glyph_max_abs_KV_by_layer=layercontrasts,tensor_sha=sha(tp),started=start,ended=time.time(),uuid=os.environ['CUDA_VISIBLE_DEVICES'],lease=os.environ['RUN_LEASE'],landlock=abi,peak_allocated=torch.cuda.max_memory_allocated(),peak_reserved=torch.cuda.max_memory_reserved()))
rows=read(inv);start=time.time()
for i,row in enumerate(rows,1):
    one(row)
    put(F/'working'/'worker-progress.json',dict(model='cache_'+mod,lease=os.environ['RUN_LEASE'],rows=i,total=len(rows),eta_seconds=(time.time()-start)*(len(rows)-i)/i,at=time.time()))
print('completed',mod,len(rows),flush=True)
