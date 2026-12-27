"""One mixed real block, non-updating long rehearsals, and a separate restore process."""
import gc
import os
import platform
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT,B,OLD,W,load,dump,pin,seal,sha,isolate,progress
from tensor_checks import signature,result_grads,check_base,opt_fingerprint,seal_tensors
from render import read_view
from objectives import assistant_logits,ce,teacher,forward_kl
from runtime import base,frozen,messages,digest
from common import read_rows
from peft import LoraConfig,get_peft_model,set_peft_model_state_dict
from safetensors.torch import load_file
import torch

def memory():
    free,total=torch.cuda.mem_get_info()
    return dict(allocated_peak_bytes=torch.cuda.max_memory_allocated(),reserved_peak_bytes=torch.cuda.max_memory_reserved(),
                device_free_bytes=free,device_total_bytes=total)

def timing_start():
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    return time.monotonic()

def elapsed(start):
    torch.cuda.synchronize()
    return time.monotonic()-start

def run(mode):
    isolate();frozen()
    prev=OUT.parent/'preflight'
    conf=load(OUT/'inputs/config.json')
    for path,ref in load(OUT/'inputs/execution.json')['sources'].items():pin(path,ref)
    long=load(OUT/'inputs/longest.json');small=load(prev/'inputs/pairs.json')
    block=[long,*small[:3]]
    assert len({r['pair'] for r in block})==4
    rp=load(prev/'inputs/replay.json')
    m,tok=base();assert m.config.max_position_embeddings==131072
    m.config.use_cache=False
    m.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    lc=conf['shared_adapter']
    model=get_peft_model(m,LoraConfig(r=lc['rank'],lora_alpha=lc['alpha'],lora_dropout=lc['dropout'],
         target_modules=lc['target_modules'],bias=lc['bias'],task_type=lc['task_type']));model.train()
    named=[(n,p) for n,p in model.named_parameters() if p.requires_grad]
    assert all(p.requires_grad==('lora_' in n) for n,p in model.named_parameters())
    assert len(named)==128 and sum(p.numel() for _,p in named)==6815744
    base_versions={n:p._version for n,p in model.named_parameters() if not p.requires_grad}
    init=signature(named);assert init==load(W/'preflight/gpu.json')['adapter_sha256_before_after']
    params=[p for _,p in named]
    opt=torch.optim.AdamW(params,lr=conf['lr'],betas=tuple(conf['betas']),eps=conf['eps'],weight_decay=conf['weight_decay'])
    raw=OUT/'raw'; ckpt=OUT/'smoke/checkpoint-0001'
    longseq=[read_view(tok,v) for v in long['views']]
    for v,(prefix,seq) in zip(long['views'],longseq):
        assert digest(prefix)==v['prefix_ids_sha256'] and len(seq)==v['tokens']<=11264
    def gradients():return {n:p.grad for n,p in named}
    def replay_input():
        e=rp['natural'][0];assert e['position']==rp['block_positions'][0]
        f=OLD/'replay'/f"{e['position']:04}.json";pin(f,e['receipt_sha256'])
        r=load(f);p=messages(tok,read_rows()[r['row']],'replay')
        assert r['status']=='natural_stop' and digest(p)==r['prefix_ids_sha256'] and r['answer_ids'][-1]==tok.eos_token_id
        return p+r['answer_ids'],len(p)
    replay,npref=replay_input()
    cursor=dict(block=1,next_smoke_rows=[r['pair'] for r in small[3:7]],next_replay_position=rp['block_positions'][1],
                plan=sha(OUT/'inputs/execution.json'))
    def long_measure(tag,save,baseline=None):
        results=[]
        for j,(prefix,seq) in enumerate(longseq):
            order=('AB','BA')[j];progress(mode+'_'+tag+'_'+order)
            opt.zero_grad(set_to_none=True)
            start=timing_start()
            loss,logits=ce(model,seq,len(prefix));logits.retain_grad();loss.backward()
            wall=elapsed(start);mem=memory();g=result_grads(named);assert torch.isfinite(loss).item() and g['norm']>0
            check_base(model,base_versions)
            artifact=dict(logits=logits,logit_gradient=logits.grad,targets=torch.tensor(seq[len(prefix):]))
            if save:
                seal_tensors(raw/f'{tag}-{order}.safetensors',artifact)
                seal_tensors(raw/f'{tag}-{order}-lora.safetensors',gradients())
            else:
                ref=load_file(str(raw/f'{baseline}-{order}.safetensors'))
                for n,t in artifact.items():assert torch.equal(t.detach().cpu(),ref[n]),(order,n)
                ref=load_file(str(raw/f'{baseline}-{order}-lora.safetensors'))
                assert all(torch.equal(p.grad.cpu(),ref[n]) for n,p in named),order
            results.append(dict(order=order,tokens=len(seq),supervised=len(seq)-len(prefix),CE=loss.item(),gradient=g,
                             seconds=wall,forward_backward_input_tokens_per_second=(len(seq)-1)/wall,**mem))
            del loss,logits,artifact
        opt.zero_grad(set_to_none=True)
        return results
    if mode=='restore':
        receipt=load(OUT/'checks/smoke-step.json')
        for f,h in receipt['checkpoint_files'].items():pin(ckpt/f,h)
        with torch.no_grad():set_peft_model_state_dict(model,load_file(str(ckpt/'adapter_model.safetensors')))
        state=torch.load(ckpt/'optimizer.pt',map_location='cpu',weights_only=True)
        opt.load_state_dict(state['optimizer']);torch.set_rng_state(state['cpu']);torch.cuda.set_rng_state(state['cuda'])
        assert signature(named)==receipt['adapter_after'] and opt_fingerprint(opt)==receipt['optimizer_sha256']
        assert all(s['step'].item()==1 for s in opt.state.values()) and state['cursor']==cursor
        assert torch.equal(torch.get_rng_state(),state['cpu']) and torch.equal(torch.cuda.get_rng_state(),state['cuda'])
        readings=long_measure('restore',False,'post')
        with torch.no_grad():
            repl=assistant_logits(model,replay,npref).cpu()
        assert torch.equal(repl,load_file(str(raw/'replay.safetensors'))['student_after'])
        check_base(model,base_versions)
        dump(OUT/'checks/recovery.json',dict(passed=True,reads=readings,adapter_exact=True,optimizer_exact=True,
              cpu_cuda_rng_exact=True,cursor_exact=True,cursor=cursor,long_logits_and_gradients_bitwise_exact_AB_BA=True,
              replay_logits_bitwise_equal=True,additional_optimizer_steps=0,optimizer_states=len(opt.state),**memory()))
        return
    assert mode=='step' and not ckpt.exists()
    start_views=long_measure('initial',True)
    assert signature(named)==init
    stats=[];total_tokens=0;compute=0
    block_start=time.monotonic()
    for r in block:
        for view in r['views']:
            p,seq=read_view(tok,view);assert digest(p)==view['prefix_ids_sha256']
            start=timing_start()
            value,logits=ce(model,seq,len(p));(.8/8*value).backward()
            wall=elapsed(start);compute+=wall;total_tokens+=len(seq)-1
            assert torch.isfinite(value).item() and torch.isfinite(logits).all().item()
            index=len(stats)
            stats.append(dict(pair=r['pair'],flip=view['flip'],tokens=len(seq),CE=value.item(),grad_norm_so_far=result_grads(named)['norm'],
                              compute_seconds=wall,**memory()))
            seal_tensors(raw/f'mixed-{index}.safetensors',dict(logits=logits,targets=torch.tensor(seq[len(p):])))
            del value,logits
    start=timing_start()
    target=teacher(model,replay,npref);student=assistant_logits(model,replay,npref)
    assert not target.requires_grad and torch.equal(target,student.detach())
    kl=forward_kl(target,student);(.2*kl).backward();assert kl.item()==0
    replay_wall=elapsed(start);compute+=replay_wall
    replay_stats=memory()
    teacher_cpu=target.cpu();student_cpu=student.detach().cpu()
    del target,student,kl
    before=result_grads(named);assert before['norm']>0
    seal_tensors(raw/'mixed-unclipped-lora.safetensors',gradients())
    seal(OUT/'smoke/update-intent.json',dict(pid=os.getpid(),step=1,formal=False,at=time.time()))
    start=timing_start()
    clipped=torch.nn.utils.clip_grad_norm_(params,conf['clip_grad_norm'],error_if_nonfinite=True).item()
    opt.step()
    update_wall=elapsed(start)
    update_mem=memory()
    dump(OUT/'smoke/update-applied.json',dict(step=1,formal=False,at=time.time()))
    assert len(opt.state)==128 and all(s['step'].item()==1 for s in opt.state.values())
    check_base(model,base_versions);changed=signature(named);assert changed!=init
    opt.zero_grad(set_to_none=True);mixed_wall=time.monotonic()-block_start
    start=timing_start()
    staging=ckpt.with_name('pending-'+str(os.getpid()));staging.mkdir()
    model.save_pretrained(str(staging),safe_serialization=True,save_embedding_layers=False)
    torch.save(dict(optimizer=opt.state_dict(),cursor=cursor,cpu=torch.get_rng_state(),cuda=torch.cuda.get_rng_state()),staging/'optimizer.pt')
    os.replace(staging,ckpt);checkpoint_seconds=elapsed(start);ckmem=memory()
    post_views=long_measure('post',True)
    with torch.no_grad():
        ref_again=teacher(model,replay,npref);after=assistant_logits(model,replay,npref)
        assert torch.equal(ref_again.cpu(),teacher_cpu)
        post_kl=forward_kl(ref_again,after).item();assert post_kl>0
        seal_tensors(raw/'replay.safetensors',dict(reference=teacher_cpu,student_before=student_cpu,student_after=after))
    check_base(model,base_versions)
    dump(OUT/'checks/smoke-step.json',dict(passed=True,initial=start_views,post=post_views,mixed=stats,
        initial_replay_KL=0.,post_replay_KL=post_kl,initial_adapter=init,adapter_after=changed,optimizer_sha256=opt_fingerprint(opt),
        base_frozen_verified_tensors=len(base_versions),grad_tensors=len(named),trainable_parameter_count=sum(p.numel() for p in params),
        preclip_gradient=before,clip_reported_norm=clipped,mixed_compute_seconds=compute+update_wall,mixed_wall_including_evidence_io=mixed_wall,
        mixed_input_tokens=sum(s['tokens']-1 for s in stats)+len(replay)-1,replay_input_tokens=len(replay)-1,
        mixed_input_tokens_per_compute_second=(total_tokens+len(replay)-1)/(compute+update_wall),replay_memory=replay_stats,
        update_memory=update_mem,checkpoint_memory=ckmem,checkpoint_seconds=checkpoint_seconds,replay_positions=len(replay)-npref,
        checkpoint_files={f.name:sha(f) for f in sorted(ckpt.iterdir()) if f.is_file()},
        raw_sha256={f.name:sha(f) for f in raw.glob('*.safetensors')},optimizer_states=len(opt.state),
        model_position_capacity=m.config.max_position_embeddings,cursor=cursor,gpu_uuid=os.environ['CUDA_VISIBLE_DEVICES'],node=platform.node(),
        torch_version=str(torch.__version__),cuda=torch.version.cuda,disposable_steps=1,formal_steps=0))
if __name__=='__main__':
    try:run(sys.argv[1])
    except BaseException as err:
        if torch.cuda.is_initialized():
            dump(OUT/'checks'/('failure-'+sys.argv[1]+'.json'),dict(error=repr(err),progress=load(OUT/'progress.json'),**memory()))
        raise
