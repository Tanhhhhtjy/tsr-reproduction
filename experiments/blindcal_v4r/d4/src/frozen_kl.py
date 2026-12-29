"""T=1 raw-teacher KL, reused from the Joint runtime."""
import torch

class FullVocabularyKL(torch.autograd.Function):
    @staticmethod
    def forward(ctx,current,anchor,chunk):
        if current.ndim!=2 or current.shape!=anchor.shape or not len(current) or chunk<1:raise ValueError('KL shapes')
        if anchor.requires_grad:raise ValueError('self-KL anchor must be frozen')
        ctx.save_for_backward(current,anchor);ctx.chunk=chunk
        total=current.new_zeros((),dtype=torch.float64)
        for start in range(0,len(current),chunk):
            lp=anchor[start:start+chunk].double().log_softmax(-1)
            lq=current[start:start+chunk].double().log_softmax(-1)
            total+=(lp.exp()*(lp-lq)).sum()
        return total/len(current)
    @staticmethod
    def backward(ctx,upstream):
        current,anchor=ctx.saved_tensors
        result=torch.empty_like(current);scale=upstream.double()/len(current)
        for start in range(0,len(current),ctx.chunk):
            q=current[start:start+ctx.chunk].double().softmax(-1)
            p=anchor[start:start+ctx.chunk].double().softmax(-1)
            result[start:start+ctx.chunk]=(scale*(q-p)).to(current.dtype)
        return result,None,None

def self_kl(current,anchor,chunk=2):
    return FullVocabularyKL.apply(current,anchor,chunk)
