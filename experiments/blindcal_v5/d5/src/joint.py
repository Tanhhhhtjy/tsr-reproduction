"""Dual-rank synchronous gradients on device. One shared LoRA. No optimizer host offload."""
from base import *
import torch, math
from torch.nn import functional as F
from frozen_kl import self_kl
from contextlib import nullcontext
SEED_MODEL=20261130
N_PARAM=12582912
WEIGHTS=(.44,.16,.06,.10,.04,.10,.10)
KEYS=('human','program','q_obj_kl','claim','focus_kl','compare_kl','dialogue_kl')
def rho(z):
    return torch.where(z.abs()<=2,z.square(),4*z.abs()-4)
def pair_terms(u,y,is_program):
    """u[0]=AB, u[1]=BA, each in *physical* order. y is the winning index in AB."""
    assert u.shape==(2,2) and y in (0,1)
    a,b=(u[:,0]-u[:,1]).unbind()
    ms=(1-2*y)*torch.stack((a,-b))
    soft=F.softplus(-ms).mean()
    short=.10*F.relu(.30-ms).square().mean() if is_program else soft.new_zeros(())
    sym=rho(a+b)/64
    return soft+short+sym,torch.stack((a.detach(),b.detach(),soft.detach(),short.detach(),sym.detach()))
def utility(sc):
    return (sc[:,15:21].double()/3).softmax(-1)@torch.arange(6,dtype=torch.float64,device=sc.device)
def adam(parameters):
    pars=list(parameters)
    assert pars and all(t.is_cuda and t.dtype==torch.float32 for t in pars)
    return torch.optim.AdamW(pars,lr=5.e-5,betas=(.9,.999),eps=1.e-8,weight_decay=.01,fused=True)
def check_states(opt):
    assert opt.state and all(g['fused']is True for g in opt.param_groups)
    states=[v for z in opt.state.values()for v in z.values()]
    assert states and all(isinstance(v,torch.Tensor)and v.is_cuda and v.dtype==torch.float32 for v in states)
    return sum(t.numel()*t.element_size() for t in states)
def lora(raw,strict=True):
    import peft
    raw.requires_grad_(False)
    raw.config.use_cache=False
    raw.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    torch.manual_seed(SEED_MODEL)
    if strict:torch.cuda.manual_seed_all(SEED_MODEL)
    net=peft.get_peft_model(raw,peft.LoraConfig(target_modules=['q_proj','v_proj'],r=16,lora_alpha=32,lora_dropout=0,bias='none',task_type='CAUSAL_LM')).train()
    pars={n:p for n,p in net.named_parameters() if p.requires_grad}
    assert all(t.dtype==torch.float32 and any(b in k for b in ('.q_proj.','.v_proj.'))for k,t in pars.items())
    assert not torch.count_nonzero(torch.cat([t.flatten()for k,t in pars.items()if 'lora_B'in k])).item()
    if strict:
        assert len(pars)==192 and sum(t.numel()for t in pars.values())==N_PARAM and all(t.is_cuda for t in net.parameters())
    return net,pars
def fingerprint(pars):
    # Only for entry and exit receipts. Parameters, gradients and Adam moments always remain on GPU.
    h=hashlib.sha256()
    for n,v in sorted(pars.items()):
        h.update(n.encode());h.update(v.detach().contiguous().reshape(-1).cpu().view(torch.uint8).numpy().tobytes())
    return h.hexdigest()
def padded(rows,dev,pad=151643):
    size=max(len(x)for x,m in rows)
    assert size<=8192 and all(len(x)==len(m)and m[-1]for x,m in rows)
    tens=lambda data:torch.tensor(data,device=dev,dtype=torch.long)
    return dict(input_ids=tens([x+[pad]*(size-len(x))for x,m in rows]),
        attention_mask=tens([m+[0]*(size-len(m))for x,m in rows]),
        position_ids=torch.arange(size,dtype=torch.long,device=dev)[None].expand(len(rows),-1))
def extend(t,ids):
    return t['ids']+ids,t['mask']+[1]*len(ids)
def seq_pack(t,dev):
    n=len(t['ids']);y=t['target']
    assert y and n>0
    return padded([extend(t,y[:-1])],dev),n-1,torch.tensor(y,dtype=torch.long,device=dev)
def digit_pack(row,dev,firsts=None):
    rows=[];coords=[];positions=[];tags=[];slices=[]
    for j,t in enumerate(row['orders']):
        n=len(t['ids'])
        if firsts is not None:
            body=t['body']
            prefix=body+t['mark'];suffix=prefix+[int(firsts[j])]+t['next_mark']
            a,b=len(prefix),len(suffix)
            assert a>len(body)and 15<=firsts[j]<=20
            positions.extend((j,n+i-1)for i in range(len(body)))
            tags.extend(body);slices.append(len(body))
        else:
            suffix=t['suffix'];a,b=t['coords']
            assert a>=t['length']and b==len(suffix)and 15<=suffix[a]<=20
        rows.append(extend(t,suffix))
        coords.extend([(j,n+a-1),(j,n+b-1)])
    assert len(rows)==2
    xy=torch.tensor(coords+positions,device=dev,dtype=torch.long).T
    return padded(rows,dev),xy,torch.tensor(tags,device=dev,dtype=torch.long),tuple(slices),row['winner']
def core(net):
    return net.get_base_model()if hasattr(net,'get_base_model')else net
def amp(device):
    return torch.autocast('cuda',torch.bfloat16,cache_enabled=False)if device.type=='cuda'else nullcontext()
def hidden(net,batch):
    return core(net).model(**batch,use_cache=False,return_dict=True).last_hidden_state
def project_seq(net,t):
    batch,start,labels=t
    with amp(labels.device):
        h=hidden(net,batch)[0,start:]
        assert len(h)==len(labels)
        return core(net).lm_head(h)
def frozen_kl(net,t,proof=False):
    """Compute the teacher on the same whole-sequence tape, never from the sampler's KV path."""
    with torch.no_grad(),net.disable_adapter():
        oracle=project_seq(net,t).detach()
    candidate=project_seq(net,t)
    if proof:
        assert torch.equal(candidate,oracle)
    return self_kl(candidate,oracle,chunk=8)
def solve_loss(net,t):
    v=project_seq(net,t)
    return F.cross_entropy(v.float(),t[2])
def paired_loss(net,pack):
    batch,xy,tgt,slices,w=pack
    with amp(xy.device):
        h=hidden(net,batch)
        vals=core(net).lm_head(h[xy[0],xy[1]])
    util=utility(vals[:4]).reshape(2,2)
    bt,terms=pair_terms(util,w,bool(slices))
    ce=None
    if slices:
        loss=F.cross_entropy(vals[4:].float(),tgt,reduction='none')
        ce=torch.stack([v.mean()for v in loss.split(slices)]).mean()
    return bt,ce,torch.cat((terms,util.detach().flatten()))
def reference_digit(net,row,dev):
    """Freeze the base numerical context for B. Never feed a gold winner digit or supervise either digit by CE."""
    rows=[extend(t,t['body']+t['mark'])for t in row['orders']]
    tt=padded(rows,dev)
    idx=torch.tensor([len(z[0])-1 for z in rows],device=dev)
    with torch.no_grad(),net.disable_adapter(),amp(idx.device):
        x=hidden(net,tt);v=core(net).lm_head(x[torch.arange(2,device=dev),idx]).float()
        digits=v[:,15:21].argmax(-1)+15
        data=dict(global_argmax=v.argmax(-1).tolist(),digits=digits.tolist(),mass=v.softmax(-1)[:,15:21].sum(-1).tolist(),
                 six_logits=v[:,15:21].tolist())
    return data
def compare_target(t):
    a,b=t['coords']
    assert 0<t['length']<a<b==len(t['suffix']) and 15<=t['suffix'][a]<=20
    return t['suffix'][:a]
def prepack(net,plan,rank,dev):
    """All training inputs are staged once. No per-step loader, CPU optimizer, or CPU gradients."""
    out={};readouts={}
    if rank==0:
        hp=plan['people']
        out['human']={k:digit_pack(h,dev)for k,h in hp.items()}
        out['focus']={k:seq_pack(v['focus'],dev)for k,v in hp.items()}
        cmp={}
        for k,h in hp.items():
            for j,t in enumerate(h['orders']):
                cmp[k,j]=seq_pack(dict(**t,target=compare_target(t)),dev)
        out['compare']=cmp
        out['dialogue']={k:seq_pack(t,dev) for k,t in plan['anchors'].items()}
        out['solve']={k:seq_pack(t,dev) for k,t in plan['solves'].items()}
    else:
        out['program']={};out['extract']={}
        for k,t in plan['program'].items():
            for z in t['extract']:
                if z['candidate_sha'] not in out['extract']:out['extract'][z['candidate_sha']]=seq_pack(z,dev)
            zz=reference_digit(net,t,dev)
            readouts[k]=zz;out['program'][k]=digit_pack(t,dev,zz['digits'])
    return out,readouts
def add_gradient(loss,parameters,into,together=False):
    # Separate exact gradients at a common pre-update state. No detaching the second order.
    grads=torch.autograd.grad(loss,parameters,retain_graph=together,create_graph=False)
    n=0
    for g in grads:
        l=g.numel()
        into[n:n+l].add_(g.detach().reshape(-1));n+=l
    assert n==into.numel()
def compatibility(grads):
    # Components / five streams / individual objective integrity are all logged.
    assert grads.shape[0]==7
    gram=grads@grads.T
    weights=torch.zeros((5,7),device=grads.device,dtype=grads.dtype)
    weights[0,0]=1;weights[1,1]=1;weights[2,2:4]=1;weights[3,4:6]=1;weights[4,6]=1
    zz=weights@gram@weights.T
    s=grads.sum(0)
    norms=gram.diag().clamp_min(0).sqrt()
    n5=zz.diag().clamp_min(0).sqrt()
    n6=torch.cat([norms[:4],n5[3:]])
    total=s.norm()
    ratios=total/torch.stack([n5.sum(),n6.sum(),norms.sum()]).clamp_min(1.e-30)
    return s,torch.cat([norms,n5,ratios,total[None],gram.flatten()])
def rank_backward(net,params,plan,x,rank,g,weights=WEIGHTS):
    raw=[];extra=[];dev=g.device
    def add(val,ix,scale=1,retain=False):
        v=weights[ix]*scale
        add_gradient(val*v,params,g[ix],retain);raw.append([ix,v,val.detach().double()])
    if rank==0:
        human=plan['human']
        hs=human if isinstance(human,list)else[human]
        for k in hs:
            y,ce,info=paired_loss(net,x['human'][k]);assert ce is None
            add(y,0,1/len(hs));extra.append(info)
        for k in plan['solve']:
            add(frozen_kl(net,x['solve'][k]),2,plan['q_scale'])
        for i,t in [(4,x['focus'][plan.get('focus',hs[0])]),(5,x['compare'][plan.get('compare',hs[0]),plan['compare_order']]),(6,x['dialogue'][plan['dialogue']])]:
            add(frozen_kl(net,t),i)
    else:
        for k in plan['program']:
            a,c,info=paired_loss(net,x['program'][k]);extra.append(info)
            add(a,1,len(plan['program'])**-1,True)
            add(c,3,.30/len(plan['program']))
        for key in plan['extract']:
            add(solve_loss(net,x['extract'][key]),3,.70/len(plan['extract']))
    vals=torch.stack([v for _,_,v in raw]).tolist()
    return dict(losses=[dict(component=KEYS[j],weight=c,value=v,sub=('C' if n>=len(raw)-len(plan['extract']) else 'verdict') if j==3 else KEYS[j])for n,((j,c,_),v) in enumerate(zip(raw,vals))],pairs=torch.stack(extra).tolist()if extra else [])
