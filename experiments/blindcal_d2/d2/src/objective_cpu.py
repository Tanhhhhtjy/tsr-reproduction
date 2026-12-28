"""Tiny synthetic CPU fixtures. No real model parameters or optimizer update."""
import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from joint import *
import micro
def case():
    clear_devices()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True);torch.manual_seed(13)
    # Independently check partial derivatives, symmetry and hinge signs.
    import numpy as np
    def manual(x,w,program):
        a,b=x[0]-x[1],x[2]-x[3]
        m=[(1-2*w)*a,(2*w-1)*b]
        z=abs(a+b)
        return sum(math.log1p(math.exp(-v))+.05*v+.10*int(program)*max(.3-v,0)**2 for v in m)/2+(z*z if z<=2 else 4*z-4)/64
    error=0.
    for i in range(24):
        for w in (0,1):
            for isprog in (0,1):
                x=(torch.rand(2,2,dtype=torch.double)*5).requires_grad_(True)
                v,_=pair_terms(x,w,isprog)
                a=x.detach().numpy().ravel()
                g=torch.autograd.grad(v,x)[0].numpy().ravel()
                assert abs(manual(a,w,isprog)-float(v))<1e-12
                for j in range(4):
                    d=np.eye(4)[j]*1e-5
                    error=max(error,abs((manual(a+d,w,isprog)-manual(a-d,w,isprog))/2e-5-g[j]))
                t=pair_terms(x.flip(0),1-w,isprog)[0]
                assert abs(float(v-t))<1e-12
    assert error<1e-8 and math.isclose(sum(WEIGHTS),1.)
    from transformers import Qwen2Config,Qwen2ForCausalLM
    # Small random architecture for graph integrity; no user data or pretrained weights.
    cfg=Qwen2Config(vocab_size=96,hidden_size=64,intermediate_size=128,num_hidden_layers=2,
        num_attention_heads=4,num_key_value_heads=2,max_position_embeddings=128,pad_token_id=0,attention_dropout=0.)
    cfg._attn_implementation='sdpa';raw=Qwen2ForCausalLM(cfg)
    net,pars=lora(raw,False);lst=tuple(pars.values())
    assert not any(t.is_cuda for t in net.parameters())
    device=torch.device('cpu')
    h=dict(ids=[3,1,0,4,6,34],mask=[1,1,0,1,1,1])
    pair=lambda:dict(winner=1,orders=[dict(ids=[*h['ids'],z],mask=h['mask']+[1],body=[z,4,6,22],mark=[31,41],next_mark=[64,71,72])for z in (11,43)])
    m1=pair();m2=pair()
    seq=dict(**h,target=[5,10,21,14,3])
    for e in (m1,m2):e['extract']=[dict(**seq,candidate_sha=x)for x in ('u','v')]
    human=pair();human['focus']=seq
    for ix,t in enumerate(human['orders']):t.update(coords=[5,9],length=3,suffix=[1,2,ix+1,33,48,16,24,77,60])
    plan=dict(people={'h':human},anchors={'k':seq},solves={'u':seq},program={'a':m1,'b':m2})
    block=dict(extract=['u','v'],human='h',dialogue='k',solve=['u'],program=['a','b'],compare_order=0)
    a,_=prepack(net,plan,0,device);b,r=prepack(net,plan,1,device)
    assert all(len(x['digits'])==2 for x in r.values())
    kl=micro.verify_origins(net,a,block)
    g=torch.zeros(7,sum(x.numel()for x in lst))
    for rank,inp in enumerate((a,b)):rank_backward(net,lst,block,inp,rank,g)
    s,d=compatibility(g)
    assert all(v>0 for v in d[:4])and d[4:7].count_nonzero()==0
    # Combined derivative of the same raw loss in a single graph.
    yh=paired_loss(net,a['human']['h'])[0]
    yp,yc,_=paired_loss(net,b['program']['a'])
    primary=.42*yh+.18*yp+.02*yc+.08*solve_loss(net,b['extract']['u'])+.10*solve_loss(net,a['solve']['u'])
    full=torch.cat([t.reshape(-1)for t in torch.autograd.grad(primary,lst)])
    diff=float((full-s).abs().max())
    assert torch.allclose(s,full,rtol=5e-4,atol=2e-6)
    with torch.no_grad():
        next(t for k,t in pars.items()if 'lora_B'in k).fill_(.15)
    shift=[float(frozen_kl(net,t).detach())for t in [a['focus']['h'],a['compare']['h',0],a['dialogue']['k']]]
    assert all(z>0 for z in shift)
    z=torch.zeros_like(g)
    rank_backward(net,lst,block,a,0,z)
    assert all(v>0 for v in z.norm(dim=1)[4:])
    try:adam(lst)
    except AssertionError:pass
    else:raise AssertionError('CPU optimizer must be forbidden')
    assert not torch.cuda.is_initialized()
    return dict(kind='tiny synthetic adjoint only',fit=0,optimizer_steps=0,initial=kl,perturbed=shift,
                gradient_max_diff=diff,four_term_grad=d[:4].tolist(),finite_difference_max=error,partial_derivatives=384,
                torch_threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads(),cuda=False)
if __name__=='__main__':
    y=case();print(compact(y));save(D/'checks/cpu-objective.json',y)
