"""CPU renderer and prospective statistics. No weights, model calls or sampling."""
import hashlib
import itertools
import json
import math
import re
from functools import lru_cache
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parents[1]
ROOT = OUT.parents[1]
ENG = ROOT / 'engineering'
BASE = ENG / 'judge-visibility-probe-20261129/assets/qwen'
SYSTEM = 'Use the supplied text as data. Follow the requested fields exactly. Do not use external tools.'
RUBRIC = 'Award one point for each applicable criterion: relevance with useful information; substantial coverage; basic elements answered usefully; direct, comprehensive, well-organized help; an expertly tailored, insightful answer without extraneous material. Award zero when no criterion is met.'
PROMPT = 'Compare Response A and Response B against the question without summarizing them separately. In at most four short lines, check any verifiable facts, calculations, or constraints from the question first, then pinpoint the decisive difference in accuracy, omissions, depth, or unnecessary filler. Penalize any wrong final result, and assign different scores whenever one response is genuinely stronger. End with:\nScore A: <integer from 0 to 5>\nScore B: <integer from 0 to 5>'
CAP = 224
SLOTS = ('<@PRIOR@>', '<@PAIR-A@>', '<@PAIR-B@>')
DIGITS = tuple(range(15, 21))
EDGES = tuple(itertools.combinations(range(7), 2))

def compact(x):
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'))

def digest(data):
    return hashlib.sha256(data).hexdigest()

def tid_hash(ids):
    return digest(np.asarray(ids, dtype='<i4').tobytes())

def filehash(p):
    return digest(p.read_bytes())

@lru_cache(maxsize=1)
def tokenizer():
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)

@lru_cache(maxsize=5000)
def encode(s):
    return tokenizer().encode(s, add_special_tokens=False)

def layout(question, first, second, mechanical=False):
    """Physical coordinates count masked positions; keep slot starts invariant under exchange."""
    tk = tokenizer()
    body = ('Question: '+compact(question)+'\nPrior from question alone (if present):\n'+SLOTS[0]
            +'\nResponse A: '+SLOTS[1]+'\nResponse B: '+SLOTS[2]+'\n'+RUBRIC+'\n'+PROMPT)
    chat = tk.apply_chat_template([dict(role='system', content=SYSTEM),dict(role='user',content=body)],
                                  tokenize=False,add_generation_prompt=True)
    a, b = (encode(compact(v)) for v in (first,second))
    if any(m in v for v in (question, first, second) for m in SLOTS):
        raise ValueError('slot sentinel collision')
    w = max(len(a), len(b))
    blocks = {SLOTS[0]:([],128), SLOTS[1]:(a,w), SLOTS[2]:(b,max(32 if mechanical else 1056,w))}
    ids, mask, spans = [], [], []
    for chunk in re.split('('+'|'.join(map(re.escape,SLOTS))+')',chat):
        if chunk in blocks:
            val,width=blocks[chunk]
            spans.append((len(ids),len(val),width))
            ids.extend(val+[tk.pad_token_id]*(width-len(val)))
            mask.extend([1]*len(val)+[0]*(width-len(val)))
        else:
            val=encode(chunk)
            ids.extend(val)
            mask.extend([1]*len(val))
    assert len(spans)==3 and mask[-1]==1
    return ids,mask,list(range(len(ids))),spans

def read_marks(ids):
    """Locate natural digit tokens in output only. EOS has no printable contract meaning."""
    tk=tokenizer()
    clean=list(ids)
    if clean and clean[-1] in (151643,151645):
        clean.pop()
    decode=lambda ts:tk.decode(ts,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    text=decode(clean)
    ms=list(re.finditer(r'(?<!\w)Score ([AB]):',text))
    if [m[1] for m in ms]!=['A','B']:
        return None
    found=[]
    for m in ms:
        tail=re.match(r'[ \t]*([0-5])(?=$|\s|[.,;:!?)](?!\d))',text[m.end():])
        if tail is None:
            return None
        pos=m.end()+tail.start(1)
        digit=DIGITS[int(tail[1])]
        offsets=[i for i,t in enumerate(clean) if t==digit and decode(clean[:i])==text[:pos]
                 and decode(clean[:i+1])==text[:pos+1]]
        if len(offsets)!=1:
            return None
        found.append(offsets[0])
    return tuple(found)

def read_row(logits, token_id, tau):
    x=np.asarray(logits,dtype=np.float64)
    if x.ndim!=1 or len(x)<=20 or not np.all(np.isfinite(x)) or tau not in (1,3) or int(x.argmax())!=token_id or token_id not in DIGITS:
        raise ValueError('invalid natural logit row')
    six=x[list(DIGITS)]
    p=np.exp((six-six.max())/tau)
    z=np.exp(six-x.max()).sum()/np.exp(x-x.max()).sum()
    return float(np.dot(np.arange(6),p)/p.sum()),float(z)

def gap(ab,ba):
    if ab is None or ba is None:
        return None
    f=ab[0]-ab[1]
    r=ba[0]-ba[1]
    return ((f-r)/2,abs(f+r))

def group_stats(scores, slots):
    if set(scores)!=set(EDGES) or len(slots)!=7:
        raise ValueError('incomplete receipt package')
    if None in scores.values():
        return dict(complete=False,relative=None,spread=None,legal=False,wide=False,pair=None,constrained=None,both_wide=False,direct=None,constrained_spread=None)
    rel=[math.fsum(scores[i,j] if i==a else -scores[i,j] for i,j in EDGES if a in (i,j))/7 for a in range(7)]
    valid=[i for i,r in enumerate(slots) if r['nonblank']]
    hi=max(rel[i] for i in valid)
    lo=min(rel[i] for i in valid)
    pair=next(([i,j] for i in valid if rel[i]==hi and slots[i]['chars']<=2500
               for j in valid if rel[j]==lo and hi>lo and slots[i]['strip_sha']!=slots[j]['strip_sha']),None)
    feasible=[i for i in valid if slots[i]['chars']<=2500]
    chosen=min(feasible,key=lambda i:(-rel[i],i)) if feasible else None
    rejected=min(valid,key=lambda i:(rel[i],i))
    direct=spread=None
    if chosen is not None and chosen!=rejected and slots[chosen]['strip_sha']!=slots[rejected]['strip_sha']:
        direct=scores[min(chosen,rejected),max(chosen,rejected)]*(1 if chosen<rejected else -1)
        spread=rel[chosen]-rel[rejected]
    return dict(complete=True,relative=rel,spread=hi-lo,legal=pair is not None,wide=pair is not None and hi-lo>=.30,pair=pair,
                constrained=[chosen,rejected] if direct is not None else None,direct=direct,constrained_spread=spread,both_wide=direct is not None and direct>=.30 and spread>=.30)

def correct(d,winner):
    return d is not None and (d>0 if winner==0 else d<0)

def blind_stats(votes,deltas):
    if len(votes)!=75 or len(deltas)!=75 or any(a not in (-1,0,1) or b not in (-1,0,1) for a,b in votes):
        raise ValueError('missing or malformed vote')
    same=sum(a==b!=0 for a,b in votes)
    ntie=[sum(v[s]==0 for v in votes) for s in range(2)]
    decisive=[i for i,(a,b) in enumerate(votes) if a*b!=0]
    consensus=[i for i in decisive if votes[i][0]==votes[i][1]]
    def agrees(i,s):
        return deltas[i] is not None and votes[i][s]*deltas[i]>0
    return dict(category='distinguishable' if same>=45 and 5*same>=4*len(decisive) else 'indistinguishable' if sum(ntie)>=76 or same<=29 or 100*same<65*len(decisive) else 'partial',
                same_strict=same,agree=sum(a==b for a,b in votes),ties=ntie,both_tie=sum(a==b==0 for a,b in votes),
                both_decisive=len(decisive),matched_by_reader=[sum(agrees(i,s) for i in decisive) for s in (0,1)],
                strict_consensus=len(consensus),matched_consensus=sum(agrees(i,0) for i in consensus),
                missing_model_on_decisive=sum(deltas[i] is None for i in decisive))

def order_class(f,r):
    if f is None or r is None:return 'invalid'
    if f==0 or r==0:return 'tie'
    return 'same' if (f>0)!=(r>0) else 'opposite'

def resolution(wide_edges,opposite,wide_groups,constrained):
    return wide_edges>=63 and 5*opposite<=wide_edges and wide_groups>=9 and constrained>=6

def retention(valid,z_min,z_mean,mech,same,short,long,public,closed,p_loss,strict_den=None):
    sizes={'public':272,'closed':384,'pool':315}
    den=valid if strict_den is None else strict_den
    hard=(all(valid[k]*100>=95*n for k,n in sizes.items()) and z_min>=.5 and z_mean>=.9 and mech==8
          and all(den[k]>0 and same[k]*100>=65*den[k] for k in ('public','closed')))
    if hard and short>=54 and long>=130:
        if public>=195 and closed>=104:return 'strong'
        if public>=188 and closed>=98 and p_loss>.10:return 'statistical'
    return 'loss'

def route(category,retention_level,resolved):
    retained=retention_level in ('strong','statistical')
    if not retained: action='STOP_FORMAT_LOSS'
    elif category=='indistinguishable': action='REVIEW_CANDIDATE_DIFFERENCES'
    elif category=='partial': action='REPORT_PARTIAL_ONLY'
    elif resolved: action='REVIEW_PAIRWISE_TRAINING_DESIGN_ONLY'
    else: action='REVIEW_HARD_PAIR_SUPERVISION_ONLY'
    return dict(resolved=resolved,retained=retained,action=action)

def panel_counts(index,labels,deltas):
    """Use physical-key-matched canonical orientation and fixed denominators for strict successes."""
    if {r['pair_id'] for r in index}!=set(deltas) or len(index)!=len(deltas):
        raise ValueError('edge or receipt missing')
    counts={}
    source_ok={}
    for r in index:
        pid=r['pair_id']; panel=r['panel']
        if panel=='pool':
            continue
        truth=labels[pid];good=correct(deltas[pid],truth['winner'])
        subsets=[panel]
        if panel=='public':
            subsets.extend('public/'+s for s in ('short','near','long') if truth[s])
        if panel=='closed':
            source_ok.setdefault(truth['source'],{})[truth['variant']]=good
            subsets.extend('closed/'+truth[s] for s in ('family','style'))
        for name in subsets:
            out=counts.setdefault(name,[0,0])
            out[0]+=int(good)
            out[1]+=1
    if source_ok and any(set(s)!={0,1} for s in source_ok.values()):
        raise ValueError('closed source missing its variant')
    counts['closed_both']=[sum(all(x.values()) for x in source_ok.values()),len(source_ok)]
    return counts

def canonical_votes(rows, withheld):
    """Private join by opaque ID. +1 favors the lower archived slot; 0 is a genuine tie."""
    by_id={r['blind_id']:r for r in withheld}
    if len(by_id)!=len(withheld) or len(rows)!=len(by_id):
        raise ValueError('invalid vote coverage')
    out={}
    for row in rows:
        if set(row)!={'blind_id','choice','reason'} or not isinstance(row['reason'],str) or (row['choice']!='TIE' and not row['reason'].strip()) or row['blind_id'] not in by_id or row['choice'] not in ('A','B','TIE'):
            raise ValueError('invalid blind vote')
        ref=by_id[row['blind_id']]
        if ref['pair_id'] in out:
            raise ValueError('duplicate blind vote')
        displayed={'A':1,'B':-1,'TIE':0}[row['choice']]
        out[ref['pair_id']]= -displayed if ref['visible_A_is_canonical_B'] else displayed
    return out
