"""One disposable training block or a fresh-process checkpoint readback. No epoch loop."""
import gc,hashlib,math,platform,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import *
from render import read_view
from objectives import assistant_logits,ce,teacher,forward_kl
from runtime import base,digest,messages,frozen
from common import read_rows
from peft import LoraConfig,get_peft_model,set_peft_model_state_dict
from safetensors.torch import load_file,save_file
import torch
import torch.nn.functional as F

def signature(named):
    h=hashlib.sha256()
    for n,p in named:
        h.update(n.encode());h.update(p.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()
def result_grads(named):
    values=[p.grad for _,p in named]
    assert all(v is not None and torch.isfinite(v).all() for v in values)
    return dict(max_abs=max(v.abs().max().item() for v in values),norm=math.sqrt(sum(v.double().square().sum().item() for v in values)),tensors=len(values))
def check_base(model,versions):
    for n,p in model.named_parameters():
        if n in versions:assert not p.requires_grad and p.grad is None and p._version==versions[n],n
def opt_fingerprint(opt):
    h=hashlib.sha256()
    for i,st in sorted(opt.state_dict()['state'].items()):
        for k,v in sorted(st.items()):h.update(f'{i}/{k}'.encode());h.update(v.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()
def adjoint_unit():
    a=torch.tensor([[1.5,-.2,1.1],[.3,2.4,-4]],dtype=torch.float64,device='cuda')
    s=torch.tensor([[.3,.7,-1.5],[1.1,-.5,.9]],dtype=torch.float64,device='cuda',requires_grad=True)
    out=forward_kl(a,s);p=a.softmax(-1);q=s.softmax(-1)
    ref=F.kl_div(s.log_softmax(-1),p,reduction='batchmean')
    grad,=torch.autograd.grad(out,s);expected=(q-p)/len(s)
    torch.testing.assert_close(out,ref,atol=1e-14,rtol=0);torch.testing.assert_close(grad,expected,atol=1e-14,rtol=0)
    reverse=forward_kl(s.detach(),a)
    assert abs(out.item()-reverse.item())>.01
    return dict(forward=out.item(),reverse=reverse.item(),reference=ref.item(),max_abs_grad_delta=(grad-expected).abs().max().item())
def seal_tensors(path,obj):
    p=path.with_suffix('.partial');save_file({k:v.detach().cpu().contiguous() for k,v in obj.items()},str(p));os.replace(p,path)
def rehearsal(mode):
    assert mode in ('step','restore')
    isolate();frozen()
    pins=load(OUT/'inputs/execution.json');num=load(OUT/'inputs/numerics.json')
    for p,h in pins['sources'].items():pin(Path(p),h)
    assert load(OUT/'checks/source-integrity.json')['verified']
    cfg=load(B/'config.json');train=cfg['training_proposal'];args=cfg['shared_adapter'];data=load(OUT/'inputs/pairs.json');replays=load(OUT/'inputs/replay.json')
    rows=read_rows();m,tok=base();m.config.use_cache=False;m.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    def replay_entry(j):
        pos=j['position'];f=OLD/'replay'/f'{pos:04}.json';pin(f,j['receipt_sha256'])
        r=load(f);p=messages(tok,rows[r['row']],'replay')
        assert r['status']=='natural_stop' and r['answer_ids'][-1]==tok.eos_token_id and digest(p)==r['prefix_ids_sha256']
        return p+r['answer_ids'],len(p)
    seq,npref=replay_entry(replays['natural'][0])
    baseline=None
    if mode=='step':
        with torch.no_grad():baseline=assistant_logits(m,seq,npref).cpu()
    model=get_peft_model(m,LoraConfig(r=args['rank'],lora_alpha=args['alpha'],lora_dropout=args['dropout'],
        target_modules=args['target_modules'],bias=args['bias'],task_type=args['task_type']));model.train()
    names=[(n,p) for n,p in model.named_parameters() if p.requires_grad];params=[p for n,p in names]
    assert len(names)==128 and sum(p.numel() for p in params)==6815744
    assert all(('lora_' in n)==p.requires_grad for n,p in model.named_parameters())
    init=signature(names);assert init==load(W/'preflight/gpu.json')['adapter_sha256_before_after']
    versions={n:p._version for n,p in model.named_parameters() if not p.requires_grad}
    assert model.config.max_position_embeddings>=4096 and len(tok)==128256 and tok.eos_token_id==128001
    opt=torch.optim.AdamW(params,lr=train['lr'],betas=tuple(train['betas']),eps=train['eps'],weight_decay=train['weight_decay'])
    token_map=[tok.encode(' '+l,add_special_tokens=False) for l in 'AB'];assert all(len(v)==1 for v in token_map)
    labels=[l[0] for l in token_map];stepdir=OUT/'smoke/checkpoint-0001'
    torch.cuda.reset_peak_memory_stats()
    if mode=='restore':
        refs=load(OUT/'checks/smoke-step.json')
        for n,h in refs['checkpoint_files'].items():pin(stepdir/n,h)
        with torch.no_grad():set_peft_model_state_dict(model,load_file(str(stepdir/'adapter_model.safetensors')))
        state=torch.load(stepdir/'optimizer.pt',map_location='cpu',weights_only=True)
        opt.load_state_dict(state['optimizer']);torch.set_rng_state(state['cpu_rng']);torch.cuda.set_rng_state(state['gpu_rng'])
        assert state['next_block']==1 and state['next_rows']==[r['row'] for r in data[4:8]] and state['next_replay']==replays['block_positions'][1]
        assert state['execution']==sha(OUT/'inputs/execution.json') and signature(names)==refs['adapter_after'] and opt_fingerprint(opt)==refs['optimizer_fingerprint']
        assert opt.param_groups[0]['lr']==5e-5 and len(opt.state)==128 and all(s['step'].item()==1 for s in opt.state.values())
        assert torch.equal(torch.get_rng_state(),state['cpu_rng']) and torch.equal(torch.cuda.get_rng_state(),state['gpu_rng'])
        logits=assistant_logits(model,seq,npref).detach()
        expected=load_file(str(OUT/'raw/replay-step.safetensors'))['student_after']
        assert torch.equal(expected,logits.cpu())
        check_base(model,versions)
        dump(OUT/'checks/recovery.json',dict(passed=True,fresh_process=True,restored_model_exact=True,restored_optimizer_exact=True,
            cpu_cuda_rng_exact=True,next_schedule_cursor_exact=True,full_replay_logits_bitwise_equal=True,
            full_vocab=logits.shape[1],positions=logits.shape[0],optimizer_step=1,additional_optimizer_steps=0,fit_steps=0,
            checkpoint_files=refs['checkpoint_files'],peak_GiB=torch.cuda.max_memory_allocated()/2**30))
        return
    unit=adjoint_unit();start=time.monotonic()
    t=teacher(model,seq,npref);s=assistant_logits(model,seq,npref);s.retain_grad()
    assert torch.equal(t.cpu(),baseline) and torch.equal(s.detach(),t) and not t.requires_grad
    loss=forward_kl(t,s);loss.backward();g0=result_grads(names)
    g0['logit_gradient_max_abs']=s.grad.abs().max().item();g0['KL']=loss.item()
    assert abs(loss.item())<=num['initial_max_abs_KL'] and g0['max_abs']<=num['initial_max_abs_LoRA_gradient']
    assert g0['norm']<=num['initial_max_total_LoRA_grad_norm'] and g0['logit_gradient_max_abs']<=num['initial_max_abs_logit_gradient']
    artifact=dict(bare_B0=baseline,reference=t.cpu(),student_initial=s.detach().cpu())
    del t,s,loss;opt.zero_grad(set_to_none=True);gc.collect()
    # Non-updating shape probes for the largest actual CE context and the extremes of the cached replay schedule.
    stress=[]
    pair_entry=load(OUT/'inputs/stress.json');view=pair_entry['view']
    pref,yy=read_view(tok,view)
    value,logits=ce(model,yy,len(pref));value.backward();g=result_grads(names)
    stress.append(dict(mode='long real in-cap judge context, discarded gradient',row=pair_entry['row'],length=len(yy),grad_norm=g['norm'],peak_GiB=torch.cuda.max_memory_allocated()/2**30))
    del value,logits;opt.zero_grad(set_to_none=True)
    largest=max(load(OUT/'checks/data.json')['build']['longest_context'].values())
    if largest>len(yy):
        # Shape-only stress uses copies of training prefix tokens; zero held-out texts or labels on GPU.
        extra=largest-len(yy);fill=(pref*((extra+len(pref)-1)//len(pref)))[:extra]
        value,logits=ce(model,fill+yy,len(pref)+extra);value.backward();g=result_grads(names)
        stress.append(dict(mode='maximum both splits, train tokens only',shape_length=largest,grad_norm=g['norm'],peak_GiB=torch.cuda.max_memory_allocated()/2**30))
        del value,logits;opt.zero_grad(set_to_none=True)
    extremes={v['position']:v for v in (max(replays['natural'],key=lambda x:x['prefix_tokens']+x['answer_tokens']),max(replays['natural'],key=lambda x:x['answer_tokens']))}
    for v in extremes.values():
        yy,p=replay_entry(v);t=teacher(model,yy,p);s=assistant_logits(model,yy,p);value=forward_kl(t,s);value.backward()
        g=result_grads(names);assert abs(value.item())<=num['initial_max_abs_KL'] and g['norm']<=num['initial_max_total_LoRA_grad_norm']
        stress.append(dict(mode='replay extreme',position=v['position'],prefix_tokens=p,target_tokens=len(yy)-p,
            vocab_size=t.shape[1],KL=value.item(),grad_norm=g['norm'],peak_GiB=torch.cuda.max_memory_allocated()/2**30))
        del t,s,value;opt.zero_grad(set_to_none=True)
    check_base(model,versions);assert signature(names)==init
    terms=[];vectors={};block_start=time.monotonic()
    for entry in data[:4]:
        for v in entry['views']:
            pref,yy=read_view(tok,v)
            assert digest(pref)==v['prefix_ids_sha256'] and yy[len(pref):]==v['target_ids']
            value,logits=ce(model,yy,len(pref))
            assert logits.shape[0]==len(v['target_ids']) and v['answer_id']==yy[-2] and yy[-1]==tok.eos_token_id
            if not terms:
                with torch.no_grad():
                    # Independent full sequence shifted CE; every user/payload token is masked.
                    x=torch.tensor([yy[:-1]],device='cuda');all_logits=model(x,use_cache=False).logits[0].float()
                    gold=torch.tensor(yy[1:],device='cuda');gold[:len(pref)-1]=-100
                    assert (gold!=-100).sum().item()==len(v['target_ids'])
                    manual=F.cross_entropy(all_logits,gold,ignore_index=-100).item()
                assert abs(manual-value.item())<1e-5
                del all_logits
            coeff=.8/8
            vectors[f"{entry['row']}-"+('BA' if v['flip'] else 'AB')]=logits.detach().cpu()
            terms.append(dict(row=entry['row'],flip=v['flip'],mean_ce=value.item(),weight=1,coefficient=coeff,
                prefix_sha256=digest(pref),target_ids=v['target_ids'],target_tokens=len(v['target_ids']),answer_logits=logits[-2,labels].detach().cpu().tolist(),eos_id=yy[-1]))
            (coeff*value).backward()
            del logits,value
    t=teacher(model,seq,npref);s=assistant_logits(model,seq,npref);kl=forward_kl(t,s);(.2*kl).backward()
    before_norm=result_grads(names)
    assert before_norm['norm']>0 and abs(kl.item())<=num['initial_max_abs_KL']
    clip=torch.nn.utils.clip_grad_norm_(params,train['clip_grad_norm'],error_if_nonfinite=True).item()
    check_base(model,versions)
    seal(OUT/'smoke/update-intent.json',dict(pid=os.getpid(),time=time.time(),block=0,formal=False))
    # Restore test vector is independent of every target, example and gradient.
    # Discard all data gradients. Only the deterministic tensor-index sentinel touches the scratch copy.
    opt.zero_grad(set_to_none=True)
    for sentinel_index,(_,parameter) in enumerate(names):
        parameter.grad=torch.full_like(parameter,1e-4 if sentinel_index%2==0 else -1e-4)
    opt.step();torch.cuda.synchronize();block_wall=time.monotonic()-block_start
    dump(OUT/'smoke/update-applied.json',dict(pid=os.getpid(),time=time.time(),optimizer_steps=1))
    assert all(st['step'].item()==1 for st in opt.state.values()) and len(opt.state)==len(params)
    check_base(model,versions);changed=signature(names);assert changed!=init
    opt.zero_grad(set_to_none=True);del t,s
    t=teacher(model,seq,npref);s=assistant_logits(model,seq,npref)
    assert torch.equal(t.cpu(),baseline)
    post=forward_kl(t,s);assert post.item()>0
    post.backward();postgrad=result_grads(names);assert postgrad['norm']>0
    check_base(model,versions);artifact['student_after']=s.detach().cpu()
    seal_tensors(OUT/'raw/replay-step.safetensors',artifact);seal_tensors(OUT/'raw/judge-step.safetensors',vectors)
    pending=stepdir.with_name('pending-'+str(os.getpid()));pending.mkdir()
    model.save_pretrained(str(pending),safe_serialization=True,save_embedding_layers=False)
    torch.save(dict(step=1,next_block=1,next_rows=[r['row'] for r in data[4:8]],next_replay=replays['block_positions'][1],
        optimizer=opt.state_dict(),cpu_rng=torch.get_rng_state(),gpu_rng=torch.cuda.get_rng_state(),execution=sha(OUT/'inputs/execution.json')),pending/'optimizer.pt')
    assert not stepdir.exists();os.replace(pending,stepdir)
    peak=torch.cuda.max_memory_allocated();reserved=torch.cuda.max_memory_reserved()
    assert max(peak,reserved)<40_000_000_000
    dump(OUT/'checks/smoke-step.json',dict(passed=True,disposable_optimizer_steps=1,data_gradient_optimizer_steps=0,checkpoint_sentinel="fixed alternating signed 1e-4 gradient by parameter index, independent of data",formal_steps=0,api_calls=0,unit=unit,
        block_rows=[r['row'] for r in data[:4]],terms=terms,judge_manual_masked_ce=manual,initial_replay=g0,
        replay_position=replays['natural'][0]['position'],prefix_tokens=npref,replay_target_tokens=len(seq)-npref,replay_vocab=t.shape[1],replay_input_ids=seq,
        teacher_unchanged_after_update=True,post_KL=post.item(),post_KL_only_gradient=postgrad,preclip_grad=before_norm,clip_result=clip,
        total_loss=sum(v['coefficient']*v['mean_ce'] for v in terms)+.2*kl.item(),base_versions_unchanged=len(versions),
        stress=stress,initial_max_abs_logits=0.,adapter_init=init,adapter_after=changed,optimizer_fingerprint=opt_fingerprint(opt),
        parameters=sum(p.numel() for p in params),full_vocab_vectors={p.name:sha(p) for p in (OUT/'raw').glob('*.safetensors')},
        checkpoint_files={n:sha(stepdir/n) for n in ('adapter_config.json','adapter_model.safetensors','optimizer.pt')},
        peak_GiB=peak/2**30,reserved_GiB=reserved/2**30,device_bytes=torch.cuda.get_device_properties(0).total_memory,
        model_position_limit=model.config.max_position_embeddings,gpu_uuid=os.environ['CUDA_VISIBLE_DEVICES'],seed=train['seed'],
        python=sys.version.split()[0],torch=str(torch.__version__),cuda=torch.version.cuda,node=platform.node(),block_wall_s=block_wall,probe_wall_s=time.monotonic()-start))
if __name__=='__main__':rehearsal(sys.argv[1])
