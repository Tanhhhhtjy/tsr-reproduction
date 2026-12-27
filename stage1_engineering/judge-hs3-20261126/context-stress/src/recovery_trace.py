"""Quantify native backward repeatability with identical checkpoint, cursor, RNG and input. No update."""
from pathlib import Path
import sys,time,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from smoke import *
def trace():
    isolate();frozen()
    c=load(OUT/'inputs/config.json');saved=load(OUT/'checks/smoke-step.json')
    for f,h in load(OUT/'inputs/execution.json')['sources'].items():pin(f,h)
    ck=OUT/'smoke/checkpoint-0001';raw=OUT/'raw'
    for f,h in saved['checkpoint_files'].items():pin(ck/f,h)
    l=load(OUT/'inputs/longest.json')
    m,tok=base();m.config.use_cache=False;m.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    cfg=c['shared_adapter']
    model=get_peft_model(m,LoraConfig(r=cfg['rank'],lora_alpha=cfg['alpha'],lora_dropout=cfg['dropout'],target_modules=cfg['target_modules'],bias=cfg['bias'],task_type=cfg['task_type']));model.train()
    named=[(n,p) for n,p in model.named_parameters() if p.requires_grad]
    versions={n:p._version for n,p in model.named_parameters() if not p.requires_grad}
    assert signature(named)==saved['initial_adapter']
    with torch.no_grad():set_peft_model_state_dict(model,load_file(str(ck/'adapter_model.safetensors')))
    opt=torch.optim.AdamW([v for n,v in named],lr=c['lr'],betas=tuple(c['betas']),eps=c['eps'],weight_decay=c['weight_decay'])
    state=torch.load(ck/'optimizer.pt',map_location='cpu',weights_only=True);opt.load_state_dict(state['optimizer'])
    assert opt_fingerprint(opt)==saved['optimizer_sha256'] and signature(named)==saved['adapter_after']
    prev=OUT.parent/'preflight';smalls=load(prev/'inputs/pairs.json');replays=load(prev/'inputs/replay.json')
    assert state['cursor']==saved['cursor']==dict(block=1,next_smoke_rows=[r['pair'] for r in smalls[3:7]],next_replay_position=replays['block_positions'][1],plan=sha(OUT/'inputs/execution.json'))
    stats=[]
    for rep in range(2):
        for i,v in enumerate(l['views']):
            order=('AB','BA')[i];opt.zero_grad(set_to_none=True)
            p,seq=read_view(tok,v);assert digest(p)==v['prefix_ids_sha256']
            torch.set_rng_state(state['cpu']);torch.cuda.set_rng_state(state['cuda'])
            assert torch.equal(torch.get_rng_state(),state['cpu']) and torch.equal(torch.cuda.get_rng_state(),state['cuda'])
            start=timing_start();loss,z=ce(model,seq,len(p));z.retain_grad();loss.backward()
            wall=elapsed(start);mem=memory();g=result_grads(named);check_base(model,versions)
            orig=load_file(str(raw/f'post-{order}.safetensors'))
            same_z=torch.equal(z.detach().cpu(),orig['logits'])
            same_dz=torch.equal(z.grad.cpu(),orig['logit_gradient'])
            assert torch.equal(torch.tensor(seq[len(p):]),orig['targets'])
            seal_tensors(raw/f'restored-{rep}-{order}-lora.safetensors',{n:a.grad for n,a in named})
            seal_tensors(raw/f'restored-{rep}-{order}-native.safetensors',dict(logits=z,logit_gradient=z.grad))
            stats.append(dict(order=order,rep=rep,CE=loss.item(),original_logits_bitwise=same_z,original_output_gradient_bitwise=same_dz,
                   gradient=g,tokens=len(seq),seconds=wall,forward_backward_input_tokens_per_second=(len(seq)-1)/wall,**mem))
            del loss,z,orig
    r=replays['natural'][0];path=OLD/'replay'/f"{r['position']:04}.json";pin(path,r['receipt_sha256'])
    r=load(path);p=messages(tok,read_rows()[r['row']],'replay');assert digest(p)==r['prefix_ids_sha256']
    with torch.no_grad():z=assistant_logits(model,p+r['answer_ids'],len(p))
    replay_exact=torch.equal(z.cpu(),load_file(str(raw/'replay.safetensors'))['student_after'])
    assert signature(named)==saved['adapter_after'] and opt_fingerprint(opt)==saved['optimizer_sha256']
    dump(OUT/'checks/restore-trace.json',dict(passed=True,completed=True,reads=stats,checkpoint_verified=True,
        note='passed records successful trace collection. Numerical comparison is independent on CPU.',
        adapter_exact=True,optimizer_exact=True,cpu_cuda_rng_exact=True,cursor_exact=True,cursor=state['cursor'],
        replay_logits_bitwise_equal=replay_exact,additional_optimizer_steps=0,sdpa=model.config._attn_implementation,
        deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),uuid=os.environ['CUDA_VISIBLE_DEVICES'],**memory()))
if __name__=='__main__':trace()
