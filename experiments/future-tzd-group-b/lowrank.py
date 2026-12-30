"""Merge one unmodified PEFT LoRA into a vLLM 0.6 Llama in memory before any prefill."""
from common import *
def merge(lm,folder,model):
    import torch
    from safetensors.torch import load_file
    file=folder/'adapter_model.safetensors'
    receipt=json.loads((folder/'receipt.json').read_text())
    config=json.loads((folder/'adapter_config.json').read_text())
    assert receipt['base']==model and receipt['adapter_sha']==fh(file)
    assert config['r']==receipt['rank'] and not config.get('use_rslora') and not config.get('use_dora')
    scale=config['lora_alpha']/config['r']
    weights=load_file(str(file),device='cpu')
    assert len(weights)==32*7*2
    used=set();stats=[]
    with torch.no_grad():
        torch.backends.cuda.matmul.allow_tf32=False
        for i,layer in enumerate(lm.model.layers):
            for section,mod,parts in [
              ('self_attn','qkv_proj',[('q_proj',4096),('k_proj',1024),('v_proj',1024)]),
              ('self_attn','o_proj',[('o_proj',4096)]),
              ('mlp','gate_up_proj',[('gate_proj',14336),('up_proj',14336)]),
              ('mlp','down_proj',[('down_proj',4096)])]:
                target=getattr(getattr(layer,section),mod).weight
                offset=0
                for name,size in parts:
                    key=f'base_model.model.model.layers.{i}.{section}.{name}.lora_'
                    ua,ub=key+'A.weight',key+'B.weight'
                    A,B=(weights[k].to('cuda',dtype=torch.float32) for k in (ua,ub))
                    used.update([ua,ub])
                    view=target[offset:offset+size]
                    assert B.shape==(size,config['r']) and A.shape==(config['r'],view.size(1))
                    delta=(B@A)*scale
                    merged=(view.float()+delta).to(view.dtype)
                    stats.append(torch.stack([delta.square().sum(),(view!=merged).sum().float()]))
                    view.copy_(merged)
                    offset+=size
                assert offset==target.shape[0]
    assert used==set(weights)
    total=torch.stack(stats).sum(0).cpu().tolist()
    assert all(math.isfinite(v) and v>0 for v in total)
    print('MERGED',model,folder,len(used),total)
    return dict(source=folder.name,sha=fh(file),rank=config['r'],tensors=len(used),delta_l2=math.sqrt(total[0]),changed_approx=int(total[1]))
