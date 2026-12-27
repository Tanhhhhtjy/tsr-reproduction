"""One disposable training block or a fresh-process checkpoint readback. No epoch loop."""
import gc,hashlib,math,platform,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import *
from render import read_view
from objectives import assistant_logits,ce,teacher,forward_kl
from runtime import base,digest,messages,frozen
from common import read_rows
from peft import LoraConfig,get_peft_model,set_peft_model_state_dict
from safetensors.torch import load_file,save_file
import torch
import torch.nn.functional as F

def signature(named):
    h=hashlib.sha256()
    for n,p in named:
        h.update(n.encode());h.update(p.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()
def result_grads(named):
    values=[p.grad for _,p in named]
    assert all(v is not None and torch.isfinite(v).all() for v in values)
    return dict(max_abs=max(v.abs().max().item() for v in values),norm=math.sqrt(sum(v.double().square().sum().item() for v in values)),tensors=len(values))
def check_base(model,versions):
    for n,p in model.named_parameters():
        if n in versions:assert not p.requires_grad and p.grad is None and p._version==versions[n],n
def opt_fingerprint(opt):
    h=hashlib.sha256()
    for i,st in sorted(opt.state_dict()['state'].items()):
        for k,v in sorted(st.items()):h.update(f'{i}/{k}'.encode());h.update(v.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()
def adjoint_unit():
    a=torch.tensor([[1.5,-.2,1.1],[.3,2.4,-4]],dtype=torch.float64,device='cuda')
    s=torch.tensor([[.3,.7,-1.5],[1.1,-.5,.9]],dtype=torch.float64,device='cuda',requires_grad=True)
    out=forward_kl(a,s);p=a.softmax(-1);q=s.softmax(-1)
    ref=F.kl_div(s.log_softmax(-1),p,reduction='batchmean')
    grad,=torch.autograd.grad(out,s);expected=(q-p)/len(s)
    torch.testing.assert_close(out,ref,atol=1e-14,rtol=0);torch.testing.assert_close(grad,expected,atol=1e-14,rtol=0)
    reverse=forward_kl(s.detach(),a)
    assert abs(out.item()-reverse.item())>.01
    return dict(forward=out.item(),reverse=reverse.item(),reference=ref.item(),max_abs_grad_delta=(grad-expected).abs().max().item())
def seal_tensors(path,obj):
    p=path.with_suffix('.partial');save_file({k:v.detach().cpu().contiguous() for k,v in obj.items()},str(p));os.replace(p,path)
