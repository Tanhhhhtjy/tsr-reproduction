import hashlib,json,math,os,sys,time,platform
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from layout import *
from common import messages
from runtime import base,digest
import importlib.util
spec=importlib.util.spec_from_file_location("b1_native_ce", B/"src"/"preflight.py")
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
ce=old.ce
from objective import consistency_correction
import torch
import torch.nn.functional as tf
from peft import LoraConfig,get_peft_model

def signature(params):
    h=hashlib.sha256()
    for name,p in params:
        h.update(name.encode());h.update(p.detach().contiguous().cpu().numpy().tobytes())
    return h.hexdigest()

def main():
    t=time.monotonic()
    audit=read(W/'preflight/static.json');assert audit['status']=='PASS'
    zero=torch.tensor(.0)
    for f,r,y in [(2.,-2.,1),(3.,1.,1),(-1.,-4.,-1),(.0,.0,1)]:
        a,b=torch.tensor(f),torch.tensor(r)
        reg=consistency_correction(a,b,y)
        assert reg.item()>=0 and torch.allclose(reg,consistency_correction(b,a,-y))
        if f==-r:assert reg.item()==0
    a=torch.tensor(3.,requires_grad=True);b=torch.tensor(1.,requires_grad=True)
    da,db=torch.autograd.grad(consistency_correction(a,b,1),(a,b))
    assert da+db>0 and da-db<0
    model,tok=base();model.config.use_cache=False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    cfg=read(B/'config.json')['shared_adapter']
    model=get_peft_model(model,LoraConfig(r=cfg['rank'],lora_alpha=cfg['alpha'],lora_dropout=cfg['dropout'],target_modules=cfg['target_modules'],bias=cfg['bias'],task_type=cfg['task_type']))
    model.train();named=[(n,p) for n,p in model.named_parameters() if p.requires_grad];nparam=sum(p.numel() for _,p in named)
    assert nparam==6815744 and all('lora_' in n for n,_ in named)
    trainable_hash=signature(named);versions={n:p._version for n,p in model.named_parameters() if not p.requires_grad}
    rows=read_rows();src_ids=read(B/'smoke-inputs.json')['pairs'];vocab=[tok.encode(k,add_special_tokens=False)[0] for k in 'AB']
    train_index={r['row']:r for r in read(B/'index.json') if r['role']=='judge' and r['split']=='train'}
    torch.cuda.reset_peak_memory_stats();pair_times=[];max_symerr=0.
    for i in src_ids:
        item=rows[i];ys=1 if item['preference_strength']<0 else -1
        elapsed=time.perf_counter();terms=[];odds=[];letters=[];lens=[]
        for flip in (False,True):
            verdict,prefix,letter=messages(tok,item,'judge',flip)
            assert len(verdict)+1==train_index[i]['lengths'][int(flip)] and len(verdict)==len(prefix)+1
            logits=model(input_ids=torch.tensor([verdict],device='cuda'),num_logits_to_keep=2,use_cache=False).logits[0].float()
            terms.append(tf.cross_entropy(logits,torch.tensor([verdict[-1],tok.eos_token_id],device='cuda')))
            odds.append(logits[0,vocab[0]]-logits[0,vocab[1]])
            letters.append(letter);lens.append(len(verdict)+1)
        assert sorted(letters)==['A','B']
        reg=consistency_correction(*odds,ys)
        err=abs((reg.detach()-consistency_correction(odds[1].detach(),odds[0].detach(),-ys)).item())
        max_symerr=max(max_symerr,err);assert reg.item()>=-1e-6 and err<=1e-6
        j=sum(terms)/2+reg
        (.8*j/len(src_ids)).backward();torch.cuda.synchronize()
        pair_times.append(dict(row=i,full_tokens=lens,ce=sum(t.item() for t in terms)/2,correction=reg.item(),d=[v.item() for v in odds],seconds=time.perf_counter()-elapsed))
    cv=read(F/'cache-verification.json');pos=cv['natural_positions_in_order'][0];path=F/'replay'/f'{pos:04}.json'
    assert sha(path)==cv['receipt_sha256_by_position'][pos]
    replay=read(path);assert replay['status']=='natural_stop'
    p=messages(tok,rows[replay['row']],'replay');assert digest(p)==replay['prefix_ids_sha256'] and replay['answer_ids'][-1]==tok.eos_token_id
    replay_step=ce(model,p+replay['answer_ids'],len(p),.2)
    grads=[x.grad for _,x in named if x.grad is not None];assert len(grads)==len(named)
    norm=torch.linalg.vector_norm(torch.stack([torch.linalg.vector_norm(g.detach().float()) for g in grads])).item()
    assert math.isfinite(norm) and norm>0 and all(torch.isfinite(g).all() for g in grads)
    assert all(p.grad is None and p._version==versions[n] for n,p in model.named_parameters() if not p.requires_grad)
    assert signature(named)==trainable_hash
    paired_grad_s=sum(p['seconds'] for p in pair_times)+replay_step['seconds']
    save('gpu.json',dict(status='PASS',method='four real paired backward passes and one native replay CE backward; zero optimizer steps',optimizer_steps=0,checkpoint_saved=False,adapter_sha256_before_after=trainable_hash,base_parameter_version_changes=0,trainable_parameters=nparam,gradient_norm=norm,max_symmetry_error=max_symerr,pairs=pair_times,replay={k:replay_step[k] for k in ['target_tokens','loss','seconds']},block_without_optimizer_s=paired_grad_s,wall_s=time.monotonic()-t,peak_allocated_GiB=torch.cuda.max_memory_allocated()/2**30,peak_reserved_GiB=torch.cuda.max_memory_reserved()/2**30,device=torch.cuda.get_device_name(0),uuid=os.environ['CUDA_VISIBLE_DEVICES'],torch_version=str(torch.__version__),cuda=torch.version.cuda,node=platform.node(),api_calls=0))
    print('PASS:',nparam,'LoRA parameters;',len(src_ids),'pairs, 1 replay;',norm,'gradient norm; 0 optimizer steps')
if __name__=='__main__':main()
