"""Single full Fit, two CUDA processes. Code import and policy checks alone never reserve a card."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import torch,math
import torch.distributed as dist
import joint,micro,fit_plan
from collections import defaultdict
from dataclasses import dataclass

@dataclass(frozen=True)
class Lane:
    blocks:list
    data:dict
    abt:dict
    rank:int

def prepack(net,pack,rank,dev,condition=None):
    """Filter by exact assignments, then put every input/coordinate/mask/label on its permanent device."""
    assert rank in (0,1)
    seen=set();cache={};neutral={}
    for row in pack['steps']:
        for name,k in row['lane'][rank]:
            j=row['compare_order'] if name=='compare'else None
            idx=(name,k,j)
            if idx in seen:continue
            seen.add(idx)
            if name=='program':
                t=pack['program'][k]
                d=joint.reference_digit(net,t,dev)if condition is None else condition[k]
                neutral[k]=d
                x=joint.digit_pack(t,dev,d['digits'])
            elif name=='extract':
                x=joint.seq_pack(pack['extract'][k],dev)
            elif name=='human':
                x=joint.digit_pack(pack['people'][k],dev)
            elif name=='q_obj_kl':
                x=joint.seq_pack(pack['solves'][k],dev)
            else:
                if name=='dialogue':r=pack['anchors'][k]
                elif name=='focus':r=pack['people'][k]['focus']
                elif name=='compare':
                    u=pack['people'][k]['orders'][j]
                    # This KL stops at the last token before the first score, including natural whitespace.
                    r=dict(ids=u['ids'],mask=u['mask'],target=joint.compare_target(u))
                else:raise KeyError(name)
                x=joint.seq_pack(r,dev)
            cache[idx]=x
    assert micro.on_device(cache,dev)
    return Lane(pack['steps'],cache,neutral,rank)
def task(lane,b,name,k):
    return lane.data[(name,k,b['compare_order']if name=='compare'else None)]
def kl_zero(net,lane):
    found={}
    with torch.no_grad():
        for (kind,k,i),payload in lane.data.items():
            if kind not in ['dialogue','compare','focus','q_obj_kl'] or kind in found:continue
            found[kind]=float(joint.frozen_kl(net,payload,proof=True))
            if len(found)==4:break
    assert all(v==0. for v in found.values())
    return found
def local_backward(net,param,lane,row,g):
    """An update is a sum of exact contributions. NCCL SUM afterwards, never average a second time."""
    assert len(row['weights'])==7
    records=[];numbers=[];pair_rows=[];pair_entries=[]
    def add(index,k,loss,reuse=False,sub=None):
        c=row['weights'][index];assert c>0
        if sub:
            assert index==3 and sub in ('C','verdict')
            c=384*(7 if sub=='C'else 3)/(100*row['n_roots']*len(row['extract'if sub=='C'else 'program']))
        joint.add_gradient(loss*c,param,g[index],reuse)
        numbers.append(loss.detach().double())
        records.append(dict(term=fit_plan.STREAMS[index],coefficient=c,event=k,sub=sub))
    for name,k in row['lane'][lane.rank]:
        x=task(lane,row,name,k)
        if name in ('human','program'):
            z,ce,info=joint.paired_loss(net,x)
            assert (ce is None)==(name=='human')
            add(int(name=='program'),k,z,ce is not None)
            if ce is not None:add(3,k,ce,sub='verdict')
            pair_rows.append(info);pair_entries.append(k)
        elif name=='extract':add(3,k,joint.solve_loss(net,x),sub='C')
        elif name=='q_obj_kl':add(2,k,joint.frozen_kl(net,x))
        else:add(fit_plan.STREAMS.index(name),k,joint.frozen_kl(net,x))
    if pair_rows:pair_rows=torch.stack(pair_rows)
    return records,torch.stack(numbers),pair_entries,pair_rows
def copy_telemetry(lane_outputs):
    records,numbers,keys,pairs=lane_outputs
    quantities=numbers.tolist()
    for r,v in zip(records,quantities,strict=True):
        if not math.isfinite(v):raise FloatingPointError('nonfinite stream contribution')
        r['raw']=v
    return dict(scalars=records,utilities=dict(zip(keys,pairs.tolist() if keys else [],strict=True)))
def layer_shape(pars,opt,g,inputs,dev):
    n=sum(v.numel()for v in pars)
    assert n==joint.N_PARAM and g.shape==(7,n)
    assert all(t.device==dev and t.dtype==torch.float32 for t in pars)
    if not opt.state:assert micro.on_device(inputs.data,dev)
    assert g.device==dev
    assert all(k['fused']is True for k in opt.param_groups)
    return joint.check_states(opt)if opt.state else 0
def validate_start(permit,root):
    if root!=RUN/'training'or not permit:raise PermissionError('authorized, unoccupied transition and trainer seal both required')
    if not permit.get('accepted')or not permit.get('fit')or permit['study']!='BlindCheck-Cal-v5':raise PermissionError('not approved')
    assert hashfile(root/'trainer.json')==permit['trainer']
    assert permit['d5']==DPIN and permit['initial_fit'] is True
    assert permit['backend']=='adamw_fused'and permit['deadline']-permit['start']<=2070
    assert permit['uuid']==UIDS and 2<=permit['segment']<=6
    assert time.time()<permit['deadline']and permit['lease']==os.environ['DUAL_LEASE']
    assert permit['protocol']==os.environ['ROUTE_PIN']and permit['steps']==384
    return True
def summing(net,inp):
    local=kl_zero(net,inp)
    names=('q_obj_kl','focus','compare','dialogue')
    present=torch.tensor([int(k in local)for k in names],device='cuda',dtype=torch.int32)
    kl=torch.tensor([local.get(k,0.)for k in names],device='cuda',dtype=torch.float64)
    dist.all_reduce(present,op=dist.ReduceOp.SUM)
    dist.all_reduce(kl,op=dist.ReduceOp.SUM)
    assert min(present.tolist())>0 and kl.tolist()==[0.,0.,0.,0.]
    return dict(zip(names,kl.tolist()))
def snapshot(root,rank,trainable,opt,step,tr,why):
    micro.assert_mirror(tuple(trainable.values()))
    mark=joint.fingerprint(trainable)
    if rank==0:
        d=root/'snapshots'/str(step)
        d.mkdir(parents=True,exist_ok=False)
        torch.save(dict(step=step,trainer=tr,adapter={k:p.detach()for k,p in trainable.items()},opt=opt.state_dict()),d/'state.pt')
        write(d/'receipt.json',dict(digest=mark,step=step,sha=hashfile(d/'state.pt'),time=utc(),trainer=tr,reason=why))
    dist.barrier(device_ids=[0])
    return mark
def reload_weights(root,step,tr,trainable,opt):
    d=root/'snapshots'/str(step);meta=read(d/'receipt.json')
    assert hashfile(d/'state.pt')==meta['sha']
    x=torch.load(d/'state.pt',weights_only=True,map_location='cuda:0')
    assert step==x['step']==meta['step'] and tr==x['trainer']==meta['trainer']
    assert trainable.keys()==x['adapter'].keys()
    with torch.no_grad():
        for k,p in trainable.items():p.copy_(x['adapter'][k])
    opt.load_state_dict(x['opt'])
    assert joint.fingerprint(trainable)==meta['digest']
    joint.check_states(opt)
    assert all(int(v['step'])==step for v in opt.state.values())
    return meta
def zerostep(net,inp,params,initial,trainable,opt,rank,root,g,trainer):
    """One first-lease, no-update sanity check on actual longest paired sequences on each replica."""
    d=root/'probe';d.mkdir(exist_ok=True)
    keys=[k for k in inp.data if k[0]in ('program','human')]
    reports=[]
    for t in ('human','program'):
        w=max((k for k in keys if k[0]==t),key=lambda k:inp.data[k][0]['input_ids'].shape[1],default=None)
        if w is None:continue
        p=inp.data[w]
        loss,aux,stats=joint.paired_loss(net,p)
        score=loss if aux is None else loss+aux
        g.zero_()
        joint.add_gradient(score,params,g[0])
        assert torch.isfinite(g).all().item()and torch.isfinite(score).item() and torch.isfinite(stats).all().item()
        reports.append(dict(term=t,id=w[1],tokens=p[0]['input_ids'].shape[1],gradient_norm=float(g[0].norm()),loss=float(score.detach()),
                maximum=torch.cuda.max_memory_allocated(),reserved=torch.cuda.max_memory_reserved()))
        del loss,aux,score,stats
    assert not opt.state and all(v.grad is None for v in params) and joint.fingerprint(trainable)==initial
    g.zero_()
    if rank==0:
        torch.save(dict(seed=20261130,model={k:v.detach()for k,v in trainable.items()},trainer=trainer),d/'zero.pt')
    dist.barrier(device_ids=[0])
    ref=torch.load(d/'zero.pt',weights_only=True,map_location='cuda:0')
    assert ref['trainer']==trainer and joint.fingerprint(ref['model'])==initial
    assert all(torch.equal(ref['model'][name],w)for name,w in trainable.items())
    write(d/f'zero-check-{rank}.json',dict(longest=reports,fresh=initial,file_sha=hashfile(d/'zero.pt'),updates=0,match=True,trainer=trainer))
    del ref
    torch.cuda.empty_cache()
def lane_training(raw,rank,permit,root):
    validate_start(permit,root)
    assert torch.get_num_threads()==torch.get_num_interop_threads()==1
    uuid=UIDS[rank];assert os.environ['CUDA_VISIBLE_DEVICES']==uuid
    assert not torch.is_grad_enabled() and not getattr(raw,'peft_config',None)
    istart=permit['offset'];lease=permit['lease'];hash0=permit['trainer']
    assert 0<=istart<384
    state=root/'formal';local=root/'runtime'/lease
    assert local.is_dir() and (state/'steps').exists()
    group=micro.init_pair(rank,local)
    assert torch.cuda.device_count()==1
    dev=torch.device('cuda:0')
    pack=read(root/'trainer.json')
    assert len(pack['steps'])==384 and len(pack['program'])==650
    assert len(pack['anchors'])==24 and len(pack['people'])==1536 and pack['solves']
    torch.backends.cuda.matmul.allow_tf32=False
    torch.cuda.reset_peak_memory_stats()
    with torch.enable_grad():
        net,trainable=joint.lora(raw)
        pars=tuple(trainable.values())
        micro.assert_mirror(pars)
        initial=joint.fingerprint(trainable)
        assert initial==permit['fresh'] and permit['d5']!=initial
        opt=joint.adam(pars)
        condpath=state/f'conditioning-{rank}.json'
        cond=read(condpath) if condpath.exists()else None
        inp=prepack(net,pack,rank,dev,cond)
        write(condpath,inp.abt)
        assert micro.on_device(inp.data,dev)
        g=torch.empty((7,joint.N_PARAM),device=dev,dtype=torch.float32)
        assert layer_shape(pars,opt,g,inp,dev)==0
        if istart==0:
            origin=summing(net,inp)
            zerostep(net,inp,pars,initial,trainable,opt,rank,state,g,hash0)
            write(state/f'ready-{rank}.json',dict(fresh=initial,initial_kl=origin,optimizer='AdamW fused=True',offload=False,memory='CUDA',threads=1,
                  lease=lease,uuid=uuid,n_params=joint.N_PARAM,trainer=hash0,utc=utc()))
        else:
            prior=reload_weights(state,istart,hash0,trainable,opt)
            assert read(state/f'ready-{rank}.json')['fresh']==initial
            write(local/f'resume-{rank}.json',dict(prior=prior,loaded=True,initial=initial,trainer=hash0,utc=utc(),optimizer='cuda'))
        dist.barrier(device_ids=[0]);micro.assert_mirror(pars)
        started=time.monotonic()
        for i in range(istart+1,385):
            b=pack['steps'][i-1];assert b['i']==i
            assert not (state/'steps'/f'{i:03d}-{rank}.json').exists()
            t=time.monotonic();opt.zero_grad(set_to_none=True);g.zero_()
            if i==1:
                with (state/f'start-{rank}.json').open('x')as f:f.write(compact(dict(utc=utc(),trainer=hash0,uuid=uuid,seed=20261130,initial=initial,lease=lease)))
            s=local_backward(net,pars,inp,b,g)
            dist.all_reduce(g,op=dist.ReduceOp.SUM)
            metrics=micro.apply_step(g,pars,opt)
            assert layer_shape(pars,opt,g,inp,dev)==2*joint.N_PARAM*4+192*4
            elapsed=time.monotonic()-started
            log=dict(step=i,rank=rank,lease=lease,uuid=uuid,signature=idh(b),elapsed=elapsed,eta=(384-i)*elapsed/(i-istart),segment=permit['segment'],
                seconds=time.monotonic()-t,wall=utc(),stats=metrics,telemetry=copy_telemetry(s),
                peak_allocated=torch.cuda.max_memory_allocated(),peak_reserved=torch.cuda.max_memory_reserved())
            write(state/'steps'/f'{i:03d}-{rank}.json',log)
            save(state/f'progress-{rank}.json',log)
            signal=torch.tensor([int(time.time()>permit['deadline']-28)],device=dev,dtype=torch.int32)
            dist.all_reduce(signal,op=dist.ReduceOp.MAX)
            pause=bool(signal.item())and i<384
            if i%64==0 or pause:
                digest=snapshot(state,rank,trainable,opt,i,hash0,'lease'if pause else 'endpoint'if i==384 else 'durability')
            if pause:break
        if i==384:
            assert initial!=digest
            if rank==0:
                dest=state/'last';dest.mkdir(exist_ok=False)
                net.save_pretrained(dest,safe_serialization=True,save_embedding_layers=False)
                write(dest/'receipt.json',{k.name:hashfile(k)for k in sorted(dest.iterdir())if k.is_file()})
            dist.barrier(device_ids=[0])
            write(state/f'done-{rank}.json',dict(last=digest,initial=initial,rank=rank,steps=384,utc=utc(),lease=lease))
        write(local/f'end-{rank}.json',dict(step=i,adapter=digest,trainer=hash0,utc=utc(),fresh=initial))
        opt.zero_grad(set_to_none=True);del opt,g,s,inp,pack
    dist.barrier(device_ids=[0]);dist.destroy_process_group();del group
    net.gradient_checkpointing_disable();net.config.use_cache=True;net.eval().requires_grad_(False)
    torch.cuda.empty_cache()
    return net,i,digest
