"""Frozen B0 measurement and one disposable engineering step; no formal-fit entry point."""
import sys,time,math,gc,collections,hashlib,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
guard()
import torch
from torch.nn import functional as fn
from safetensors.torch import save_file,load_file
from peft import get_peft_model,LoraConfig,set_peft_model_state_dict
from objectives import teacher,assistant_logits,forward_kl
from runtime import base,frozen
from common import messages
import j1
def sig(named):
    h=hashlib.sha256()
    for n,p in named:
        h.update(n.encode());h.update(p.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()
def opt_sig(opt):
    h=hashlib.sha256()
    for i,state in sorted(opt.state_dict()['state'].items()):
        for k,v in sorted(state.items()):
            h.update(f'{i}/{k}'.encode());h.update(v.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()
def records_inputs(rec,tok,rows):
    i=rec['row']
    if rec['split']=='mechanical':
        c=ctrl()[i];q=c['question'];aa=[c['A'],c['B']]
    else:q=rows[i]['prompt'];aa=[rows[i]['response_1'],rows[i]['response_2']]
    texts=[j1.prompt_text(tok,q,a) for a in aa]
    ids=[tok.encode(t,add_special_tokens=True) for t in texts]
    assert [key(s) for s in texts]==[v['prompt_sha256'] for v in rec['views']]
    assert [digest(s) for s in ids]==[v['ids_sha256'] for v in rec['views']]
    return texts,ids
def logits(model,ids):
    x=torch.tensor([ids],device='cuda')
    return model(input_ids=x,use_cache=False,num_logits_to_keep=1).logits[0,-1]
def score(v,digits):
    vector=v.double();z=vector[digits]
    p=z.softmax(0);expected=(p*torch.arange(1,6,dtype=torch.float64,device=v.device)).sum()
    mass=(z.logsumexp(0)-vector.logsumexp(0)).exp()
    return expected,mass,p
def baseline(m,tok,entries,rows,digits):
    start=time.time();records=[];repeat=False
    for rec in entries:
        if rec['split']=='train':continue
        texts,ids=records_inputs(rec,tok,rows);rname=rec['split']+'-'+str(rec['row'])
        path=OUT/'raw/B0'/rname;path.mkdir(parents=True,exist_ok=True)
        cells=[];vecs={}
        with torch.inference_mode():
            for i,(text,seq) in enumerate(zip(texts,ids)):
                v=logits(m,seq);s,z,p=score(v,digits)
                native=j1.read_logits(v,digits);assert abs(native['expected']-s.item())<1e-12 and abs(native['Z']-z.item())<1e-12
                assert math.isfinite(z.item()) and 0<z.item()<=1+1e-12 and 1<=s.item()<=5+1e-12
                cells.append(dict(candidate=i,source_reference=dict(split=rec["split"],row=rec["row"],candidate=i),token_count=len(seq),ids_sha256=digest(seq),prompt_sha256=key(text),score=s.item(),z=z.item(),prob=p.tolist(),digit_logits=v[digits].tolist()))
                vecs[str(i)]=v.detach().cpu().contiguous()
            if not repeat:
                for i in (1,0):
                    assert torch.equal(vecs[str(i)],logits(m,ids[i]).cpu())
                # The peer replacement cannot alter this forward or even its serialized input.
                q=rows[rec['row']]['prompt'];a=[rows[rec['row']]['response_1'],rows[rec['row']]['response_2']]
                for i in (0,1):
                    edited=list(a);edited[1-i]='__independence_canary__'
                    assert j1.prompt_text(tok,q,edited[i])==texts[i]
                repeat=True
        target=path/'last.safetensors';save_file(vecs,str(target));ss=[x['score'] for x in cells]
        pred=0 if ss[0]>ss[1] else 1 if ss[1]>ss[0] else None
        recout=dict(row=rec['row'],split=rec['split'],winner=rec['winner'],cells=cells,digits=digits,logits_sha256=sha(target))
        put(path/'receipt.json',recout)
        records.append(dict(row=rec['row'],split=rec['split'],winner=rec['winner'],prediction=pred,correct=pred==rec['winner'],mass=[x['z'] for x in cells],receipt_sha256=sha(path/'receipt.json')))
        n=len(records)
        if n%10==0:update('B0 frozen baseline',n,294,(time.time()-start)/n*(294-n))
    put('preflight/B0.json',dict(rows=records,repeat_exact=repeat,peer_replacement_invariant=True,scientific_gate_applied=False,raw_dirs=588,wall_s=time.time()-start))
def replay_input(pos,rmeta,tok,rows):
    p=OLD/'replay'/f'{pos:04}.json';assert sha(p)==rmeta['receipt_sha256']
    r=load(p);assert r['status']=='natural_stop'
    ids=messages(tok,rows[r['row']],'replay');assert digest(ids)==r['prefix_ids_sha256'] and r['answer_ids'][-1]==tok.eos_token_id
    return ids+r['answer_ids'],len(ids)
def gradnorm(params):
    return math.sqrt(sum(p.grad.detach().double().square().sum().item() for p in params if p.grad is not None))
def smoke(m,tok,entries,rows,digits,mode):
    m.config.use_cache=False;m.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    if mode=='smoke':
        assert not (OUT/'preflight/smoke-update-intent.json').exists()
        replay0=load(SR/'inputs/replay.json');p0=replay0['block_positions'][0]
        natural0=next(v for v in replay0['natural'] if v['position']==p0)
        seq0,n0=replay_input(p0,natural0,tok,rows)
        with torch.no_grad():bare=assistant_logits(m,seq0,n0).cpu()
    model=get_peft_model(m,LoraConfig(r=16,lora_alpha=32,lora_dropout=0,target_modules=['q_proj','v_proj'],bias='none',task_type='CAUSAL_LM')).train()
    named=[(n,p) for n,p in model.named_parameters() if p.requires_grad];params=[p for n,p in named];versions={n:p._version for n,p in model.named_parameters() if not p.requires_grad}
    assert len(named)==128 and sum(p.numel() for p in params)==6815744 and all(('lora_' in n)==p.requires_grad for n,p in model.named_parameters())
    sf=sig(named);assert sf==load(ENG/'judge-continuous-20261123/preflight/gpu.json')['adapter_sha256_before_after']
    opt=torch.optim.AdamW(params,lr=5e-5,betas=(.9,.999),eps=1e-8,weight_decay=.01)
    replay=load(SR/'inputs/replay.json');bypos={r['position']:r for r in replay['natural']};pos=replay['block_positions'][0]
    seq,npre=replay_input(pos,bypos[pos],tok,rows);cp=OUT/'preflight/disposable-step1'
    ids1=records_inputs(entries[0],tok,rows)[1]
    if mode=='restore':
        r=load(OUT/'preflight/smoke.json')
        for n,h in r['checkpoint_files'].items():assert sha(cp/n)==h
        with torch.no_grad():set_peft_model_state_dict(model,load_file(str(cp/'adapter_model.safetensors')))
        state=torch.load(cp/'optimizer.pt',map_location='cpu',weights_only=True);opt.load_state_dict(state['optimizer'])
        torch.set_rng_state(state['cpu_rng']);torch.cuda.set_rng_state(state['cuda_rng'])
        assert torch.equal(torch.get_rng_state(),state['cpu_rng']) and torch.equal(torch.cuda.get_rng_state(),state['cuda_rng'])
        assert state['next_rows']==[v['row'] for v in entries[4:8]] and state['next_replay']==replay['block_positions'][1] and state['step']==1
        assert opt_sig(opt)==r['optimizer_sha256'] and sig(named)==r['adapter_after']
        with torch.no_grad():
            vv=load_file(str(cp/'reference.safetensors'))
            assert torch.equal(vv['last'],logits(model,ids1[0]).cpu()) and torch.equal(vv['replay'],assistant_logits(model,seq,npre).cpu())
        put('preflight/restore.json',dict(verified=True,fresh_pid=os.getpid(),origin_pid=r['pid'],optimizer_exact=True,adapter_exact=True,rng_exact=True,next_rows_exact=True,replay_exact=True,reference_last_vocab_exact=True,optimizer_steps_in_process=0));return
    update('disposable stress and mixed step',0,1)
    t=teacher(model,seq,npre);s=assistant_logits(model,seq,npre);assert torch.equal(t,s.detach()) and not t.requires_grad
    assert torch.equal(t.cpu(),bare) and all(torch.count_nonzero(p).item()==0 for n,p in named if 'lora_B' in n)
    kl0=forward_kl(t,s);assert kl0.item()==0.;kl0.backward();assert gradnorm(params)<1e-9
    del kl0,t,s;opt.zero_grad(set_to_none=True)
    stress=[];assets=load(OUT/'preflight/assets.json')
    for tag in ('train','public'):
        rec=next(r for r in entries if r['split']==tag and r['row']==assets['longest'][tag]['row'])
        ids=records_inputs(rec,tok,rows)[1];torch.cuda.reset_peak_memory_stats()
        sc=[score(logits(model,x),digits)[0] for x in ids]
        # Shape witness only; no update. No preference label is read here.
        (sc[0]-sc[1]).backward();norm=gradnorm(params);assert math.isfinite(norm)
        stress.append(dict(tag=tag,row=rec['row'],both_contexts=list(map(len,ids)),grad_norm=norm,peak_GiB=torch.cuda.max_memory_allocated()/2**30,peak_reserved_GiB=torch.cuda.max_memory_reserved()/2**30))
        opt.zero_grad(set_to_none=True);del sc;gc.collect()
    for i in sorted({max(bypos,key=lambda k:bypos[k]['prefix_tokens']+bypos[k]['answer_tokens']),max(bypos,key=lambda k:bypos[k]['answer_tokens'])}):
        ids,n=replay_input(i,bypos[i],tok,rows);torch.cuda.reset_peak_memory_stats()
        tt=teacher(model,ids,n);ss=assistant_logits(model,ids,n);kk=forward_kl(tt,ss);assert kk.item()==0;kk.backward();assert gradnorm(params)<1e-9
        stress.append(dict(tag='replay',position=i,tokens=len(ids),targets=len(ids)-n,peak_GiB=torch.cuda.max_memory_allocated()/2**30,peak_reserved_GiB=torch.cuda.max_memory_reserved()/2**30))
        del kk,ss,tt;opt.zero_grad(set_to_none=True)
    vals=[];parts=[];curve=[];torch.cuda.synchronize();block_start=time.monotonic()
    for rec in entries[:4]:
        assert rec['split']=='train' and rec['row'] in (7108,866,5124,597)
        ids=records_inputs(rec,tok,rows)[1];w=rec['winner']
        ss=[score(logits(model,x),digits)[0] for x in ids];margin=ss[w]-ss[1-w];loss=fn.softplus(-margin);inv=fn.softplus(margin)
        if not vals:
            dl=torch.autograd.grad(loss,margin,retain_graph=True)[0].item();dr=torch.autograd.grad(inv,margin,retain_graph=True)[0].item()
            assert dl<0<dr
            for sc in ss:
                g=torch.autograd.grad(sc,params,retain_graph=True)
                norm=math.sqrt(sum(v.double().square().sum().item() for v in g));assert norm>0 and math.isfinite(norm);parts.append(norm)
            curve=[dl,dr]
        weight=float(Fraction(*rec['weight']));coef=.8*weight/4
        (coef*loss).backward()
        vals.append(dict(row=rec['row'],winner=w,score=[sc.item() for sc in ss],weight=rec['weight'],bt=loss.item(),weighted=coef*loss.item()))
        del ss,margin,loss,inv
    t=teacher(model,seq,npre);s=assistant_logits(model,seq,npre);kl=forward_kl(t,s);assert kl.item()==0;(.2*kl).backward();del t,s,kl
    gclip=torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True).item();assert gclip>0
    put('preflight/smoke-update-intent.json',dict(pid=os.getpid(),formal=False,step=1))
    opt.step();torch.cuda.synchronize();block_seconds=time.monotonic()-block_start
    put('preflight/smoke-update-applied.json',dict(pid=os.getpid(),formal=False,step=1))
    assert len(opt.state)==len(params) and all(x['step'].item()==1 for x in opt.state.values())
    opt.zero_grad(set_to_none=True)
    assert all(not p.requires_grad and p.grad is None and p._version==versions[n] for n,p in model.named_parameters() if n in versions)
    sh=sig(named);assert sf!=sh
    cp.mkdir(exist_ok=True);model.save_pretrained(str(cp),safe_serialization=True,save_embedding_layers=False)
    with torch.no_grad():
        a=assistant_logits(model,seq,npre);t=teacher(model,seq,npre);k=forward_kl(t,a).item()
        assert torch.equal(t.cpu(),bare)
        save_file(dict(bare_B0=bare.contiguous()),str(cp/'teacher.safetensors'))
        assert math.isfinite(k) and k>=0
        sv=logits(model,ids1[0]);save_file(dict(last=sv.cpu().contiguous(),replay=a.cpu().contiguous()),str(cp/'reference.safetensors'))
    torch.save(dict(step=1,optimizer=opt.state_dict(),cpu_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state(),next_rows=[v['row'] for v in entries[4:8]],next_replay=replay['block_positions'][1]),cp/'optimizer.pt')
    put('preflight/smoke.json',dict(passed=True,pid=os.getpid(),seed=20261123,adapter_initial=sf,adapter_after=sh,optimizer_sha256=opt_sig(opt),branch_grad_norms=parts,margin_grad_correct_and_reversed=curve,rows=vals,mixed_loss=sum(v['weighted'] for v in vals),initial_KL=0.,after_KL=k,mixed_block_seconds=block_seconds,post_teacher_unchanged=True,initial_LoRA_B_zero=True,clip_norm_before=gclip,base_versions_unchanged=len(versions),stress=stress,checkpoint_files={n:sha(cp/n) for n in ('adapter_model.safetensors','adapter_config.json','optimizer.pt','reference.safetensors','teacher.safetensors')},disposable_steps=1,formal_steps=0))
def main(mode):
    assets=load(OUT/'preflight/assets.json');assert assets['context_within_protocol']
    assert sha(OUT/'locks/candidates.json')==assets['candidate_manifest_sha256']
    frozen();m,t=base();rows,_=data();entries=load(OUT/'locks/candidates.json')
    if mode=='baseline':baseline(m,t,entries,rows,assets['digits'])
    else:smoke(m,t,entries,rows,assets['digits'],mode)
if __name__=='__main__':main(sys.argv[1])
