"""Read saved native logits on CPU and independently calculate both loss terms."""
import math
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT, dump, isolate, load, pin, sha
import torch
from safetensors import safe_open

def verify():
    isolate()
    torch.set_num_threads(4)
    step=load(OUT/'checks/smoke-step.json')
    recovery=load(OUT/'checks/recovery.json')
    pairs=load(OUT/'inputs/pairs.json')
    raw=OUT/'raw'
    for name,digest in step['full_vocab_vectors'].items():
        pin(raw/name,digest)
    for name,digest in step['checkpoint_files'].items():
        pin(OUT/'smoke/checkpoint-0001'/name,digest)
    assert recovery['passed'] and recovery['checkpoint_files']==step['checkpoint_files']
    assert step['block_rows']==[r['row'] for r in pairs[:4]]
    assert load(OUT/'smoke/update-applied.json')['optimizer_steps']==1
    assert len(step['terms'])==8
    cpu_ce=[]
    labels={v['target'][-1]:v['answer_id'] for r in pairs for v in r['views']}
    with safe_open(raw/'judge-step.safetensors',framework='pt') as archive:
        assert len(archive.keys())==8
        for i,term in enumerate(step['terms']):
            row=pairs[i//2]
            view=row['views'][i%2]
            assert term['row']==row['row'] and term['flip']==view['flip'] and term['weight']==row['L_weight']
            assert term['target_ids']==view['target_ids'] and view['target_ids'][-1]==128001
            assert len(term['target_ids'])==term['target_tokens'] and term['prefix_sha256']==view['prefix_ids_sha256']
            logits=archive.get_tensor(f"{row['row']}-"+('BA' if i%2 else 'AB')).double()
            assert logits.shape==(len(view['target_ids']),128256)
            assert logits[-2,[labels['A'],labels['B']]].tolist()==term['answer_logits']
            targets=torch.tensor(view['target_ids'])
            per_token=logits.logsumexp(1)-logits[torch.arange(len(targets)),targets]
            mean=per_token.mean().item()
            assert math.isclose(mean,term['mean_ce'],abs_tol=1e-5)
            cpu_ce.append(mean)
    with safe_open(raw/'replay-step.safetensors',framework='pt') as arc:
        assert set(arc.keys())=={'bare_B0','reference','student_initial','student_after'}
        slices={name:arc.get_slice(name) for name in arc.keys()}
        n=step['replay_target_tokens']
        assert all(view.get_shape()==[n,128256] for view in slices.values())
        assert len(step['replay_input_ids'])-step['prefix_tokens']==n and step['replay_input_ids'][-1]==128001
        sum_kl=0
        for start in range(0,n,16):
            end=min(n,start+16)
            t=slices['reference'][start:end].double()
            for name in ('bare_B0','student_initial'):
                assert torch.equal(t,slices[name][start:end].double())
            student=slices['student_after'][start:end].double()
            pt=t.softmax(-1)
            # Native kl_div uses xlogy(target,target), independently of the GPU expression.
            sum_kl+=torch.nn.functional.kl_div(student.log_softmax(-1),pt,reduction='sum').item()
    kl=sum_kl/n
    assert kl>0 and abs(kl-step['post_KL'])<1e-12
    weighted=sum(.8*pairs[i//2]['L_weight']*ce/8 for i,ce in enumerate(cpu_ce))
    assert abs(weighted-step['total_loss'])<1e-5
    assert len(step['stress'])>=2
    audit=load(OUT/'checks/data.json')
    assert max(r.get('length',0) for r in step['stress'])==audit['max_sequence']
    assert max(r.get('target_tokens',0) for r in step['stress'])==audit['max_replay_tokens']
    assert max(r.get('target_tokens',0)+r.get('prefix_tokens',0) for r in step['stress'])==audit['max_replay_total']
    state=torch.load(OUT/'smoke/checkpoint-0001/optimizer.pt',map_location='cpu',weights_only=True)
    states=state['optimizer']['state']
    assert state['step']==1 and len(states)==128 and all(v['step'].item()==1 for v in states.values())
    assert all(torch.isfinite(v[k]).all() for v in states.values() for k in ('exp_avg','exp_avg_sq'))
    with safe_open(OUT/'smoke/checkpoint-0001/adapter_model.safetensors',framework='pt') as arc:
        assert len(arc.keys())==128
        for k in arc.keys():
            assert ('q_proj.lora_' in k or 'v_proj.lora_' in k) and torch.isfinite(arc.get_tensor(k)).all()
    assert recovery['additional_optimizer_steps']==0 and recovery['full_replay_logits_bitwise_equal']
    dump(OUT/'checks/independent-smoke.json',dict(verified=True,prefix_mask_from_frozen_ids=True,answer_label_ids=labels,
        logits_rows=n,vocabulary_size=128256,initial_three_logits_exact=True,initial_KL=0.,post_step_forward_KL=kl,
        post_KL_delta=abs(kl-step['post_KL']),view_CE=cpu_ce,weighted_objective=weighted,
        delta_from_GPU=abs(weighted-step['total_loss']),optimizer_tensors=128,restored_step=1,code_sha256=sha(Path(__file__))))
if __name__=='__main__':verify()
