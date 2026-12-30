"""One 48-step disposable probe. Two resident replicas, NCCL sum of disjoint weighted streams."""
from joint import *
import torch.distributed as dist
def init_pair(rank,root):
    assert torch.cuda.device_count()==1 and not dist.is_initialized()
    torch.cuda.set_device(0)
    file=root/'rendezvous'
    store=dist.FileStore(str(file),2)
    dist.init_process_group('nccl',store=store,rank=rank,world_size=2,timeout=datetime.timedelta(minutes=12))
    z=torch.tensor([rank+1],device='cuda',dtype=torch.int64)
    dist.all_reduce(z)
    ensure(z.item()==3 and dist.get_backend()=='nccl')
    return store
def assert_mirror(parameters):
    with torch.no_grad():
        vals=torch.cat([t.flatten() for t in parameters])
        root=vals.clone()
        dist.broadcast(root,src=0)
        assert torch.equal(vals,root)
def on_device(t,dev):
    if isinstance(t,dict):return all(on_device(v,dev)for v in t.values())
    if isinstance(t,(tuple,list)):return all(on_device(v,dev)for v in t)
    if torch.is_tensor(t):return t.device==dev
    return True
def verify_origins(net,inp,row):
    hs=row['human']
    k=hs if isinstance(hs,str) else hs[0]
    anchor=[inp['solve'][row['solve'][0]],inp['focus'][row.get('focus',k)],inp['compare'][row.get('compare',k),row['compare_order']],inp['dialogue'][row['dialogue']]]
    with torch.no_grad():
        first=[float(frozen_kl(net,u,True))for u in anchor]
    assert first==[0.,0.,0.,0.]
    return first
def apply_step(g,pars,opt):
    assert torch.isfinite(g).all().item()
    combined,metric=compatibility(g)
    assert torch.isfinite(metric).all().item()and float(metric[15])>0
    offset=0
    for p in pars:
        p.grad=combined[offset:offset+p.numel()].view_as(p);offset+=p.numel()
    assert offset==len(combined)
    raw=float(torch.nn.utils.clip_grad_norm_(pars,1.,error_if_nonfinite=True,foreach=True))
    assert raw>0
    opt.step()
    states=check_states(opt)
    z=metric.tolist()
    return dict(component_norm=z[:7],stream_norm=z[7:12],ratio_5=z[12],ratio_6=z[13],ratio_7=z[14],combined=z[15],
        gram=z[16:],clip_norm=raw,clip_factor=min(1.,1./(raw+1e-6)),moment_bytes=states,all_states_cuda=True)
def run(net,rank,proto,uid,lease):
    cfg=read(D/'signals/train.json')
    root=D/'training'
    assert cfg['protocol']==proto and cfg['package']==hashfile(root/'package.json')
    info=read(root/'package.json')
    store=init_pair(rank,root)
    started=time.monotonic()
    torch.cuda.reset_peak_memory_stats()
    assert len(info['steps'])==48 and len(info['program'])==96
    dev=torch.device('cuda:0')
    torch.backends.cuda.matmul.allow_tf32=False
    with torch.enable_grad():
        model,params=lora(net)
        flat=tuple(params.values())
        assert_mirror(flat)
        initial=fingerprint(params)
        opt=adam(flat)
        inp,readouts=prepack(model,info,rank,dev)
        assert on_device(inp,dev)
        if rank==1:write(root/'conditioning.json',readouts)
        init=verify_origins(model,inp,info['steps'][0])if rank==0 else None
        g=torch.zeros((7,N_PARAM),device=dev,dtype=torch.float32)
        write(root/f'start-{rank}.json',dict(protocol=proto,lease=lease,rank=rank,uid=uid,fresh=initial,initial_kl=init,device=str(dev),
           all_inputs_cuda=True,all_params_cuda=True,method='AdamW-fused',communication='NCCL SUM',num_parameters=N_PARAM,
           threads=torch.get_num_threads(),interop=torch.get_num_interop_threads(),wall=utc()))
        dist.barrier(device_ids=[0])
        for ix,block in enumerate(info['steps'],1):
            start=time.monotonic()
            opt.zero_grad(set_to_none=True);g.zero_()
            stat=rank_backward(model,flat,block,inp,rank,g)
            dist.all_reduce(g,op=dist.ReduceOp.SUM)
            metrics=apply_step(g,flat,opt)
            if ix in (1,24,48):assert_mirror(flat)
            out=dict(**stat,**metrics,rank=rank,uid=uid,lease=lease,protocol=proto,i=ix,signature=idh(block),
                     seconds=time.monotonic()-start,wall=utc(),allocated=torch.cuda.max_memory_allocated(),reserved=torch.cuda.max_memory_reserved())
            write(root/'steps'/f'{ix:02d}-{rank}.json',out)
            logline(root/f'steps-{rank}.jsonl',out)
            save(root/f'progress-{rank}.json',dict(i=ix,eta_s=(48-ix)*(time.monotonic()-started)/ix,utc=utc()))
        digest=fingerprint(params)
        assert digest!=initial
        assert_mirror(flat)
        opt.zero_grad(set_to_none=True)
        result=dict(protocol=proto,uid=uid,lease=lease,rank=rank,steps=48,init=initial,final=digest,wall=utc(),
            elapsed=time.monotonic()-started,discard=True,peak=torch.cuda.max_memory_allocated(),
            reserved=torch.cuda.max_memory_reserved(),optimizer='fused=True',offload=False,workflow='disposable probe')
        write(root/f'done-{rank}.json',result)
        del g,opt,info,flat,inp,params,readouts
        model.gradient_checkpointing_disable()
        model.eval();model.config.use_cache=True;model.requires_grad_(False)
    dist.barrier(device_ids=[0])
    dist.destroy_process_group()
    del store
    torch.cuda.empty_cache()
    assert not torch.is_grad_enabled()
    return model,result
