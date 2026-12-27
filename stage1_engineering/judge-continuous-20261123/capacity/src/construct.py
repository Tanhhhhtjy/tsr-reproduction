"""Build one zero-increment initialization. Never modifies the teacher state."""
import math
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
isolate('construct')
import torch
from safetensors.torch import load_file,save_file

def main():
    shared=load(OUT/'checks/shared.json')
    for n,h in shared['teacher_files'].items():pin(TEACHER/n,h)
    cfg=load(TEACHER/'adapter_config.json')
    assert set(cfg['target_modules'])=={'q_proj','v_proj'} and cfg['r']==cfg['lora_alpha']==32
    assert cfg['lora_dropout']==0 and cfg['init_lora_weights'] is True
    parent=load_file(str(TEACHER/'adapter_model.safetensors'))
    initial=dict(parent);generator=torch.Generator(device='cpu').manual_seed(20261123)
    counts={k:0 for k in 'qkvo'};sizes={k:0 for k in 'qkvo'}
    # Self-attention k/v share output width; o/q share output width in Llama 3.1.
    for layer in range(32):
        for kind,source in [('k','v'),('o','q')]:
            template=f'base_model.model.model.layers.{layer}.self_attn.{source}_proj'
            new=template.replace(f'.{source}_proj',f'.{kind}_proj')
            a,b=(parent[f'{template}.lora_{factor}.weight'] for factor in 'AB')
            assert a.shape==(32,4096) and b.shape==(1024 if kind=='k' else 4096,32)
            init_a=torch.empty_like(a);torch.nn.init.kaiming_uniform_(init_a,a=math.sqrt(5),generator=generator)
            initial[f'{new}.lora_A.weight']=init_a
            initial[f'{new}.lora_B.weight']=torch.zeros_like(b)
    assert len(initial)==256
    for name,t in initial.items():
        kind=next(k for k in 'qkvo' if f'.{k}_proj.' in name)
        counts[kind]+=1;sizes[kind]+=t.numel()
        if kind in ('q','v'):assert torch.equal(t,parent[name])
        elif '.lora_B.' in name:assert torch.count_nonzero(t)==0
        else:assert torch.isfinite(t).all() and torch.count_nonzero(t)>0
    assert sum(sizes.values())==27262976 and all(n==64 for n in counts.values())
    cfg=dict(cfg,target_modules=['q_proj','k_proj','v_proj','o_proj'])
    INIT.mkdir(exist_ok=True)
    weights=INIT/'adapter_model.safetensors';config=INIT/'adapter_config.json'
    if not weights.exists():
        t=INIT/'pending.safetensors';save_file(initial,str(t),metadata={'format':'pt'});os.replace(t,weights)
    reloaded=load_file(str(weights))
    assert reloaded.keys()==initial.keys() and all(torch.equal(t,reloaded[key]) for key,t in initial.items())
    if config.exists():assert load(config)==cfg
    else:put(config,cfg)
    record=dict(passed=True,initial_files={p.name:sha(p) for p in [weights,config]},source_PL=shared['teacher_files'],
        qv_exact_tensors=128,ko_zero_B_matrices=64,ko_nonzero_A_matrices=64,shared_rank=32,alpha=32,trainable_by_projection=sizes,
        trainable_parameters=sum(sizes.values()),base_frozen=True,init_seed=20261123,
        construction='k/o A uses PEFT Kaiming-uniform(a=sqrt(5)), CPU generator, numeric layer order, k then o; B exactly zero',
        reduction='q/v original PL two rank-16 reductions; new k/o native PEFT rank-32',code=sha(Path(__file__)))
    put(OUT/'checks/construction.json',record)
if __name__=='__main__':main()
