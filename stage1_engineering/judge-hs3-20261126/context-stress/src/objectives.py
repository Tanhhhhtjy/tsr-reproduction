"""Native causal CE and token-mean forward KL. Only assistant prediction positions contribute."""
import torch
import torch.nn.functional as F

def assistant_logits(model,sequence,prefix_size):
    n=len(sequence)-prefix_size
    assert 1<=n and 1<=prefix_size and len(sequence)<=11264
    x=torch.tensor([sequence[:-1]],device='cuda')
    logits=model(input_ids=x,use_cache=False,num_logits_to_keep=n).logits[0]
    assert logits.shape==(n,128256)
    return logits

def ce(model,seq,n_prefix):
    logits=assistant_logits(model,seq,n_prefix).float()
    targets=torch.tensor(seq[n_prefix:],device=logits.device)
    return F.cross_entropy(logits,targets),logits

def forward_kl(teacher_logits,student_logits):
    if teacher_logits.requires_grad:raise ValueError('teacher must be detached')
    assert teacher_logits.shape==student_logits.shape
    t=F.log_softmax(teacher_logits.double(),dim=-1)
    s=F.log_softmax(student_logits.double(),dim=-1)
    return (t.exp()*(t-s)).sum(dim=-1).mean()

def teacher(model,seq,n_prefix):
    with model.disable_adapter(),torch.no_grad():
        return assistant_logits(model,seq,n_prefix).detach()
