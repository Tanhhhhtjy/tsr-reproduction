"""CPU numerical contract only. No model, no generated replay token."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from blocks import objective_loss
sys.path.insert(0,str(OLD/'formal/src'))
from losses import self_kl,assistant_logits
import torch
def main():
    assert os.environ['CUDA_VISIBLE_DEVICES']==''
    torch.set_num_threads(1);g=torch.Generator().manual_seed(20261202)
    def test(n):
        anchor=torch.randn(n,152064,generator=g)
        current=anchor.clone().requires_grad_(True)
        init=self_kl(current,anchor,2);init.backward();assert init.item()==0 and current.grad.abs().max().item()==0
        student=(anchor+.3*torch.randn(anchor.shape,generator=g)).requires_grad_(True)
        val=self_kl(student,anchor,2);val.backward();grad=student.grad.detach().clone();student.grad=None
        p=anchor.double().log_softmax(-1);q=student.double().log_softmax(-1)
        dense=(p.exp()*(p-q)).sum()/n;dense.backward()
        err=((grad-student.grad).norm()/student.grad.norm()).item()
        assert abs(val.item()-dense.item())<1e-12 and err<=1e-5 and val.item()>0 and anchor.grad is None
        return dict(positions=n,initial_kl=init.item(),dense_relative_gradient_error=err,perturbed_kl=val.item())
    results=dict(dialogue=test(5),score=test(1))
    pieces=[torch.tensor(float(x),requires_grad=True) for x in range(13)]
    obj=objective_loss(pieces[:6],pieces[6:11],*pieces[-2:]);obj.backward()
    assert all(abs(t.grad.item()-v)<1e-7 for t,v in zip(pieces,[.4/6]*6+[.4/5]*5+[.1,.1]))
    x=torch.arange(10).reshape(10,1);assert assistant_logits(x,7,torch.arange(3)).flatten().tolist()==[6,7,8]
    save(E/'kl-cpu.json',dict(fixtures=results,vocab=152064,dtype_reduce='float64',initial_Cal_measured=False,real_logits_equality_required_both=True,measured_GPU_seconds=0))
if __name__=='__main__':main()
