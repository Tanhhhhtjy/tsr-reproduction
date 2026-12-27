"""Decision kernel. Input is independently attested native-trajectory evidence."""
from collections import Counter
from fractions import Fraction
import math
import re
from math import comb

ARMS=('natural','gold','wrong')
INVALID={'format','capacity','cap'}
INCOMPLETE='INCOMPLETE'
SECOND='LOCATE_SECOND_PASS_ONLY'
FIRST='REVIEW_FIRST_PASS_COVERAGE_TRAINING_ONLY'
NO_GAIN='NO_POSITIVE_GAIN'
UNCONFIRMED='GAIN_STATISTICALLY_UNCONFIRMED_NO_REFILL'
PAIRED=('both_right','gained','lost','both_wrong')
SOURCE_STRATA=('both_true','foil_value','third_value','open','invalid_format')
RANK_STATES=('correct','incorrect','tie','missing')

def exact(gained,lost):
    n=gained+lost
    return Fraction(sum(comb(n,i) for i in range(gained,n+1)),2**n)

def route(instrument,gold,dual,gained,lost):
    if not instrument:return INCOMPLETE
    if gold<21 or dual<10:return SECOND
    if gained<=lost:return NO_GAIN
    return FIRST if exact(gained,lost)<=Fraction(1,20) else UNCONFIRMED

def value_matches(value,expected):
    if expected.isdigit():
        return bool(re.fullmatch(r'[+-]?[0-9]+',value)) and int(value)==int(expected)
    return value.casefold()==expected.casefold()

def reference_kind(receipt,truth):
    if receipt['status']=='open':return 'open'
    if receipt['status'] in INVALID:return 'invalid_format'
    if value_matches(receipt['value'],truth['gold']):return 'right_value'
    if value_matches(receipt['value'],truth['wrong']):return 'foil_value'
    return 'third_value'

def transition(before,after):
    if before:return 'both_right' if after else 'lost'
    return 'gained' if after else 'both_wrong'

def evaluate(questions,candidates,references,sources,schedule,receipts,*,lease_seconds,resource_ok):
    """Path/hash/greedy verifier must build this table from raw evidence, not worker summaries.
    fingerprints are digests of *all* generated token IDs, complete logits and physical layout,
    excluding wall-time and opaque request IDs. No valid scientific parse is required at cap.
    """
    def incomplete(why):return dict(route=INCOMPLETE,reason=why)
    ids={x['id'] for x in questions}
    if not resource_ok or not math.isfinite(lease_seconds) or not 0<=lease_seconds<=3600:
        return incomplete('resource')
    if len(ids)!=48 or len(schedule)!=350 or {s['key'] for s in schedule}!=set(receipts):return incomplete('missing/extra evidence')
    c={x['id']:x for x in candidates};truth={x['id']:x for x in references}
    data={};natural={};digest_by_request={};health={a:[] for a in ARMS}
    for req in schedule:
        uid,arm,slot,stage=req['id'],req['arm'],req['slot'],req['stage']
        r=receipts[req['key']]
        fp=r.get('fingerprint');skip=(stage=='score' and arm=='natural' and natural[uid]['status'] in INVALID)
        if not r.get('verified') or (skip!=(r.get('state')=='skipped_invalid_reference')):
            return incomplete('missing/invalid raw verification')
        if skip:
            if fp is not None or r.get('u') is not None or r.get('Z') is not None:return incomplete('unexpected skipped score')
        elif not isinstance(fp,str) or len(fp)!=64 or r.get('state')!='received':return incomplete('unbound receipt')
        key=(stage,uid,arm,slot)
        if stage=='reference':
            if r['status'] not in INVALID|{'open','value'}:return incomplete('invalid reference status')
            if r['status']=='value' and (not isinstance(r.get('value'),str) or not r['value']):
                return incomplete('missing parsed reference value')
            measurement=(fp,r['status'],r.get('value'))
        else:
            u,z=r.get('u'),r.get('Z')
            if (u is None)!=(z is None):return incomplete('partial score')
            if u is not None and not(math.isfinite(u) and 0<=u<=5 and math.isfinite(z) and 0<=z<=1):
                return incomplete('nonfinite or out of range')
            measurement=(fp,u,z)
        if req['repeat']:
            if key not in digest_by_request or measurement!=digest_by_request[key]:return incomplete('repeat mismatch')
            continue
        digest_by_request[key]=measurement
        if stage=='reference':natural[uid]=r
        else:
            data[(uid,arm,slot)]=u
            if z is not None:health[arm].append(z)
    health={a:dict(n=len(z),minimum=min(z,default=None),mean=math.fsum(z)/len(z) if z else None) for a,z in health.items()}
    if not all(health[a]['n']>=92 and health[a]['minimum']>=.5 and health[a]['mean']>=.9 for a in ('gold','wrong')):
        return dict(route=INCOMPLETE,reason='score instrument',health=health)
    cells={};flip=Counter();ref_groups=Counter();source_hits={};gain=Counter()
    flip_matrix={src:{dst:0 for dst in RANK_STATES} for src in RANK_STATES}
    strata={k:{'n':0,**dict.fromkeys(PAIRED,0)} for k in SOURCE_STRATA}
    for uid in sorted(ids):
        preds={};kinds={}
        for arm in ARMS:
            a,b=(data[(uid,arm,s)] for s in (0,1))
            kinds[arm]='missing' if a is None or b is None else 'tie' if a==b else 'strict'
            preds[arm]=int(b>a) if kinds[arm]=='strict' else None
        n=natural[uid];kind=reference_kind(n,truth[uid])
        literal_gold=n['status']=='value' and n['value']==truth[uid]['gold']
        for a in ('gold','wrong'):
            if n['status']=='value' and n['value']==truth[uid][a]:
                for slot in (0,1):
                    if digest_by_request['score',uid,'natural',slot]!=digest_by_request['score',uid,a,slot]:
                        return incomplete('different trajectories on identical literal prior and physical input')
        good={a:preds[a]==c[uid]['winner'] for a in ARMS}
        change=('flipped' if preds['gold']!=preds['wrong'] else 'same') if kinds['gold']==kinds['wrong']=='strict' else 'undefined'
        flip[change]+=1
        state={a:(('correct' if good[a] else 'incorrect') if kinds[a]=='strict' else kinds[a]) for a in ('gold','wrong')}
        flip_matrix[state['gold']][state['wrong']]+=1
        ref_groups[(kind,'natural_right' if good['natural'] else 'natural_miss','gold_right' if good['gold'] else 'gold_miss')]+=1
        cells[uid]=dict(natural_reference=kind,native_status=n['status'],literal_gold=literal_gold,
                        predictions=preds,score_status=kinds,correct=good,gold_to_wrong=change)
    for s in sources:
        members=sorted((k for k,r in truth.items() if r['source']==s['source']),key=lambda k:truth[k]['variant'])
        assert len(members)==2
        ok={a:all(cells[k]['correct'][a] for k in members) for a in ARMS}
        pair=[cells[k]['natural_reference'] for k in members]
        stratum=next((k for k in reversed(SOURCE_STRATA[1:]) if k in pair),'both_true')
        source_hits[s['source']]=dict(ok,mode=s['mode'],family=s['family'],claim_position=s['claim_position'],
            natural_reference=pair,stratum=stratum,both_literal_gold=all(cells[k]['literal_gold'] for k in members))
        name=transition(ok['natural'],ok['gold'])
        strata[stratum]['n']+=1
        strata[stratum][name]+=1
        gain[name]+=1
    gold=sum(x['gold'] for x in source_hits.values());dual=sum(x['gold'] and x['mode']=='dual' for x in source_hits.values())
    g,l=gain['gained'],gain['lost'];p=exact(g,l)
    n_err=len(source_hits)-strata['both_true']['n']
    best=exact(n_err,0)
    literal_aliases=sum(x['stratum']=='both_true' and not x['both_literal_gold'] for x in source_hits.values())
    strict=flip['flipped']+flip['same']
    return dict(route=route(True,gold,dual,g,l),gold=gold,dual_gold=dual,
                denominator=24,dual_denominator=12,paired={k:gain[k] for k in PAIRED},
                effect=(g-l)/24,p_fraction=str(p),p=float(p),health=health,views=cells,sources=source_hits,
                N_err=n_err,best_possible_p=float(best),best_possible_p_fraction=str(best),
                power_flag='POWER_CEILING' if best>Fraction(1,20) else None,
                both_true_nonliteral_sources=literal_aliases,source_strata=strata,
                gold_wrong_flip={k:flip[k] for k in ('flipped','same','undefined')},gold_wrong_matrix=flip_matrix,
                gold_wrong_strict_denominator=strict,gold_wrong_flip_rate=flip['flipped']/strict if strict else None,
                conditional={'/'.join(k):v for k,v in ref_groups.items()})
