"""One fixed schedule. Excluded slots are skipped before token or model access."""
import os
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_common import *
stage=sys.argv[1]
assert stage in ('smoke','formal')
guard(stage)
from gpu import logits,score,records_inputs,replay_input,sig,opt_sig
from objectives import teacher,assistant_logits,forward_kl
from runtime import base,frozen
from peft import LoraConfig,get_peft_model,set_peft_model_state_dict
from safetensors.torch import save_file,load_file
import torch
import torch.nn.functional as F
from fractions import Fraction

def checkpoint(model,opt,step,bound,blocks):
    parent=OUT/'formal/checkpoints';parent.mkdir(exist_ok=True,parents=True)
    dest=parent/f'{step:04}';tmp=parent/('pending-'+str(os.getpid())+'-'+str(step))
    tmp.mkdir()
    model.save_pretrained(str(tmp),safe_serialization=True,save_embedding_layers=False)
    torch.save(dict(optimizer=opt.state_dict(),rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state(),step=step,
                    next_block=blocks[step] if step<len(blocks) else None),tmp/'state.pt')
    files={f:sha(tmp/f) for f in ('adapter_model.safetensors','adapter_config.json','state.pt')}
    put(tmp/'commit.json',dict(step=step,binding=bound,files=files))
    tmp.rename(dest)
    return files

def main():
    bound=binding();frozen()
    entries,rows,blocks,digits=frozen_data()
    replay=load(SR/'inputs/replay.json');rmap={e['position']:e for e in replay['natural']}
    if stage=='formal':
        sm=load(OUT/'preflight/masked-smoke.json')
        assert sm['passed'] and sm['binding']==bound
    m,t=base()
    m.config.use_cache=False
    m.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    model=get_peft_model(m,LoraConfig(r=16,lora_alpha=32,lora_dropout=0,target_modules=['q_proj','v_proj'],bias='none',task_type='CAUSAL_LM')).train()
    named=[(n,p) for n,p in model.named_parameters() if p.requires_grad]
    params=[p for _,p in named];base_versions=[(p,p._version) for p in model.parameters() if not p.requires_grad]
    initial=sig(named);assert initial==load(PARENT/'preflight/smoke.json')['adapter_initial']
    assert len(named)==128 and sum(p.numel() for p in params)==6815744 and all('lora_' in n for n,_ in named)
    opt=torch.optim.AdamW(params,lr=5e-5,betas=(.9,.999),eps=1e-8,weight_decay=.01)
    roots=OUT/'formal/checkpoints';origin=0
    if stage=='formal':
        dest=OUT/'formal/initialization.json'
        if not dest.exists():put(dest,dict(binding=bound,seed=20261123,initial_sha256=initial,formal_fit_id='singlecal-amended-1',started=time.time(),script_sha256=sha(Path(__file__))))
        assert load(dest)['initial_sha256']==initial and load(dest)['binding']==bound
        complete=sorted(p for p in roots.glob('[0-9][0-9][0-9][0-9]') if (p/'commit.json').exists())
        if complete:
            cp=complete[-1];commit=load(cp/'commit.json')
            assert commit['binding']==bound and all(sha(cp/k)==v for k,v in commit['files'].items())
            set_peft_model_state_dict(model,load_file(str(cp/'adapter_model.safetensors')))
            st=torch.load(cp/'state.pt',map_location='cpu',weights_only=True);origin=st['step']
            assert commit['step']==origin and st['next_block']==(blocks[origin] if origin<len(blocks) else None)
            opt.load_state_dict(st['optimizer']);torch.set_rng_state(st['rng']);torch.cuda.set_rng_state(st['cuda_rng'])
    if stage=='formal' and origin:
        # A forced yield can interrupt an uncommitted block. The state and next
        # cursor in the last checkpoint are authoritative. Keep partial evidence.
        steps_dir=OUT/'formal/steps'
        uncommitted=sorted(p for p in steps_dir.glob('[0-9][0-9][0-9][0-9]') if int(p.name)>origin)
        if uncommitted:
            archive=OUT/'formal/interrupted'/str(time.time_ns())
            archive.mkdir(parents=True)
            for p in uncommitted:p.rename(archive/p.name)
            put(archive/'recovery.json',dict(durable_step=origin,archived_steps=[int(p.name) for p in uncommitted],
                reason='external resource interruption',restored_cursor=origin+1,formal_fit_id='singlecal-amended-1'))
    target_steps=[next(b for b in blocks if any(not e['mask'] for e in b['pairs']))] if stage=='smoke' else blocks[origin:]
    start=time.time()
    for local,block in enumerate(target_steps,1):
        step=block['step']
        assert block['denominator']==4 and len(block['pairs'])==4
        opt.zero_grad(set_to_none=True)
        vecs={};terms=[];count=0
        for slot,entry in enumerate(block['pairs']):
            rec=entries[entry['position']]
            assert entry['position']==(step-1)*4+slot and rec['row']==entry['row'] and entry['weight']==rec['weight']
            if not entry['mask']:
                terms.append(dict(row=entry['row'],position=entry['position'],mask=0,weight=entry['weight'],forwards=0,gradient_contribution=0))
                continue
            assert entry['mask']==1
            ids=records_inputs(rec,t,rows)[1]
            vv=[logits(model,x) for x in ids]
            scalars=[score(v,digits) for v in vv]
            w=rec['winner'];margin=scalars[w][0]-scalars[1-w][0]
            loss=F.softplus(-margin);coef=.8*float(Fraction(*entry['weight']))/4
            assert torch.isfinite(loss)
            (loss*coef).backward()
            for k,v in enumerate(vv):vecs[f'{slot}-{k}']=v.detach().cpu().contiguous()
            terms.append(dict(row=entry['row'],position=entry['position'],mask=1,weight=entry['weight'],winner=w,forwards=2,
                    scores=[a[0].item() for a in scalars],Z=[a[1].item() for a in scalars],digit_logits=[v[digits].tolist() for v in vv],
                    prompt_sha256=[v['prompt_sha256'] for v in rec['views']],BT=loss.item(),total_loss_term=loss.item()*coef))
            count+=2;del scalars,margin,loss,vv
        pos=block['replay_position'];assert pos==replay['block_positions'][step-1]
        seq,nprefix=replay_input(pos,rmap[pos],t,rows);tt=teacher(model,seq,nprefix);ss=assistant_logits(model,seq,nprefix)
        kl=forward_kl(tt,ss);kl_value=kl.item()
        if stage=='smoke' or step==1:assert torch.equal(tt,ss.detach()) and kl_value==0
        assert torch.isfinite(kl) and kl_value>=-1e-12
        (.2*kl).backward();del tt,ss,kl
        norm=torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True).item()
        opt.step()
        assert all(p.grad is None and p._version==version for p,version in base_versions)
        location=OUT/('preflight' if stage=='smoke' else 'formal/steps')/f'{step:04}'
        location.mkdir(exist_ok=True,parents=True)
        raw=location/'last.safetensors'
        if raw.exists():
            # Resume from last durable checkpoint: replay of a partial block must be bit-identical.
            prior=load_file(str(raw));assert set(prior)==set(vecs) and all(torch.equal(v,prior[k]) for k,v in vecs.items())
        else:
            temp=raw.with_suffix('.pending');save_file(vecs,str(temp));temp.replace(raw)
        total=sum(v.get('total_loss_term',0) for v in terms)+.2*kl_value
        result=dict(step=step,rows=terms,denominator=4,replay_position=pos,replay_sha256=rmap[pos]['receipt_sha256'],replay_targets=len(seq)-nprefix,
                    KL=kl_value,mixed_loss=total,preclip_norm=norm,forwards=count,raw_last_sha256=sha(raw))
        if (location/'receipt.json').exists():assert load(location/'receipt.json')==result
        put(location/'receipt.json',result)
        if stage=='smoke':
            masked=[i for i,x in enumerate(terms) if x['mask']==0]
            assert len(masked)==1 and terms[masked[0]]['row']==2045 and count==6
            # Independent differentiable witness: derivative of every masked chosen/rejected
            # score is exactly zero and all retained gradients keep the original divisor.
            surrogate=torch.tensor([[3.,4.] if v['mask']==0 else v['scores'] for v in terms],dtype=torch.float64,requires_grad=True)
            weights=torch.tensor([float(Fraction(*v['weight'])) for v in terms],dtype=torch.float64)
            mask=torch.tensor([v['mask'] for v in terms],dtype=torch.float64)
            winners=[entries[v['position']]['winner'] for v in terms]
            margins=torch.stack([s[w]-s[1-w] for s,w in zip(surrogate,winners)])
            ref=.8*(mask*weights*F.softplus(-margins)).sum()/4;ref.backward()
            assert abs(ref.item()+.2*kl_value-total)<1e-12 and torch.count_nonzero(surrogate.grad[masked])==0
            assert all(surrogate.grad[i,0]!=0 for i in range(4) if i not in masked)
            assert sig(named)!=initial and norm>0
            put('preflight/masked-smoke.json',dict(passed=True,binding=bound,disposable_steps=1,formal_steps=0,
                block=step,mask_slots=masked,candidate_forwards=count,replay_position=pos,KL=kl_value,coefficient=.2,denominator=4,
                reference_loss=ref.item(),actual_loss=total,score_gradients=surrogate.grad.tolist(),original_B0_initial_sha256=initial,
                peak_allocated_GiB=torch.cuda.max_memory_allocated()/2**30,peak_reserved_GiB=torch.cuda.max_memory_reserved()/2**30,seconds=time.time()-start))
            return
        if step in (1,1277) or step%64==0:
            checkpoint(model,opt,step,bound,blocks)
        if step==1 or step%5==0 or step==1277:
            progress('formal',step,1277,start-(origin*(time.time()-start)/local),'fixed-schedule fit')
        if step%32==0:print('step',step,'runtime_s',round(time.time()-start,2),flush=True)
    done=load(roots/'1277/commit.json')
    put('formal/fit.json',dict(completed=True,binding=bound,candidate_step=1277,formal_fits=1,adapter_sha256=done['files']['adapter_model.safetensors']))
if __name__=='__main__':main()

