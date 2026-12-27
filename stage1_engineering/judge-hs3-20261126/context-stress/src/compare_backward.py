"""Independent CPU comparison across the original process and two identical restored native passes."""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT,load,dump
from safetensors.torch import load_file
import torch
def difference(a,b):
    assert a.keys()==b.keys()
    dot=0;left=0;right=0;sse=0;dmax=0;different=0;count=0;tensors=0
    for k,left_tensor in a.items():
        x=left_tensor.double();y=b[k].double()
        assert torch.isfinite(x).all() and torch.isfinite(y).all()
        delta=x-y
        tensors+=int(not torch.equal(x,y));dot+=(x*y).sum().item();left+=x.square().sum().item();right+=y.square().sum().item()
        dmax=max(dmax,delta.abs().max().item());sse+=delta.square().sum().item()
        different+=delta.count_nonzero().item();count+=delta.numel()
    return dict(exact=different==0,different_values=different,parameters=count,different_tensors=tensors,tensors=len(a),
      max_abs=dmax,relative_L2=math.sqrt(sse/left) if left else None,delta_L2=math.sqrt(sse),reference_norm=math.sqrt(left),
      cosine=dot/math.sqrt(left*right) if left*right else None)
def run():
    torch.set_num_threads(4);r=OUT/'raw';trace=load(OUT/'checks/restore-trace.json')
    report={};backward_equal=True;native_exact=True
    for i,order in enumerate(('AB','BA')):
        source=load_file(str(r/f'post-{order}-lora.safetensors'))
        a,b=[load_file(str(r/f'restored-{j}-{order}-lora.safetensors')) for j in range(2)]
        original=load_file(str(r/f'post-{order}.safetensors'))
        tip={}
        for j in range(2):
            out=load_file(str(r/f'restored-{j}-{order}-native.safetensors'))
            tip[str(j)]={k:torch.equal(out[k],original[k]) for k in out}
            native_exact &= all(tip[str(j)].values())
        u,v,noise=difference(source,a),difference(source,b),difference(a,b)
        report[order]=dict(original_vs_restore0=u,original_vs_restore1=v,restore0_vs_restore1=noise,logits_and_output_gradient_exact=tip)
        backward_equal&=u['exact'] and v['exact']
    dump(OUT/'checks/backward-comparison.json',dict(details=report,checkpoint_and_RNG_exact=trace['checkpoint_verified'] and trace['cpu_cuda_rng_exact'],
        original_full_parameter_gradients_bitwise_AB_BA=backward_equal,original_full_native_logits_and_loss_gradients_bitwise_AB_BA=native_exact,
        same_state_native_gradient_variability_both_orders=all(not v['restore0_vs_restore1']['exact'] for v in report.values()),
        external_api_calls=0,optimizer_updates=0))
if __name__=='__main__':run()
