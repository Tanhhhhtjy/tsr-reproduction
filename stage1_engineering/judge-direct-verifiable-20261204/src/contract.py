"""Single-candidate D and differentiable closed/human BT. No model-loading entry point."""
import sys
from fractions import Fraction
from study import *
sys.path.insert(0,str(ENG/'judge-visibility-probe-20261129/src'))
sys.path.insert(0,str(ENG/'judge-qwen-self-20261130/src'))
import interface,design
MASS=dict(human=Fraction(3,5),program=Fraction(1,5),dialogue=Fraction(1,10),score=Fraction(1,10))
EVENTS=dict(human=1277,program=768,dialogue=639,score=638)
def coefficient(name):return MASS[name]*1277/EVENTS[name]
def d_layout(tok,question,target,original_anchor=False):
    return interface.layout(tok,dict(question=question,candidates=[target,''],peer_before_target=False,
                                     domain='closed' if original_anchor else 'open'),'D',0)
def natural_context(tok,xyz,generated,cap=10):
    if not generated or len(generated)>cap or set(generated[:-1])&{151645,151643}:raise ValueError('trajectory')
    eos=generated[-1] in (151645,151643)
    if not eos and len(generated)!=cap:raise ValueError('truncated trajectory')
    mark=design.first_score(tok,generated[:-1] if eos else generated)
    if mark is None:return None
    j,d=mark
    ids,mask,pos=xyz
    assert pos==list(range(len(ids))) and 15+d==generated[j]
    prefix=generated[:j]
    return ids+prefix,mask+[1]*j,list(range(len(ids)+j))
def utility(logits):
    import torch
    assert logits.shape[-1]==152064
    six=logits[...,15:21].double().softmax(-1)
    return (six*torch.arange(6,device=logits.device)).sum(-1)
def bt(chosen,rejected):
    import torch.nn.functional as F
    return F.softplus(utility(rejected)-utility(chosen))
def raw_kl(live,base):
    import torch
    assert live.shape[-1]==152064 and live.shape==base.shape and not base.requires_grad
    p=base.double().log_softmax(-1);q=live.double().log_softmax(-1)
    return (p.exp()*(p-q)).sum(-1).mean()
def blocks(pairs):
    human=read(JINPUT/'blocks.json')
    ordered=sorted(pairs,key=lambda r:ident('BT order 20261205',r['id']))
    events={(2*j+1)*1277//(2*len(ordered)):p['id'] for j,p in enumerate(ordered)}
    assert len(events)==len(ordered)==768
    return [dict(step=i+1,human=h['bt'],program=events.get(i),kl=h['kl']) for i,h in enumerate(human)]

def block_loss(block, program_index, human_logits, program_logits, kl_value):
    """Differentiable reference reduction. Callbacks receive only one direction at a time."""
    import torch
    if len(block['human'])!=4:raise ValueError('four original human slots required')
    parts=[]
    for row in block['human']:
        if not row['mask']:continue
        w=row['winner_slot'];pos=row['position']
        loss=bt(human_logits(pos,w),human_logits(pos,1-w))
        parts.append(float(coefficient('human')*Fraction(*row['weight'])/4)*loss)
    if block['program'] is not None:
        row=program_index[block['program']];w=row['winner_slot']
        parts.append(float(coefficient('program'))*bt(program_logits(row['keys'][w]),program_logits(row['keys'][1-w])))
    stream,key=block['kl']
    parts.append(float(coefficient(stream))*kl_value(stream,key))
    return torch.stack(parts).sum()
