from paths import *
import uuid
import torch
from peft import set_peft_model_state_dict
from safetensors.torch import load_file
def checkpoint(d,step,model,opt,lin):
    tmp=d/('pending-'+uuid.uuid4().hex);tmp.mkdir()
    model.save_pretrained(str(tmp),safe_serialization=True,save_embedding_layers=False)
    torch.save(dict(step=step,optimizer_state_dict=opt.state_dict(),cpu_rng=torch.get_rng_state(),gpu_rng=torch.cuda.get_rng_state(),lineage=lin),tmp/'optimizer.pt')
    cp=d/f'checkpoint-{step:04d}'
    if cp.exists():cp.rename(d/(cp.name+'.uncommitted.'+uuid.uuid4().hex))
    tmp.rename(cp)
    hashes={n:sha(cp/n) for n in ['adapter_model.safetensors','adapter_config.json','optimizer.pt']}
    put(d/'committed.json',dict(step=step,path=cp.name,hashes=hashes,lineage=lin))
def restore(d,model,opt,lin):
    last=verified_state(d)
    if last is None:return 0
    assert last['lineage']==lin
    p=d/last['path']
    set_peft_model_state_dict(model,load_file(str(p/'adapter_model.safetensors')))
    state=torch.load(p/'optimizer.pt',map_location='cpu',weights_only=True)
    assert state['lineage']==lin and state['step']==last['step']
    opt.load_state_dict(state['optimizer_state_dict'])
    torch.set_rng_state(state['cpu_rng']);torch.cuda.set_rng_state(state['gpu_rng'])
    return state['step']
