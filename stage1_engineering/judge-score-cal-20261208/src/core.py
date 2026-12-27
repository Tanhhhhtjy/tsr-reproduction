"""ScoreCal contract and forward/replay primitives. Importing this module never loads a model."""
import hashlib
import json
import math
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

import numpy as np
import torch

HOME = Path(__file__).resolve().parents[1]
ROOT = HOME.parents[1]
ENG = HOME.parent
VERIFY = ENG / 'judge-verify-cal-20261207'
DIRECT = ENG / 'judge-direct-verifiable-20261204'
PUBLIC = ENG / 'judge-verify-then-score-20261206/public'
sys.path.insert(0, str(VERIFY/'src'))
import rules as parent
from trace_checks import semantic

read, sha = parent.read, parent.sha
MASS = dict(human=Fraction(11,20), program=Fraction(1,5), open_kl=Fraction(3,20), dialogue=Fraction(1,10))
EOS = {151643,151645}
def save(path, value):
    p=HOME/path
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2)+'\n')
    tmp.replace(p)

def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def layout_signature(ids,mask,positions):
    if len(ids)!=len(mask) or not set(mask)<={0,1} or list(positions)!=list(range(len(ids))):
        raise ValueError('physical layout mismatch')
    h=hashlib.sha256(np.asarray(ids,dtype='<i4').tobytes())
    h.update(bytes(mask));h.update(np.asarray(positions,dtype='<i4').tobytes())
    return h.hexdigest()

def spans(ids,stop,decode):
    if not ids or len(ids)>192 or EOS.intersection(ids[:-1]) or stop not in ('EOS','CAP'):
        raise ValueError('invalid generation')
    if (stop=='EOS')!=(ids[-1] in EOS) or (stop=='CAP' and len(ids)!=192):
        raise ValueError('stop does not match token tape')
    seq=ids[:-1] if stop=='EOS' else ids
    hits=parent.marks(seq,decode)
    if not hits:return dict(mark=None,body_end=None,score=None,body=None)
    j=hits[0]; prefix=decode(seq[:j])
    body=prefix[:prefix.rindex('Score:')]
    end=max(i for i in range(j+1) if body.startswith(decode(seq[:i])))
    return dict(mark=j,body_end=end,score=seq[j]-15,body=body)

def tensor_hash(t):
    t=t.detach().to('cpu').contiguous()
    h=hashlib.sha256(f'{t.dtype}/{tuple(t.shape)}/'.encode())
    h.update(t.view(torch.uint8).numpy().tobytes())
    return h.hexdigest()

def receipt(binding,ids,stop,row,decode):
    # 'binding' must be constructed independently of the generated continuation.
    required={'key','layout','model','tokenizer','instruction','runtime','batch','context'}
    if set(binding)!=required:raise ValueError('incomplete cache provenance')
    pos=spans(ids,stop,decode)
    if (pos['mark'] is None)!=(row is None):raise ValueError('natural score row missing/spurious')
    if row is not None and (row.shape!=(152064,) or not torch.isfinite(row).all() or int(row.argmax())!=ids[pos['mark']]):
        raise ValueError('wrong full-vocabulary digit row')
    native={k:v for k,v in pos.items() if k!='body'}
    record=dict(binding=binding,ids=list(ids),stop=stop,coords=native,score_row=None if row is None else tensor_hash(row))
    return dict(record=record,sha256=fingerprint(record))

def compare_online(online,cached,binding,row,decode):
    rebuilt=receipt(binding,cached['record']['ids'],cached['record']['stop'],row,decode)
    if rebuilt!=cached or online!=rebuilt:raise ValueError('online/cache replay mismatch')
    return True

def bind_program(pair,receipts,decode,gold,foil):
    keys=pair['keys'];w=pair['winner_slot']
    if len(keys)!=2 or len(set(keys))!=2 or w not in (0,1):raise ValueError('invalid pair')
    reject=[]
    for slot,k in enumerate(keys):
        r=receipts[k];v=r['record']
        if r['sha256']!=fingerprint(v) or v['binding']['key']!=k:raise ValueError('wrong receipt/key')
        s=spans(v['ids'],v['stop'],decode);d=s['score']
        if d is None:reject.append([k,'no_score']);continue
        positive=slot==w
        if (positive and d<2) or (not positive and d>2):reject.append([k,'digit'])
        veto=semantic(s['body'],str(gold),str(foil))
        if veto['true_veto' if positive else 'false_veto']:reject.append([k,'reversed_body'])
    return dict(id=pair['id'],active=not reject,reasons=reject,refs=[receipts[k]['sha256'] for k in keys])

def bind_humans(blocks,receipts):
    # Ignore prefix eligibility from the previous, different interface.
    safe={f"{h['position']:04d}-{j}" for b in blocks for h in b['human'] if h['safety_mask'] for j in (0,1)}
    if len(safe)!=10210 or set(receipts)!=safe:raise ValueError('safety or receipt coverage mismatch')
    active=set()
    for key,r in receipts.items():
        v=r['record']
        if v['binding']['key']!=key or fingerprint(v)!=r['sha256']:raise ValueError('human row mismatch')
    for b in blocks:
        for h in b['human']:
            if h['safety_mask'] and all(receipts[f"{h['position']:04d}-{j}"]['record']['coords']['mark'] is not None for j in (0,1)):
                active.add(h['position'])
    return active

def schedule(blocks,pairs,active_program,active_human,open_anchors,program_anchors=None):
    if len(open_anchors)!=96 or len(set(open_anchors))!=96:raise ValueError('OPEN anchor coverage')
    if program_anchors is not None and (len(set(program_anchors))!=48 or len(program_anchors)!=48 or set(program_anchors)&set(open_anchors)):
        raise ValueError('program anchor bank')
    safe={h['position'] for b in blocks for h in b['human'] if h['safety_mask']}
    if len(safe)!=5105 or not active_human<=safe or len(active_human)<4850:raise ValueError('human D0 coverage')
    if not active_program:raise ValueError('empty program stream')
    opens=0;body_events=0;program_events=0
    for old,base in zip(parent.schedule(blocks,pairs,{},active_program),blocks,strict=True):
        human=[dict(position=h['position'],row=h['row'],active=h['position'] in active_human,
                    weight=h['weight'],winner_slot=h['winner_slot']) for h in old['human']]
        kind=old['kl']
        if kind=='open_kl':
            body_events+=1
            if program_anchors is not None and body_events%3==0:
                kind='program_kl';key=program_anchors[program_events%48];program_events+=1
            else:
                key=open_anchors[opens%96];opens+=1
        else:key=base['kl'][1]
        yield dict(step=old['step'],human=human,source=old['source'],views=old['views'],
                   program=old['program'],kl=[kind,key])
    if body_events!=638:raise ValueError('wrong number of body KL events')

def coefficients(n_program,split=False):
    if not 1<=n_program<=1152:raise ValueError('empty/out-of-range program bank')
    counts={'human':1277,'program':n_program,'open_kl':638,'dialogue':639}
    mass=dict(MASS)
    if split:
        counts.update(open_kl=426,program_kl=212)
        mass.update(open_kl=Fraction(1,10),program_kl=Fraction(1,20))
    return {k:m*1277/counts[k] for k,m in mass.items()}

def expected_score(row,tau=3):
    if row.ndim!=1 or row.shape[0]<21 or tau not in (1,3):raise ValueError('score shape or temperature')
    logits=row[15:21].double()/tau
    return logits.softmax(0) @ torch.arange(6,dtype=logits.dtype,device=row.device)

def bt(preferred,rejected):
    return torch.nn.functional.softplus(expected_score(rejected)-expected_score(preferred))

def full_kl(student,teacher):
    if student.shape!=teacher.shape or student.ndim!=2 or not student.shape[0] or student.shape[1]!=152064:
        raise ValueError('KL requires native rows on matching prefix/positions')
    teach=teacher.detach().float().log_softmax(-1);stud=student.float().log_softmax(-1)
    return (teach.exp()*(teach-stud)).sum(-1).mean()

def step_terms(block,lookup,score_rows,anchor_rows,coef):
    """Yield once per active pair/anchor for microbatch backward, then one external optimizer step."""
    for h in block['human']:
        if h['active']:
            w=h['winner_slot'];keys=[f"{h['position']:04d}-{j}" for j in (w,1-w)]
            yield 'human',float(coef['human']*Fraction(*h['weight'])/4)*bt(*(score_rows(k) for k in keys))
    for vid in block['program']:
        p=lookup[vid];w=p['winner_slot'];keys=p['keys']
        yield 'program',float(coef['program'])*bt(score_rows(keys[w]),score_rows(keys[1-w]))
    kind,key=block['kl']
    yield kind,float(coef[kind])*full_kl(*anchor_rows(kind,key))

def gradient_review(ratio,cosine,clip,*,positive_bt,finite,sat_pairs,sat_has_gradient):
    if len(ratio)!=32 or len(clip)!=32 or not cosine:raise ValueError('incomplete gradient witness')
    if not np.isfinite([*ratio,*cosine,*clip]).all():finite=False
    flags={'nonfinite':not finite,'zero_supervised_signal':not positive_bt,
           'strong_cancellation':bool(np.median(ratio)<.20),'negative_supervised_cosine':bool(np.median(cosine)<-.25),
           'clip_dominates':sum(float(s)<.25 for s in clip)>=24,
           'saturated_signal_zero':bool(sat_pairs and not sat_has_gradient)}
    return flags
