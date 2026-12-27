"""Native rank-32 vs independent rank-16 P/L update paths inside the same network."""
import collections,hashlib,math,sys,time,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
def run():
    isolate('equivalence')
    import torch
    from peft import PeftModel
    from safetensors.torch import save_file
    from runtime import base,messages,digest,frozen
    from common import read_rows
    t=time.time();frozen()
    build=load(OUT/'checks/construction.json');assert build['passed'] and len(build['layers'])==64
    for k,h in build['adapter_files'].items():pin(soup_path()/k,h)
    model,tok=base();model=PeftModel.from_pretrained(model,str(soup_path()),adapter_name='soup',is_trainable=False)
    for key,label in [('parentP','P'),('parentL','L')]:
        p=Path(build['parents'][label]['directory'])
        for n in ('adapter_model.safetensors','adapter_config.json'):pin(p/n,build['parents'][label]['files'][n])
        model.load_adapter(str(p),adapter_name=key,is_trainable=False)
    model.set_adapter('soup');model.requires_grad_(False).eval()
    assert not any(p.requires_grad for p in model.parameters()) and not model.training
    versions={n:p._version for n,p in model.named_parameters()}
    target={n:m for n,m in model.named_modules() if hasattr(m,'lora_A') and 'soup' in m.lora_A}
    assert set(target)==set(build['layers'])
    for m in target.values():
        assert list(m.active_adapters)==['soup'] and m.scaling['soup']==1 and m.scaling['parentP']==m.scaling['parentL']==2
        for key,offset in [('parentP',0),('parentL',16)]:
            assert torch.equal(m.lora_A['soup'].weight[offset:offset+16],m.lora_A[key].weight)
            assert torch.equal(m.lora_B['soup'].weight[:,offset:offset+16],m.lora_B[key].weight)
    order=load(B/'schedule.json')['train_pair_order'];rows=read_rows()
    probes={'seeded-token-sequence':torch.randint(0,model.config.vocab_size,(37,),generator=torch.Generator().manual_seed(20261124)).tolist()}
    receipt=load(PARENTS['L']/'steps/0001.json')['views']
    for i in order[:2]:
        hist={'prompt':rows[i]['prompt'],'response_1':rows[i]['response_1'],'response_2':rows[i]['response_2'],'preference_strength':-1}
        for flip in (False,True):
            _,ids,_=messages(tok,hist,'judge',flip)
            old=next(r for r in receipt if r['row']==i and r['flip']==flip)
            assert digest(ids)==old['prefix_sha256']
            probes[f'train-{i}-'+('BA' if flip else 'AB')]=ids
    letters=[tok.encode(k,add_special_tokens=False)[0] for k in 'AB']
    details={};lastraw={};layers=collections.defaultdict(dict)
    def diff(a,b):
        d=(a-b).abs()
        return dict(max_abs=d.max().item(),reference_peak=b.abs().max().item(),relative_l2=(d.double().norm()/b.double().norm().clamp_min(1e-30)).item(),exact=torch.equal(a,b))
    def increment(m,k,x):
        return m.lora_B[k](m.lora_A[k](x.to(m.lora_A[k].weight.dtype)))*m.scaling[k]
    def native_hook(name):
        def hook(m,args,result):
            x=args[0]
            ref=.5*(increment(m,'parentP',x)+increment(m,'parentL',x))
            actual=increment(m,'soup',x)
            stats=diff(actual,ref);layers[probe][name]=stats
            torch.testing.assert_close(actual,ref,rtol=2e-5,atol=2e-6)
        return hook
    def reference(m,x,*args,**kwargs):
        z=m.base_layer(x,*args,**kwargs)
        return (z+.5*(increment(m,'parentP',x)+increment(m,'parentL',x))).to(z.dtype)
    def logits(ids):
        return model(torch.tensor([ids],device='cuda'),num_logits_to_keep=1,use_cache=False).logits[0,-1].float()
    raw={}
    with torch.inference_mode():
        hooks=[m.register_forward_hook(native_hook(n)) for n,m in target.items()]
        try:
            for probe,ids in probes.items():
                raw[probe]=logits(ids)
        finally:
            for h in hooks:h.remove()
        for m in target.values():m.forward=types.MethodType(reference,m)
        for probe,ids in probes.items():
            ref=logits(ids);actual=raw[probe]
            assert torch.isfinite(ref).all() and torch.isfinite(actual).all()
            d=diff(actual,ref);eps=torch.finfo(torch.bfloat16).eps
            # The checked FP64 matrices are identical up to summation order. The
            # native graph rounds to BF16 after each layer; report its discrepancy.
            assert d['relative_l2']<=eps and d['max_abs']<=2*eps*max(1.,d['reference_peak']),(probe,d)
            details[probe]=dict(**d,native_ab=actual[letters].tolist(),reference_ab=ref[letters].tolist(),prefix_sha256=digest(ids),prefix_tokens=len(ids),vocab=actual.numel(),within_native_tolerance=True)
            lastraw[probe+'.native']=actual.cpu().contiguous()
            lastraw[probe+'.reference']=ref.cpu().contiguous()
    for m in target.values():del m.forward
    assert all(p._version==versions[n] and p.grad is None and not p.requires_grad for n,p in model.named_parameters())
    assert all(len(layer)==64 for layer in layers.values()) and len(layers)==len(probes)==5
    vectors=OUT/'checks/equivalence-logits.safetensors';save_file(lastraw,str(vectors))
    put(OUT/'checks/equivalence.json',dict(passed=True,reference='separately loaded parent PEFT projections; mean of their scaled updates at each layer, common input; whole native LM run',construction=sha(OUT/'checks/construction.json'),adapter_files=build['adapter_files'],seed=20261124,probes=details,layers=layers,logit_file_sha256=sha(vectors),base_and_adapters_frozen=True,optimizer_steps=0,wall_s=time.time()-t,peak_GiB=torch.cuda.max_memory_allocated()/2**30,tf32=torch.backends.cuda.matmul.allow_tf32,source=sha(Path(__file__))))
if __name__=='__main__':run()

