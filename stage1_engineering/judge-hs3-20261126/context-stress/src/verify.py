"""Reconstruct masked CE, its derivative, KL, gradient norms and the first Adam moments on CPU."""
import math
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT,load,pin,dump,isolate
import torch
from safetensors.torch import load_file

def norm(tensors):
    assert all(torch.isfinite(t).all() for t in tensors)
    return math.sqrt(sum(t.double().square().sum().item() for t in tensors))

def verify():
    isolate()
    torch.set_num_threads(4)
    ref=load(OUT/'checks/smoke-step.json');recover=load(OUT/'checks/recovery.json')
    raw=OUT/'raw';ck=OUT/'smoke/checkpoint-0001'
    for name,h in ref['raw_sha256'].items():pin(raw/name,h)
    for name,h in ref['checkpoint_files'].items():pin(ck/name,h)
    frozen=load(OUT/'inputs/longest.json');prev=OUT.parent/'preflight'
    block=[frozen,*load(prev/'inputs/pairs.json')[:3]]
    assert len({r['pair'] for r in block})==4
    def ce(archive,expected,check_gradient):
        data=load_file(str(raw/archive))
        z=data['logits'].double();y=data['targets']
        assert y.tolist()==expected and y[-1].item()==128001 and z.shape==(len(expected),128256)
        logp=z-z.logsumexp(1,keepdim=True)
        value=-logp.gather(1,y[:,None]).mean().item()
        if not check_gradient:return value
        analytic=logp.exp();analytic[torch.arange(len(y)),y]-=1;analytic/=len(y)
        observed=data['logit_gradient'].double()
        error=(analytic-observed).abs().max().item()
        assert error<1e-8
        return value,error
    long_results=[]
    for tag in ('initial','post'):
        for i,v in enumerate(frozen['views']):
            order=('AB','BA')[i];prefix=f'{tag}-{order}'
            actual,err=ce(prefix+'.safetensors',v['target_ids'],True)
            gpu=ref[tag][i]
            assert abs(actual-gpu['CE'])<1e-5
            saved=load_file(str(raw/(prefix+'-lora.safetensors')))
            assert len(saved)==128 and all('lora_' in k for k in saved)
            g=norm(list(saved.values()))
            assert math.isclose(g,gpu['gradient']['norm'],rel_tol=1e-10) and g>0
            long_results.append(dict(stage=tag,order=order,cpu_CE=actual,logit_gradient_error_max=err,all_lora_norm=g,all_finite=True))
    loss=0
    for i,gpu in enumerate(ref['mixed']):
        item=block[i//2];v=item['views'][i%2]
        assert gpu['pair']==item['pair'] and gpu['flip']==v['flip']
        n=ce(f'mixed-{i}.safetensors',v['target_ids'],False)
        assert abs(n-gpu['CE'])<1e-5;loss+=.8/8*n
    replay=load_file(str(raw/'replay.safetensors'))
    t=replay['reference'];assert torch.equal(t,replay['student_before']) and t.shape==(ref['replay_positions'],128256)
    post=replay['student_after'];kl=0.
    for i in range(0,len(t),8):
        kl+=torch.nn.functional.kl_div(post[i:i+8].double().log_softmax(-1),t[i:i+8].double().softmax(-1),reduction='sum').item()
    kl/=len(t);assert abs(kl-ref['post_replay_KL'])<1e-12
    grads=load_file(str(raw/'mixed-unclipped-lora.safetensors'));gradnorm=norm(list(grads.values()))
    assert math.isclose(gradnorm,ref['preclip_gradient']['norm'],rel_tol=1e-10)
    assert math.isclose(gradnorm,ref['clip_reported_norm'],rel_tol=1e-5)
    cfg=load(OUT/'inputs/config.json')
    factor=min(1,cfg['clip_grad_norm']/(ref['clip_reported_norm']+1e-6))
    checkpoint=torch.load(ck/'optimizer.pt',map_location='cpu',weights_only=True)
    expected_names=[f'base_model.model.model.layers.{i}.self_attn.{proj}.lora_{axis}.default.weight' for i in range(32) for proj in ('q_proj','v_proj') for axis in 'AB']
    assert set(expected_names)==set(grads)
    max_err=[0,0];states=checkpoint['optimizer']['state']
    for i,name in enumerate(expected_names):
        state=states[i];assert state['step'].item()==1
        g=grads[name].double()*factor
        for j,(key,power,beta) in enumerate(zip(('exp_avg','exp_avg_sq'),(1,2),cfg['betas'])):
            actual=state[key].double();want=g.pow(power)*(1-beta)
            max_err[j]=max(max_err[j],(actual-want).abs().max().item())
            torch.testing.assert_close(actual,want,rtol=1e-5,atol=1e-12)
    assert checkpoint['cursor']==ref['cursor']==recover['cursor']
    assert recover['additional_optimizer_steps']==0 and recover['long_logits_and_gradients_bitwise_exact_AB_BA']
    dump(OUT/'checks/independent.json',dict(passed=True,long_results=long_results,views=8,
         native_vocab=128256,initial_KL=0.,post_KL=kl,mixed_weighted_loss=loss,mixed_gradient_norm=gradnorm,
         all_128_optimizer_first_and_second_moments_verified=True,optimizer_moments_max_abs_error=max_err,
         checkpoint_cursor_and_recovery_verified=True,raw_files_rehashed=len(ref['raw_sha256'])))
if __name__=='__main__':verify()
