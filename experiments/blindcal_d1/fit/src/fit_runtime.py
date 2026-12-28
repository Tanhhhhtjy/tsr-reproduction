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

def prepack(net,pack,rank,dev):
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
                d=joint.reference_digit(net,t,dev)
                neutral[k]=d
                x=joint.digit_pack(t,dev,d['digits'])
            elif name=='human':
                x=joint.digit_pack(pack['people'][k],dev)
            elif name=='solve':
                x=joint.seq_pack(pack['solves'][k],dev)
            else:
                if name=='dialogue':r=pack['anchors'][k]
                elif name=='focus':r=pack['people'][k]['focus']
                elif name=='compare':
                    u=pack['people'][k]['orders'][j]
                    # This KL stops at the last token before the first score, including natural whitespace.
                    r=dict(ids=u['ids'],mask=u['mask'],target=u['suffix'][:u['length']])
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
            if kind not in ['dialogue','compare','focus'] or kind in found:continue
            found[kind]=float(joint.frozen_kl(net,payload,proof=True))
            if len(found)==3:break
    assert all(v==0. for v in found.values())
    return found
def local_backward(net,param,lane,row,g):
    """An update is a sum of exact contributions. NCCL SUM afterwards, never average a second time."""
    assert len(row['weights'])==7
    records=[];numbers=[];pair_rows=[];pair_entries=[]
    def add(index,k,loss,reuse=False):
        c=row['weights'][index];assert c>0
        joint.add_gradient(loss*c,param,g[index],reuse)
        numbers.append(loss.detach().double())
        records.append(dict(term=fit_plan.STREAMS[index],coefficient=c,event=k))
    for name,k in row['lane'][lane.rank]:
        x=task(lane,row,name,k)
        if name in ('human','program'):
            z,ce,info=joint.paired_loss(net,x)
            assert (ce is None)==(name=='human')
            add(int(name=='program'),k,z,ce is not None)
            if ce is not None:add(3,k,ce)
            pair_rows.append(info);pair_entries.append(k)
        elif name=='solve':add(2,k,joint.solve_loss(net,x))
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
    assert ROOT not in [root] and root.resolve()==F/'run'
    if permit.get('D1_route')!='REVIEW_FIT_AT_NEW_LEASE' or permit.get('fit_approval') is not True:raise PermissionError('D1 AND separate full-job Fit lease required')
    assert permit['D1_sha']==pin()==DPIN
    d1=check_frozen(D/'tables/verification.json',permit['D1_evidence'])
    gate=check_frozen(D/'tables/metrics.json',d1['primary'])
    assert d1['success'] and gate['fit_scientifically_eligible'] and gate['route']==permit['D1_route']
    assert read(D/'lease-final.json')['resumed']
    assert permit['permit_scope']=='pair.py_complete_boundary' and permit['fit_lease']!=read(D/'lease-final.json')['lease']
    assert permit['raw_model_only']and permit['offload'] is False
    assert permit['stage']=='fit-384' and permit['optimizer']=='fused=True'
    assert permit['approved_science']==hashfile(F/'protocol.json')
    assert permit['guard_receipt']==hashfile(root/'admission.json')
    authorization=read(root/'admission.json')
    assert authorization['foreign']==[] and authorization['granted'] and authorization['lease']==permit['fit_lease']
    assert authorization['at_complete_pair_boundary'] and len(set(authorization['uuids']))==2
    assert authorization['guard_confirmed']
    assert hashfile(root/'trainer.json')==permit['package']
    assert hashfile(root/'dynamic-checks.json')==permit['preflight']
    assert read(root/'dynamic-checks.json')['all_passed']
    return authorization
def lane_training(raw,rank,permit,root):
    """Only a later, independently admitted worker can call this entry. D1 never imports it."""
    authorization=validate_start(permit,root)
    uuid=authorization['uuids'][rank]
    assert os.environ.get('CUDA_VISIBLE_DEVICES')==uuid and uuid.startswith('GPU-')
    assert torch.get_num_threads()==torch.get_num_interop_threads()==1
    assert not getattr(raw,'peft_config',None)
    assert not torch.is_grad_enabled()
    step_root=root/'formal';step_root.mkdir(exist_ok=True)
    # O_EXCL is the single-use formal start marker. No best checkpoint or restart selection.
    with (step_root/f'start-{rank}.json').open('x') as f:
        f.write(compact(dict(lease=permit['fit_lease'],uuid=uuid,wall=utc(),policy=idh(permit))))
    dist_store=micro.init_pair(rank,step_root)
    dev=torch.device('cuda:0')
    torch.cuda.reset_peak_memory_stats()
    torch.backends.cuda.matmul.allow_tf32=False
    pack=read(root/'trainer.json')
    assert len(pack['steps'])==384 and sum(len(b['human'])for b in pack['steps'])==1536
    assert 612<=len(pack['program'])<=648
    assert len(pack['anchors'])==24
    with torch.enable_grad():
        net,trainable=joint.lora(raw)
        pars=tuple(trainable.values());micro.assert_mirror(pars)
        initial=joint.fingerprint(trainable)
        assert initial==read(D/'training/start-0.json')['fresh'] and initial!=read(D/'training/done-0.json')['final']
        opt=joint.adam(pars)
        inp=prepack(net,pack,rank,dev)
        local=kl_zero(net,inp)
        # All cross-rank control tensors, including the three zero-KL witnesses, use NCCL on CUDA.
        items=('focus','compare','dialogue')
        mask=torch.tensor([int(k in local) for k in items],device=dev,dtype=torch.int32)
        values=torch.tensor([local.get(k,0.) for k in items],device=dev,dtype=torch.float64)
        dist.all_reduce(mask,op=dist.ReduceOp.SUM)
        dist.all_reduce(values,op=dist.ReduceOp.SUM)
        assert all(v>=1 for v in mask.tolist()) and values.tolist()==[0.,0.,0.]
        initial_kl=dict(zip(items,values.tolist()))
        g=torch.empty((7,joint.N_PARAM),device=dev,dtype=torch.float32)
        assert layer_shape(pars,opt,g,inp,dev)==0
        write(step_root/f'conditioning-{rank}.json',inp.abt)
        write(step_root/f'ready-{rank}.json',dict(rank=rank,fingerprint=initial,initial_kl=initial_kl,
              all_inputs_cuda=True,trainable=joint.N_PARAM,training_device=uuid,workers=0,fused=True,offload=False,protocol=idh(permit)))
        dist.barrier(device_ids=[0])
        start=time.monotonic()
        for i,b in enumerate(pack['steps'],1):
            assert i==b['i']
            t=time.monotonic();opt.zero_grad(set_to_none=True);g.zero_()
            s=local_backward(net,pars,inp,b,g)
            dist.all_reduce(g,op=dist.ReduceOp.SUM)
            metrics=micro.apply_step(g,pars,opt)
            assert layer_shape(pars,opt,g,inp,dev)==2*joint.N_PARAM*4+192*4
            if i in (1,64,192,384):micro.assert_mirror(pars)
            elapsed=time.monotonic()-start
            record=dict(step=i,rank=rank,lease=permit['fit_lease'],uuid=uuid,signature=idh(b),elapsed=elapsed,eta=(384-i)*elapsed/i,
                 seconds=time.monotonic()-t,wall=utc(),stats=metrics,telemetry=copy_telemetry(s),
                 peak_allocated=torch.cuda.max_memory_allocated(),peak_reserved=torch.cuda.max_memory_reserved())
            write(step_root/'steps'/f'{i:03d}-{rank}.json',record)
            save(step_root/f'progress-{rank}.json',record)
        digest=joint.fingerprint(trainable);assert digest!=initial
        if rank==0:
            dest=step_root/'last';dest.mkdir(exist_ok=False)
            net.save_pretrained(dest,safe_serialization=True)
            torch.save(dict(step=384,state=opt.state_dict(),digest=digest),dest/'optimizer.pt')
            write(dest/'receipt.json',{k.name:hashfile(k)for k in sorted(dest.iterdir())if k.is_file()})
        dist.barrier(device_ids=[0])
        write(step_root/f'done-{rank}.json',dict(last=digest,initial=initial,rank=rank,steps=384,lease=permit['fit_lease'],utc=utc()))
        opt.zero_grad(set_to_none=True);del g,opt,inp,s,pack
        net.gradient_checkpointing_disable();net.eval();net.config.use_cache=True;net.requires_grad_(False)
    dist.destroy_process_group();del dist_store
    return net
