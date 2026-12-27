"""Validate a checkpoint before its weights or optimizer are restored."""
from shared import read,sha

def validated_checkpoint(path,binding):
    rec=read(path/'commit.json')
    assert rec['binding']==binding and rec['step']==int(path.name)
    assert {'adapter/adapter_model.safetensors','state.pt'}<=rec['files'].keys()
    for key,expected in rec['files'].items():
        target=(path/key).resolve()
        assert target.is_relative_to(path.resolve()) and sha(target)==expected
    return rec

def save_optimizer_rng(path,step,next_block,optimizer,device_rng):
    import random
    import numpy as np
    import torch
    state=np.random.get_state()
    torch.save(dict(step=step,next_block=next_block,optimizer=optimizer.state_dict(),
                    cpu_rng=torch.get_rng_state(),cuda_rng=device_rng.get_rng_state_all(),
                    py=random.getstate(),np=(state[0],state[1].tolist(),*state[2:])),path)

def restore_optimizer_rng(path,step,next_block,optimizer,device_rng):
    import random
    import numpy as np
    import torch
    state=torch.load(path,map_location='cpu',weights_only=True)
    assert (state['step'],state['next_block'])==(step,next_block)
    optimizer.load_state_dict(state['optimizer'])
    random.setstate(state['py'])
    n=state['np']
    np.random.set_state((n[0],np.asarray(n[1],dtype=np.uint32),*n[2:]))
    torch.set_rng_state(state['cpu_rng'])
    device_rng.set_rng_state_all(state['cuda_rng'])
