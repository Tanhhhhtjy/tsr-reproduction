"""Two grouped next-token distributions. No human preference value is an input."""
import torch
from runtime import messages,digest

def prefix(tok,item,flip):
    # Native formatter also returns a training label; discard it. The sentinel
    # only satisfies its directed-pair API and cannot affect the rendered input.
    row={k:item[k] for k in ('prompt','response_1','response_2')}
    row['preference_strength']=-1
    return messages(tok,row,'judge',flip)[1]

def letters(tok):
    ids=[tok.encode(s,add_special_tokens=False) for s in ('A','B')]
    assert all(len(v)==1 for v in ids) and len({ids[0][0],ids[1][0],tok.eos_token_id})==3
    return [x[0] for x in ids]

def grouped(row,ids):
    selected=row[ids]
    rest=row.clone()
    rest[ids]=-torch.inf
    return torch.cat((selected,rest.logsumexp(0).view(1))).double().log_softmax(0)

def read(model,pref,letter,ab,eos):
    x=torch.tensor([pref+[letter]],device='cuda')
    z=model(input_ids=x,use_cache=False,num_logits_to_keep=2).logits[0].float()
    assert z.shape[0]==2
    return grouped(z[0],ab),grouped(z[1],[eos]),z[0,ab]

def kl(student,teacher):
    return (teacher.exp()*(teacher-student)).sum()

def loss(student, cached):
    v,e=student
    vt=torch.tensor(cached['verdict_logp'],dtype=v.dtype,device=v.device)
    et=torch.tensor(cached['eos_logp'],dtype=e.dtype,device=e.device)
    return (kl(v,vt)+kl(e,et))/2
