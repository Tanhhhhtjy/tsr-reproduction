import importlib.util, math, os, sys, time, uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
isolate('fit')
from runtime import base, messages, digest, frozen
from layout import read_rows
from recipe import pair_objective,margin_penalty,replay_term
import torch
import torch.nn.functional as fn
from peft import LoraConfig,get_peft_model,set_peft_model_state_dict
from safetensors.torch import load_file
spec=importlib.util.spec_from_file_location('original_ce',B/'src/preflight.py')
native=importlib.util.module_from_spec(spec);spec.loader.exec_module(native)

def view(model,tok,item,flip,n,ab):
    tokens,prefix,letter=messages(tok,item,'judge',flip)
    assert len(tokens)==len(prefix)+1 and len(tokens)+1==n<=4096
    assert tokens[-1]==ab['AB'.index(letter)]
    logits=model(input_ids=torch.tensor([tokens],device='cuda'),num_logits_to_keep=2,use_cache=False).logits[0].float()
    ce=fn.cross_entropy(logits,torch.tensor([tokens[-1],tok.eos_token_id],device='cuda'))
    return ce, logits[0,ab[0]]-logits[0,ab[1]],dict(flip=flip,letter=letter,prefix_sha256=digest(prefix),loss=ce.item(),target_tokens=2,forward_input_tokens=len(tokens))

def checkpoint(d,step,model,opt,lin):
    tmp=d/('pending-'+uuid.uuid4().hex);tmp.mkdir()
    model.save_pretrained(str(tmp),safe_serialization=True,save_embedding_layers=False)
    torch.save(dict(step=step,optimizer_state_dict=opt.state_dict(),cpu_rng=torch.get_rng_state(),gpu_rng=torch.cuda.get_rng_state(),lineage=lin),tmp/'optimizer.pt')
    cp=d/f'checkpoint-{step:04d}'
    if cp.exists():cp.rename(d/(cp.name+'.uncommitted.'+uuid.uuid4().hex))
    tmp.rename(cp)
    hashes={n:sha(cp/n) for n in ['adapter_model.safetensors','adapter_config.json','optimizer.pt']}
    put(d/'committed.json',dict(step=step,path=cp.name,hashes=hashes,lineage=lin))
def restore(d,model,opt,lin):
    last=verified_state(d)
    if last is None:return 0
    assert last['lineage']==lin
    p=d/last['path']
    set_peft_model_state_dict(model,load_file(str(p/'adapter_model.safetensors')))
    state=torch.load(p/'optimizer.pt',map_location='cpu',weights_only=True)
    assert state['lineage']==lin and state['step']==last['step']
    opt.load_state_dict(state['optimizer_state_dict'])
    torch.set_rng_state(state['cpu_rng']);torch.cuda.set_rng_state(state['gpu_rng'])
    return state['step']
def main():
    arm,parent=sys.argv[1:3];parent=None if parent=='none' else parent
    frozen();d=arm_dir(arm);d.mkdir(parents=True,exist_ok=True)
    lin=lineage(arm,parent);recipe=lin['objective'];smoke=arm=='SMOKE'
    if (d/'lineage.json').exists():assert load(d/'lineage.json')==lin
    else:put(d/'lineage.json',lin)
    cv=load(OLD/'cache-verification.json');order=load(B/'schedule.json')['train_pair_order'];cache=cv['natural_positions_in_order']
    assert len(order)==len(set(order))==5108 and len(cache)==1191 and cv['passed']
    c=load(B/'config.json');cfg=c['training_proposal'];a=c['shared_adapter']
    rows=read_rows();idx={r['row']:r for r in load(B/'index.json')}
    weight_table=load(OUT/'checks/weights.json')['rows']
    assert [entry['row'] for entry in weight_table]==order
    weights={entry['row']:entry for entry in weight_table}
    model,tok=base();model.config.use_cache=False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    model=get_peft_model(model,LoraConfig(r=a['rank'],lora_alpha=a['alpha'],lora_dropout=a['dropout'],target_modules=a['target_modules'],bias=a['bias'],task_type=a['task_type']))
    named=[(n,p) for n,p in model.named_parameters() if p.requires_grad];params=[p for _,p in named]
    assert sum(p.numel() for p in params)==6815744 and all(('lora_' in n)==p.requires_grad for n,p in model.named_parameters())
    import hashlib
    sig=hashlib.sha256()
    for n,p in named:sig.update(n.encode());sig.update(p.detach().cpu().contiguous().numpy().tobytes())
    init=sig.hexdigest()
    assert init==load(W/'preflight/gpu.json')['adapter_sha256_before_after']
    versions={n:p._version for n,p in model.named_parameters() if not p.requires_grad}
    opt=torch.optim.AdamW(params,lr=cfg['lr'],betas=tuple(cfg['betas']),eps=cfg['eps'],weight_decay=cfg['weight_decay'])
    model.train();torch.cuda.reset_peak_memory_stats()
    ab=[tok.encode(x,add_special_tokens=False) for x in 'AB'];assert all(len(x)==1 for x in ab);ab=[x[0] for x in ab]
    start=restore(d,model,opt,lin);total=1 if smoke else 1277
    if not smoke and start==0 and not (d/'committed.json').exists():checkpoint(d,0,model,opt,lin)
    if smoke and start==0:
        torch.use_deterministic_algorithms(True)
        i=order[0];v,pref,_=messages(tok,rows[i],'judge')
        ref=native.ce(model,v+[tok.eos_token_id],len(pref),1.)
        reference=[p.grad.detach().clone() for p in params];opt.zero_grad(set_to_none=True)
        val,u,_=view(model,tok,rows[i],False,idx[i]['lengths'][0],ab)
        val.backward()
        exact=all(torch.equal(x.grad,g) for x,g in zip(params,reference))
        put(d/'ce-diagnostic.json',dict(native=ref['loss'],new=val.item(),deterministic_kernels=True,exact_gradients=exact,max_abs=max((x.grad-g).abs().max().item() for x,g in zip(params,reference))))
        assert ref['loss']==val.item() and exact
        torch.use_deterministic_algorithms(False)
        u,v=torch.tensor(2.,requires_grad=True),torch.tensor(1.,requires_grad=True)
        g=torch.autograd.grad(margin_penalty(u,v,1),(u,v))
        mirrored=torch.autograd.grad(margin_penalty(v,u,-1),(v,u))
        assert all(torch.equal(a,b) for a,b in zip(g,mirrored[::-1]))
        put(d/'native-ce.json',dict(native=ref['loss'],new=val.item(),all_trainable_gradients_bitwise_equal=True,mirror_gradients=[x.item() for x in g],mirror_exact=True,initial_sha256=init))
        del reference
    for block in range(start,total):
        t=time.monotonic();opt.zero_grad(set_to_none=True);views=[];terms=[]
        ids=order[4*block:4*block+4]
        for i in ids:
            r=rows[i];meta=idx[i];assert meta['role']=='judge' and meta['split']=='train'
            ces=[];odds=[]
            for flip in (False,True):
                c1,d1,v=view(model,tok,r,flip,meta['lengths'][int(flip)],ab)
                views.append(dict(row=i,**v));ces.append(c1);odds.append(d1)
            y=1 if r['preference_strength']<0 else -1
            assert views[-2]['letter']==('A' if y==1 else 'B') and views[-1]['letter']!=views[-2]['letter']
            entry=weights[i];weight=entry['num']/entry['den']
            pair,penalty=pair_objective(ces,odds,y,weight,recipe)
            assert torch.isfinite(pair)
            (lin['verdict_weight']*pair/len(ids)).backward()
            terms.append(dict(row=i,bucket=entry['bucket'],direction=entry['direction'],w=weight,ce=sum(c.item() for c in ces)/2,margin_penalty=float(penalty.detach()) if recipe=='P' else 0.,odds=[x.item() for x in odds],objective=pair.item()))
        def compute_replay():
            pos=cache[block%len(cache)];p=OLD/'replay'/f'{pos:04}.json';pin(p,cv['receipt_sha256_by_position'][pos]);r=load(p)
            pref=messages(tok,rows[r['row']],'replay')
            assert r['status']=='natural_stop' and digest(pref)==r['prefix_ids_sha256'] and r['answer_ids'][-1]==tok.eos_token_id
            result=native.ce(model,pref+r['answer_ids'],len(pref),lin['replay_weight'])
            return dict(position=pos,row=r['row'],**result)
        replay=replay_term(lin['replay_weight'],compute_replay)
        norm=torch.nn.utils.clip_grad_norm_(params,cfg['clip_grad_norm'],error_if_nonfinite=True)
        assert all(p.grad is None for n,p in model.named_parameters() if n in versions)
        opt.step();torch.cuda.synchronize()
        assert all(p._version==versions[n] for n,p in model.named_parameters() if n in versions)
        step=block+1
        dest=d/'steps'/f'{step:04}.json'
        data=dict(step=step,views=views,pairs=terms,replay=replay,verdict_coefficient=lin['verdict_weight'],replay_coefficient=lin['replay_weight'],grad_norm=norm.item(),wall_s=time.monotonic()-t)
        if dest.exists():
            prior=load(dest)
            assert all(data[k]==prior[k] for k in ('step','views','pairs','grad_norm'))
        else:put(dest,data)
        if step%64==0 or step==total:checkpoint(d,step,model,opt,lin)
        progress_step(d,step,total,phase='fit',wall_s=data['wall_s'])
    last=verified_state(d);assert last['step']==total and all(torch.isfinite(p).all() for p in params)
    if smoke:
        snapshot=[p.detach().clone() for p in params]
        with torch.no_grad():params[0].add_(1)
        assert restore(d,model,opt,lin)==1 and all(torch.equal(prev,p) for prev,p in zip(snapshot,params))
        assert all(s['step'].item()==1 for s in opt.state.values())
    put(d/'fit.json',dict(steps=total,epoch=0 if smoke else 1,disposable_optimizer_step=smoke,restored_exact=smoke,checkpoint=last,initial_sha256=init,peak_GiB=torch.cuda.max_memory_allocated()/2**30,base_frozen=True,finished=time.time(),api_calls=0))
if __name__=='__main__':main()
