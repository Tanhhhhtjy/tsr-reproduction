"""Independent CPU witness for zero k/o residuals and unchanged q/v at all 32 layers."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
import torch
import torch.nn.functional as F
from safetensors.torch import load_file

def main():
    isolate('factor-verification')
    old=load_file(str(TEACHER/'adapter_model.safetensors'))
    expanded=load_file(str(INIT/'adapter_model.safetensors'))
    cfg0=load(TEACHER/'adapter_config.json');cfg1=load(INIT/'adapter_config.json')
    assert set(cfg1['target_modules'])==set(cfg0['target_modules'])|{'k_proj','o_proj'}
    assert {k:v for k,v in cfg0.items() if k!='target_modules'}=={k:v for k,v in cfg1.items() if k!='target_modules'}
    rng=torch.Generator().manual_seed(20261123)
    outcomes=[]
    for layer in range(32):
        x=torch.randn((3,4096),generator=rng)
        for group in ('q','k','v','o'):
            prefix=f'base_model.model.model.layers.{layer}.self_attn.{group}_proj.lora_'
            an,bn=[prefix+t+'.weight' for t in 'AB']
            a,b=expanded[an],expanded[bn]
            if group in ('k','o'):
                assert an not in old and bn not in old and b.count_nonzero().item()==0
                h=F.linear(x,a)
                delta=F.linear(h,b)
                assert delta.count_nonzero().item()==0 and h.abs().max().item()>0
                outcomes.append([layer,group,0.0])
            else:
                assert torch.equal(a,old[an]) and torch.equal(b,old[bn])
                def update(aa,bb):
                    return F.linear(F.linear(x,aa[:16]),bb[:,:16])+F.linear(F.linear(x,aa[16:]),bb[:,16:])
                delta=(update(a,b)-update(old[an],old[bn])).abs().max().item()
                assert delta==0
                outcomes.append([layer,group,delta])
    put(OUT/'checks/factors.json',dict(passed=True,device='cpu',seed=20261123,rows=outcomes,
        qv_equal_projections=64,ko_zero_residual_projections=64,same_nontarget_config=True,script=sha(Path(__file__))))
if __name__=='__main__':main()
