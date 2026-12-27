"""PL's original q/v reductions, plus stock rank-32 k/o PEFT projections."""
import importlib.util
import types
from collections import Counter
from pathlib import Path
from paths import REPAIR,TEACHER
import torch
from peft import PeftModel

spec=importlib.util.spec_from_file_location('frozen_PL_adapter',REPAIR/'src/adapter.py')
pl=importlib.util.module_from_spec(spec)
spec.loader.exec_module(pl)

def family(name):
    matches=[kind for kind in 'qkvo' if f'.{kind}_proj.' in name+'.']
    assert len(matches)==1,name
    return matches[0]

def attach_capacity(model,folder):
    model=PeftModel.from_pretrained(model,str(folder),is_trainable=False)
    counts=Counter()
    for name,module in model.named_modules():
        if not hasattr(module,'lora_A') or 'default' not in module.lora_A:continue
        kind=family(name);counts[kind]+=1
        assert module.r['default']==32 and module.scaling['default']==1 and list(module.active_adapters)==['default']
        a,b=module.lora_A['default'],module.lora_B['default']
        assert a.weight.dtype==b.weight.dtype==torch.float32 and a.bias is b.bias is None
        if kind in ('q','v'):
            a.forward=types.MethodType(pl.project_a,a);b.forward=types.MethodType(pl.project_b,b)
    assert counts=={kind:32 for kind in 'qkvo'}
    return model.requires_grad_(False).eval()
