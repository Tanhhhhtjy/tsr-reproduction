"""CPU tiny graph only. No production model access, no CUDA, no optimizer step, no data loading."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import engine3 as rt,fit_plan as sched,joint,torch,copy,math,inspect,ast
def synthetic():
    h=dict(ids=[3,2,0,6,16,12],mask=[1,1,0,1,1,1])
    def pr(j):
        orders=[dict(ids=[*h['ids'],b],mask=h['mask']+[1],body=[u,6,11,13],mark=[22],next_mark=[25,30])for b,u in [(17,45),(32,26)]]
        return dict(winner=j%2,orders=orders)
    seq=dict(**h,target=[54,2,11,5,9])
    humans={}
    for j in range(4):
        x=pr(j);x['focus']=seq
        for i,u in enumerate(x['orders']):
            u.update(coords=[4,8],length=3,suffix=[4,26,j+4,34,15+i+j,51,30,8])
        humans['h'+str(j)]=x
    sample=dict(i=1,human=list(humans),program=['p1','p2','p3'],focus='h0',compare='h1',compare_order=1,solve=['s1','s2'],dialogue='g')
    sample['weights']=list(map(float,sched.coefficients(sample,209)))
    sample['lane']=sched.placement(sample,{k:dict(pair_input=2100+i*30,blind_input=201+i)for i,k in enumerate(humans)},{},{})
    sample['extract']=['c0','c1']
    for j in range(2):sample['lane'][j].append(['extract','c'+str(j)])
    return dict(people=humans,extract={'c0':seq,'c1':seq},program={k:pr(i)for i,k in enumerate(sample['program'])},anchors={'g':seq},
                solves={k:seq for k in sample['solve']},steps=[sample])
def compare(net,params,pack,dev,perturbed):
    block=pack['steps'][0]
    ranks=[rt.prepack(net,pack,i,dev) for i in (0,1)]
    assert all(any(c[0]=='human' for c in r.data)for r in ranks)
    if not perturbed:
        kl={a:n for r in ranks for a,n in rt.kl_zero(net,r).items()}
        assert kl==dict(focus=0.,compare=0.,dialogue=0.)
    shape=sum(t.numel()for t in params)
    g=torch.zeros((2,7,shape),dtype=torch.float32)
    records=[rt.copy_telemetry(rt.local_backward(net,params,r,block,g[r.rank]))for r in ranks]
    agg=g.sum(0);eff,measure=joint.compatibility(agg)
    assert torch.isfinite(agg).all()and all(z>0 for z in agg.norm(dim=1)[:4])
    assert (torch.count_nonzero(agg[4:])>0).item()==perturbed
    if perturbed:assert min(agg.norm(dim=1)[4:]).item()>0
    weights=block['weights']
    # Single-graph oracle with the sums reconstructed from the program, human and anchor events.
    flat={k:x for r in ranks for k,x in r.data.items()}
    assert len(flat)==4+3+2+3+2
    total=0.
    for k in block['human']:
        total=total+weights[0]*joint.paired_loss(net,flat['human',k,None])[0]
    for k in block['program']:
        v,z,_=joint.paired_loss(net,flat['program',k,None])
        total=total+weights[1]*v+.2*weights[3]*z
    for k in block['extract']:total=total+384*.08/(288*2)*joint.solve_loss(net,flat['extract',k,None])
    for k in block['solve']:total=total+weights[2]*joint.solve_loss(net,flat['solve',k,None])
    raw=[]
    for idx,key in enumerate(['focus','compare','dialogue'],4):
        batch=flat[key,block[key],1 if key=='compare'else None]
        with torch.no_grad(),net.disable_adapter():base=joint.project_seq(net,batch).double().log_softmax(-1)
        active=joint.project_seq(net,batch).double().log_softmax(-1)
        expected=(base.exp()*(base-active)).sum(-1).mean()
        total=total+weights[idx]*expected
        raw.append(expected.detach().item())
    objective=sum(r['coefficient']*r['raw']for rec in records for r in rec['scalars'])
    expected_grad=torch.cat([v.reshape(-1)for v in torch.autograd.grad(total,params)])
    assert abs(objective-total.detach().item())<1e-6
    diff=(expected_grad-eff).abs().max().item()
    assert torch.allclose(expected_grad,eff,rtol=3e-4,atol=3.e-6)
    return dict(parallel_vs_full_grad_max=diff,lane_objective=objective,terms=[t.item() for t in agg.norm(dim=1)],
                five_stream_ratio=measure[12].item(),oracle_kl=raw)
def check():
    hidden_cpu()
    assert not torch.cuda.is_initialized()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(127)
    from transformers import Qwen2Config,Qwen2ForCausalLM
    cfg=Qwen2Config(vocab_size=96,hidden_size=64,intermediate_size=128,num_hidden_layers=2,num_attention_heads=4,
                    num_key_value_heads=2,max_position_embeddings=128,pad_token_id=0,attention_dropout=0.)
    cfg._attn_implementation='sdpa'
    net,pars=joint.lora(Qwen2ForCausalLM(cfg),False)
    param=tuple(pars.values());device=torch.device('cpu')
    pack=synthetic();before=compare(net,param,pack,device,False)
    with torch.no_grad():next(v for k,v in pars.items()if 'lora_B' in k).fill_(.07)
    after=compare(net,param,pack,device,True)
    assert all(a>0 for a in after['oracle_kl']) and before['oracle_kl']==[0.,0.,0.]
    try:joint.adam(param)
    except AssertionError:rejected=True
    else:raise AssertionError('optimizer must reject host tensors')
    try:rt.validate_start({},F/'run')
    except PermissionError:blocked=True
    else:raise AssertionError('must require a future actual lease')
    assert not torch.cuda.is_initialized()
    for name in ['local_backward','apply_step','lane_training','adam','prepack']:
        src=inspect.getsource(getattr(rt,name,None) or getattr(rt.micro,name))
        assert not any(x in src for x in ('DataLoader','offload_optimizer','device_map="auto"','load_in_8bit','load_in_4bit','cpu_adam'))
    init=inspect.getsource(joint.adam)
    assert 'fused=True' in init and 't.is_cuda' in init
    assert 'dist.ReduceOp.SUM' in inspect.getsource(rt.lane_training)
    result=dict(static_only=True,cuda=False,threads=[torch.get_num_threads(),torch.get_num_interop_threads()],
       synthetic_gradients_only=True,pretrained_model_loaded=False,fit_steps=0,tiny_before=before,tiny_after_synthetic_perturbation=after,
       blocked_cpu_adam=rejected,blocked_unleased_entry=blocked,optimizer='torch.optim.AdamW(fused=True)',sequence_packing='all tokens prepacked',
       gpu_dynamic_witness='pending full-fit lease, after D2',n_real_qv=48*16*(5120+5120+5120+1024),
       full_fp32_moments_and_steps_bytes=12582912*8+192*4,
       hashes={p.name:hashfile(p)for p in [Path(__file__),HERE_F/'engine3.py',D/'src/joint.py',D/'src/micro.py']})
    assert result['n_real_qv']==12582912
    save(V3/'checks/gradient.json',result)
    print(compact(dict(zero=before['oracle_kl'],after=after['oracle_kl'],largest=max(x['parallel_vs_full_grad_max']for x in (before,after)))))
if __name__=='__main__':check()
