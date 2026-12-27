"""One seed, one joint optimizer, one final adapter. Smoke is a discarded one-step copy."""
import importlib.util
import math
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
isolate('fit')
from runtime import base,digest,messages,frozen
from common import read_rows
from distill import prefix,letters,read,loss,kl
from capacity_adapter import attach_capacity, family
from checkpoint import checkpoint,restore
from safetensors.torch import load_file
import torch
import torch.nn.functional as F

spec=importlib.util.spec_from_file_location('native_masked_ce',B/'src/preflight.py')
native=importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)

def mirror_check():
    target=torch.tensor([1.1,-2.2,.3],dtype=torch.float64).log_softmax(0)
    z=torch.tensor([-.2,.3,1.5],dtype=torch.float64,requires_grad=True)
    grad,=torch.autograd.grad(kl(z.log_softmax(0),target),z)
    permutation=[1,0,2]
    swapped=z.detach()[permutation].requires_grad_()
    mirrored=kl(swapped.log_softmax(0),target[permutation])
    g,=torch.autograd.grad(mirrored,swapped)
    torch.testing.assert_close(grad[permutation],g,atol=1e-14,rtol=0)
    torch.testing.assert_close(kl(z.log_softmax(0),target),mirrored,atol=1e-14,rtol=0)

def mask_witness(model,ids,p):
    n=len(ids)-p
    with torch.no_grad():
        outputs=model(input_ids=torch.tensor([ids[:-1]],device='cuda'),use_cache=False).logits[0].float()
        targets=torch.tensor(ids[1:],device='cuda')
        targets[:p-1]=-100
        assert (targets!=-100).sum().item()==n and targets[-1].item()==ids[-1]
        return F.cross_entropy(outputs,targets,ignore_index=-100).item()

def main(arm):
    assert arm in ('SMOKE',ARM)
    smoke=arm=='SMOKE'
    frozen()
    assert load(OUT/'checks/layout.json')['passed']
    inputs=load(OUT/'checks/shared.json'); teacher=load(OUT/'checks/teacher.json')
    assert teacher['verified'] and len(teacher['blocks'])==1277
    if not smoke:assert load(arm_dir('SMOKE')/'fit.json')['restored_exact'] and load(OUT/'checks/smoke.json')['passed']
    assert load(OUT/'checks/equivalence.json')['passed']
    lin=dict(initial=sha(OUT/'checks/construction.json'),equivalence=sha(OUT/'checks/equivalence.json'),teacher=sha(OUT/'checks/teacher.json'),input_lock=sha(OUT/'checks/shared.json'),layout=sha(OUT/'checks/layout.json'),arm=arm,
        code={x:sha(SRC/x) for x in ('fit.py','checkpoint.py','distill.py','capacity_adapter.py','paths.py')},policy=inputs['training'])
    d=arm_dir(arm);d.mkdir(exist_ok=True,parents=True)
    if (d/'lineage.json').exists():assert load(d/'lineage.json')==lin
    else:put(d/'lineage.json',lin)
    for name,h in inputs['teacher_files'].items():pin(TEACHER/name,h)
    cfg=load(B/'config.json')['training_proposal'];cache=load(OLD/'cache-verification.json')
    schedule=load(B/'schedule.json')['train_pair_order'];natural=cache['natural_positions_in_order']
    assert len(natural)==len(set(natural))==1191 and len(schedule)==5108
    rows=read_rows();model,tok=base();model=attach_capacity(model,INIT)
    init=load(OUT/'checks/construction.json')
    for n,h in init['initial_files'].items():pin(INIT/n,h)
    factors=load_file(str(INIT/'adapter_model.safetensors'));params=[]
    for name,p in model.named_parameters():
        if '.lora_' in name:
            assert torch.equal(p.detach().cpu(),factors[name.replace('.default.','.')])
            params.append(p.requires_grad_(True))
        else:assert not p.requires_grad
    assert sum(p.numel() for p in params)==27262976 and len(params)==len(factors)==256
    del factors
    base_versions={n:p._version for n,p in model.named_parameters() if not p.requires_grad}
    model.config.use_cache=False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    model.train()
    opt=torch.optim.AdamW(params,lr=1e-5,betas=tuple(cfg['betas']),eps=cfg['eps'],weight_decay=cfg['weight_decay'])
    assert cfg['clip_grad_norm']==1 and cfg['seed']==20261123
    ab=letters(tok)
    last=restore(d,model,opt,lin);total=1 if smoke else 1277
    if not (d/'committed.json').exists():checkpoint(d,0,model,opt,lin)
    conf=opt.param_groups[0]
    assert (conf['lr'],conf['betas'],conf['eps'],conf['weight_decay'])==(1e-5,(.9,.999),1e-8,.01)
    if smoke:mirror_check()
    torch.cuda.reset_peak_memory_stats()
    for block in range(last,total):
        t=time.monotonic();opt.zero_grad(set_to_none=True)
        fname=f'{block+1:04d}.json';path=TEACHER_CACHE/fname;pin(path,teacher['blocks'][fname])
        doc=load(path); views=doc['views']; ids=schedule[4*block:4*block+4]
        assert [(v['row'],v['flip']) for v in views]==[(i,f) for i in ids for f in (False,True)]
        terms=[];max_delta=0;initial_logits_diff=0
        for v in views:
            item=rows[v['row']];pref=prefix(tok,item,v['flip'])
            assert digest(pref)==v['prefix_sha256'] and len(pref)+1==v['input_tokens']
            if smoke:
                altered=dict(item,preference_strength=-item['preference_strength'])
                assert pref==prefix(tok,altered,v['flip'])==messages(tok,altered,'judge',v['flip'])[1]
            pred,end,z=read(model,pref,v['letter_id'],ab,tok.eos_token_id)
            objective=loss((pred,end),v)
            assert torch.isfinite(objective) and objective.item()>=-1e-12
            if smoke:
                tv=torch.tensor(v['verdict_logp'],dtype=pred.dtype,device='cuda')
                te=torch.tensor(v['eos_logp'],dtype=end.dtype,device='cuda')
                max_delta=max(max_delta,(pred.detach().exp()-tv.exp()).abs().max().item(),(end.detach().exp()-te.exp()).abs().max().item())
                initial_logits_diff=max(initial_logits_diff,(z.detach().cpu()-torch.tensor(v['ab_logits'])).abs().max().item())
                assert objective.item()<=torch.finfo(torch.bfloat16).eps and max_delta<=torch.finfo(torch.bfloat16).eps
            (.5*objective/len(views)).backward()
            terms.append(objective.item())
        pos=natural[block%len(natural)];p=OLD/'replay'/f'{pos:04d}.json'
        pin(p,cache['receipt_sha256_by_position'][pos]);r=load(p)
        pref=messages(tok,rows[r['row']],'replay')
        assert r['status']=='natural_stop' and digest(pref)==r['prefix_ids_sha256']
        assert len(r['answer_ids'])>1 and r['answer_ids'][-1]==tok.eos_token_id and tok.eos_token_id not in r['answer_ids'][:-1]
        all_ids=pref+r['answer_ids']
        manual=mask_witness(model,all_ids,len(pref)) if smoke else None
        replay=native.ce(model,all_ids,len(pref),.5)
        assert replay['target_tokens']==len(r['answer_ids']) and replay['forward_input_tokens']==len(all_ids)-1
        if smoke:assert abs(replay['loss']-manual)<1e-5
        norm=torch.nn.utils.clip_grad_norm_(params,cfg['clip_grad_norm'],error_if_nonfinite=True)
        assert all(p.grad is None and p._version==base_versions[n] for n,p in model.named_parameters() if n in base_versions)
        if smoke:assert len(params)==sum(p.grad is not None and torch.isfinite(p.grad).all().item() for p in params)
        if smoke:
            gradients={}
            for n,p in model.named_parameters():
                if not p.requires_grad:continue
                kind=family(n);factor='A' if '.lora_A.' in n else 'B'
                record=gradients.setdefault(kind,{'A':[],'B':[]})
                record[factor].append(p.grad.detach().norm().item())
            assert set(gradients)==set('qkvo')
            for kind,record in gradients.items():
                assert all(len(values)==32 for values in record.values())
                assert min(record['B'])>0
                if kind in ('k','o'):assert max(record['A'])==0
                else:assert min(record['A'])>0
        opt.step();torch.cuda.synchronize()
        step=block+1
        record=dict(step=step,rows=ids,teacher_block=teacher['blocks'][fname],view_kl=terms,
            replay_position=pos,replay_row=r['row'],replay_sha256=cache['receipt_sha256_by_position'][pos],
            answer_tokens=replay['target_tokens'],replay_ce=replay['loss'],total_loss=.5*sum(terms)/8+.5*replay['loss'],
            grad_norm=norm.item(),wall_s=time.monotonic()-t)
        dest=d/'steps'/fname
        if dest.exists():
            prior=load(dest)
            assert all(record[k]==prior[k] for k in record if k!='wall_s')
        else:put(dest,record)
        if step%64==0 or step==total:checkpoint(d,step,model,opt,lin)
        progress_step(d,step,total,phase='smoke' if smoke else 'fit',wall_s=record['wall_s'])
        if smoke:
            assert max(terms)==0.0 and initial_logits_diff==0 and max_delta==0
            put(d/'instrument.json',dict(mirror_gradient_equal=True,label_independent_prefixes=8,
                max_initial_KL=max(terms),initial_logit_max_abs=initial_logits_diff,max_group_prob_delta=max_delta,
                replay_masked_full_CE=manual,replay_CE=replay['loss'],replay_tokens=replay['target_tokens'],
                base_frozen=True,trainable_tensors=256,projection_gradients=gradients,finite_gradients=True,clip_before=norm.item()))
    last=verified_state(d);assert last['step']==total
    assert all(torch.isfinite(p).all() for p in params)
    assert all(p.grad is None and p._version==base_versions[n] for n,p in model.named_parameters() if n in base_versions)
    assert len(opt.state)==len(params) and all(s['step'].item()==total for s in opt.state.values())
    if smoke:
        snapshot=[p.detach().clone() for p in params]
        with torch.no_grad():params[0].add_(1)
        assert restore(d,model,opt,lin)==1 and all(torch.equal(a,b) for a,b in zip(params,snapshot))
        assert all(state['step'].item()==1 for state in opt.state.values())
    for k,h in inputs['teacher_files'].items():pin(TEACHER/k,h)
    result=dict(steps=total,epoch=0 if smoke else 1,disposable_step=smoke,restored_exact=smoke,checkpoint=last,
        optimizer=dict(name='AdamW',lr=conf['lr'],betas=list(conf['betas']),eps=conf['eps'],
            weight_decay=conf['weight_decay'],clip=cfg['clip_grad_norm'],schedule='constant',completed_steps=total),
        base_frozen=True,initial_pl=inputs['teacher_files'],peak_GiB=torch.cuda.max_memory_allocated()/2**30,finished=time.time(),api_calls=0)
    put(d/'fit.json',result)
    if smoke:assert result['peak_GiB']*2**30<40e9
    if smoke:put(OUT/'checks/smoke.json',dict(passed=True,**load(d/'instrument.json'),restore_exact=True,
        peak_GiB=result['peak_GiB'],receipt=sha(d/'fit.json')))
if __name__=='__main__':main(sys.argv[1])
