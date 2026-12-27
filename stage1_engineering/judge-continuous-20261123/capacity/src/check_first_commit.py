import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
import torch
from safetensors.torch import load_file

def main():
    isolate('checkpoint-readback')
    d=arm_dir(ARM);names=('adapter_model.safetensors','adapter_config.json','optimizer.pt')
    zero=d/'checkpoint-0000';cp=d/'checkpoint-0064';lineage=load(d/'lineage.json')
    def weights(path):return load_file(str(path/'adapter_model.safetensors'))
    start,teacher,current=map(weights,(zero,INIT,cp))
    assert start.keys()==teacher.keys()==current.keys()
    assert len(start)==256 and all(torch.equal(t,teacher[n]) for n,t in start.items())
    changed=sum(not torch.equal(t,current[k]) for k,t in start.items())
    assert changed and all(torch.isfinite(t).all() for t in current.values())
    state=torch.load(cp/'optimizer.pt',map_location='cpu',weights_only=True)
    assert state['step']==64 and state['lineage']==lineage
    assert all(state[k].numel()>0 for k in ('gpu_rng','cpu_rng'))
    opt=state['optimizer_state_dict']
    assert len(opt['state'])==256 and all(x['step'].item()==64 for x in opt['state'].values())
    g,=opt['param_groups'];assert g['lr']==1e-5 and g['betas']==(.9,.999) and g['eps']==1e-8 and g['weight_decay']==.01
    put(OUT/'checks/first-commit.json',dict(verified=True,step=64,initial_tensors_equal_to_capacity_init=256,
        changed_adapter_tensors=changed,finite_adapter=True,optimizer_states=256,optimizer_step=64,
        cpu_and_cuda_rng_saved=True,base_update_permitted=False,hashes={n:sha(cp/n) for n in names}))
if __name__=='__main__':main()
