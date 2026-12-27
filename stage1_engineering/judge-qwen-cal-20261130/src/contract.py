"""CPU-only rules; evidence root, natural next-token boundary and immutable routing."""
from pathlib import Path
from fractions import Fraction
import hashlib,json,re,sys
R=Path(__file__).resolve().parents[1]; E=R/'evidence'; ENG=R.parent
OLD=ENG/'judge-visibility-probe-20261129'; SELF=ENG/'judge-qwen-self-20261130'
A=SELF/'amended'; SINGLE=ENG/'judge-singlecal-20261129'; B=ENG/'judge-b1-20261123'
MODEL=OLD/'assets/qwen'; DEC=ENG.parent/'analysis/judge-qwen-cal-20261130/DECISION.md'
sys.path.insert(0,str(OLD/'src'));sys.path.insert(0,str(SELF/'src'))
import interface
from design import first_score
def load(p):return json.loads(p.read_bytes())
def put(p,obj):
    assert R in p.resolve().parents
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=1,allow_nan=False)+'\n');tmp.replace(p)
def sha(p):
    a=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(8<<20),b''):a.update(b)
    return a.hexdigest()
def hashstr(t):return hashlib.sha256(t.encode()).hexdigest()
def vec(x):
    import numpy as np
    return hashlib.sha256(np.asarray(x,dtype='<i4').tobytes()).hexdigest()
def natural(tok,output,eos=(151645,151643)):
    assert output and len(output)<=10 and (output[-1] in eos or len(output)==10) and not set(output[:-1]).intersection(eos)
    body=output[:-1] if output[-1] in eos else output
    result=first_score(tok,body)
    if result is None:return None
    step,digit=result
    return {'index':step,'prefix_ids':body[:step],'digit_id':15+digit}
def pair_gate(complete_on_both):
    return 0<=complete_on_both<=5105 and 100*complete_on_both>=95*5105
def gate(s):
    if not s['complete']:return 'INCOMPLETE'
    if not s['assets_compatible']:return 'HOLD_ENGINEERING'
    if s['stage']=='cache':return 'SMOKE' if pair_gate(s['paired']) else 'STOP_PREFIX'
    if s['stage']=='smoke':return 'FIT_FINAL_ONLY' if s['passed'] else 'HOLD_ENGINEERING'
    if s['stage']=='public':
        good=(s['instrument'] and s['anchor']==4 and s['short']>=65 and s['near']>=49 and s['long']>=146 and s['strict']>=232 and s['gain_lo']>0)
        return 'MEASURE_FROZEN_POOL' if good else 'STOP_PUBLIC'
    if s['stage']=='pool':return 'REVIEW_RETENTION_ONLY' if s['instrument'] and s['legal']>=12 and s['span']>=8 else 'STOP_POOL'
    raise ValueError('invalid stage')
class TemplateTap:
    """Capture the native verbatim template while calling the old renderer unchanged."""
    def __init__(self,tok):self.tok=tok;self.rendered=None
    def apply_chat_template(self,*args,**kwargs):
        self.rendered=self.tok.apply_chat_template(*args,**kwargs);return self.rendered
    def __getattr__(self,k):return getattr(self.tok,k)
def audited_layout(tok,question,target,slot):
    tap=TemplateTap(tok);c=['',''];c[slot]=target
    try:
        out=interface.layout(tap,dict(question=question,candidates=c,peer_before_target=False,domain='open'),'D',slot)
        assert out[2]==list(range(len(out[0]))) and out[1].count(0)==1184
        return out,True
    except AssertionError as exc:
        # Only diagnose a last-line capacity failure. Never suppress sentinel/layout failures.
        import traceback
        last=traceback.extract_tb(exc.__traceback__)[-1]
        if last.line!='assert mask[-1] and len(out)+80<=4096':raise
        ids=[];mask=[]
        for i,chunk in enumerate(re.split('('+re.escape(interface.PRIOR)+'|'+re.escape(interface.PEER)+')',tap.rendered)):
            if i%2:
                n={interface.PRIOR:128,interface.PEER:1056}[chunk];ids.extend([tok.pad_token_id]*n);mask.extend([0]*n)
            else:
                pieces=tok.encode(chunk,add_special_tokens=False);ids.extend(pieces);mask.extend([1]*len(pieces))
        assert len(ids)+80>4096 and mask[-1] and mask.count(0)==1184
        return (ids,mask,list(range(len(ids)))),False
def train_d_layout(tok,question,target,context=8192):
    """Exact D/open serialization. Only the capacity check is widened in the training draft."""
    if any(x in question or x in target for x in ('<|',interface.PRIOR,interface.PEER)):
        raise ValueError('reserved literal in D input')
    content=('Question: '+interface.compact(question)+'\nPrior from question alone (if present):\n'
             +interface.PRIOR+'\nTarget: '+interface.compact(target)+'\nOther response (context only):\n'
             +interface.PEER+'\n'+interface.RUBRIC+'\nScore only the target. Return exactly one line: Score: <integer from 0 to 5>.')
    native=tok.apply_chat_template([{'role':'system','content':interface.SYSTEM},{'role':'user','content':content}],add_generation_prompt=True,tokenize=False)
    left,rest=native.split(interface.PRIOR);mid,right=rest.split(interface.PEER)
    ids=[];mask=[]
    for chunk,padlen in ((left,128),(mid,1056),(right,0)):
        codes=tok.encode(chunk,add_special_tokens=False);ids.extend(codes);mask.extend([1]*len(codes))
        ids.extend([tok.pad_token_id]*padlen);mask.extend([0]*padlen)
    if not mask[-1] or len(ids)+80>context:raise ValueError('D physical context capacity')
    return ids,mask,list(range(len(ids)))
def section(zs,n,required):
    import math
    if len(zs)!=n:raise ValueError('incomplete package')
    obs=[z for z in zs if z is not None]
    if any(not math.isfinite(z) or not 0<=z<=1+1e-12 for z in obs):raise ValueError('invalid Z')
    return len(obs)>=required and min(obs)>=.5 and math.fsum(obs)/len(obs)>=.9
def valid_pair(left,right,safety):
    if safety not in (0,1):raise ValueError('invalid safety mask')
    return int(bool(safety and left is not None and right is not None))
def block_bt(logits,winners,weights,mask):
    """FP64 six-bin objective on [4,2,6]; reference for receipt and gradient checks."""
    import torch
    if logits.shape!=(4,2,6):raise ValueError('one original four-slot block required')
    s=(logits.double().softmax(-1)*torch.arange(6,device=logits.device)).sum(-1)
    k=torch.tensor(winners,device=s.device);i=torch.arange(4,device=s.device)
    d=s[i,k]-s[i,1-k]
    w=torch.tensor([float(Fraction(*v))*m for v,m in zip(weights,mask,strict=True)],device=s.device,dtype=torch.float64)
    return (w*torch.nn.functional.softplus(-d)).sum()/4
def exact_kl(teacher,student,chunk=32):
    """Dense test reference, token chunking only. Compute on assistant-target logits."""
    import torch
    if teacher.requires_grad or teacher.shape!=student.shape or teacher.ndim!=2 or not len(teacher):raise ValueError('invalid teacher/student')
    parts=[]
    for t,s in zip(teacher.split(chunk),student.split(chunk),strict=True):
        lp=torch.log_softmax(t.double(),dim=-1);lq=torch.log_softmax(s.double(),dim=-1)
        parts.append((lp.exp()*(lp-lq)).sum())
    return torch.stack(parts).sum()/len(student)
