"""Compare grouped KL and gradients to an independent full-vocabulary reference on CPU."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from distill import grouped,loss
import torch
from torch.nn import functional as F
def direct(logits,ids):
    p=logits.softmax(0)
    mask=torch.ones_like(p,dtype=torch.bool)
    mask[ids]=False
    return torch.cat((p[ids],p[mask].sum().view(1)))
def main():
    g=torch.Generator().manual_seed(20261123)
    o=torch.randn(2,19,dtype=torch.float64,generator=g)
    x=torch.randn(2,19,dtype=torch.float64,generator=g,requires_grad=True)
    keys=[[2,7],[12]]
    other=[direct(oi,k) for oi,k in zip(o,keys)]
    c=dict(verdict_logp=other[0].log().tolist(),eos_logp=other[1].log().tolist())
    value=loss(tuple(grouped(xi,k) for xi,k in zip(x,keys)),c)
    expected=sum(F.kl_div(direct(xi,k).log(),target,reduction='sum') for xi,k,target in zip(x,keys,other))/2
    a,=torch.autograd.grad(value,x);b,=torch.autograd.grad(expected,x)
    torch.testing.assert_close(a,b,rtol=1e-12,atol=1e-14)
    torch.testing.assert_close(value,expected,rtol=1e-12,atol=1e-14)
    identical=loss(tuple(grouped(oi,k) for oi,k in zip(o,keys)),c).item()
    assert abs(identical)<1e-14
    put(OUT/'checks/objective.json',dict(passed=True,cpu_float64=True,seed=20261123,
        loss=value.item(),reference=expected.item(),max_abs_gradient_difference=(a-b).abs().max().item(),
        self_KL=identical,reference_definition='sum probabilities after full-vocabulary softmax, then native KL',
        source=sha(Path(__file__)),objective_sha256=sha(SRC/'distill.py')))
if __name__=='__main__':main()
