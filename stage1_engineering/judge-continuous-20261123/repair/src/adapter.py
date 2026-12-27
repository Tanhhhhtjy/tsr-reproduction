"""Evaluate the fixed rank-32 update using the two rank-16 FP32 reductions.

The parameters are the single serialized rank-32 PEFT adapter. Separate
reductions preserve each parent's accumulation order before the native BF16
residual cast. All other base and adapter operations are unchanged.
"""
import types
import torch
import torch.nn.functional as F
from peft import PeftModel
def project_a(layer,x):
    a=layer.weight
    return torch.cat((F.linear(x,a[:16]),F.linear(x,a[16:])),dim=-1)
def project_b(layer,x):
    b=layer.weight
    left=F.linear(x[...,:16].contiguous(),b[:,:16].contiguous())
    right=F.linear(x[...,16:].contiguous(),b[:,16:].contiguous())
    return left+right
def use_parent_reduction_order(model):
    count=0
    for name,m in model.named_modules():
        if not hasattr(m,'lora_A') or 'default' not in m.lora_A:continue
        assert m.r['default']==32 and m.scaling['default']==1 and name.endswith(('q_proj','v_proj'))
        a,b=m.lora_A['default'],m.lora_B['default']
        assert a.bias is None and b.bias is None and a.weight.dtype==b.weight.dtype==torch.float32
        a.forward=types.MethodType(project_a,a);b.forward=types.MethodType(project_b,b);count+=1
    assert count==64
    return model.requires_grad_(False).eval()
def attach_soup(base_model,folder):
    return use_parent_reduction_order(PeftModel.from_pretrained(base_model,str(folder),is_trainable=False))

