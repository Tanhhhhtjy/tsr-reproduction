from math import comb,isfinite
from fractions import Fraction

CLOSED_MINIMUM = dict(all=168, dual=84, discrete=84, natural_cot=42)
CLOSED_NET_MINIMUM = 22

def pvalue(g,l):
    n=g+l
    return Fraction(sum(comb(n,i) for i in range(g,n+1)),2**n)
def holm_pair(p,q):
    a,b=sorted([p,q]);return a<=Fraction(1,40) and b<=Fraction(1,20)
def instrument(values,n,threshold):
    if len(values)!=n:raise ValueError('incomplete logical package')
    z=[x for x in values if x is not None]
    if not all(isfinite(x) and 0<=x<=1.000000000001 for x in z):raise ValueError('bad raw probability')
    return len(z)>=threshold and min(z)>=.5 and sum(z)/len(z)>=.9
def source_flags(pairs,scored):
    if set(scored)!={k for row in pairs for k in row['keys']}:raise ValueError('incomplete/wrong key set')
    valid=instrument([v[1] for v in scored.values()],768,730)
    grouped={};styles={};types={}
    for r in pairs:
        u=[scored[k][0] for k in r['keys']]
        for k in r['keys']:
            score,z=scored[k]
            if (score is None)!=(z is None) or score is not None and not(isfinite(score) and 0<=score<=5):raise ValueError('invalid u')
        w=r['winner_slot'];s=r['source']
        grouped.setdefault(s,[]).append(None not in u and u[w]>u[1-w]);styles[s]=r['style'];types[s]=r['label_type']
    assert len(grouped)==192 and all(len(v)==2 for v in grouped.values())
    return valid,{s:all(v) for s,v in grouped.items()},styles,types
def paired(new,base):
    assert set(new)==set(base)
    g=sum(new[k] and not base[k] for k in new);l=sum(base[k] and not new[k] for k in new)
    return dict(gained=g,lost=l,both_right=sum(new[k] and base[k] for k in new),both_wrong=sum(not new[k] and not base[k] for k in new),
                net=g-l,p=str(pvalue(g,l)))
def closed(pairs,raw,cal,terminal):
    model=[source_flags(pairs,x) for x in (raw,cal,terminal)]
    if not all(x[0] for x in model):return 'STOP_CLOSED_INSTRUMENT',{}
    _,v,style,typ=model[2]
    counts=dict(all=sum(v.values()),dual=sum(v[k] for k in v if style[k].startswith('dual')),
                discrete=sum(v[k] for k in v if typ[k]=='discrete'),natural_cot=sum(v[k] for k in v if style[k]=='natural_cot'))
    t=[paired(v,x[1]) for x in model[:2]]
    ok=(all(counts[k]>=n for k,n in CLOSED_MINIMUM.items()) and
        min(y['net'] for y in t)>=CLOSED_NET_MINIMUM and holm_pair(*(Fraction(y['p']) for y in t)))
    return ('REGRESSION' if ok else 'STOP_CLOSED'),dict(counts=counts,paired_vs_raw_cal=t)
def public(m):
    assert (m['public_n'],m['anchor_n'],m['short_n'],m['near_n'],m['long_n'])==(287,4,115,73,172)
    return (instrument(m['public_Z'],574,551) and instrument(m['anchor_Z'],8,8) and m['mechanical']==4 and
            m['short']>=65 and m['near']>=49 and m['long']>=146 and m['strict']>=232 and m['base_lo']>0 and m['cal_lo']>-.03)
def pool(groups):
    from contract import design
    assert len(groups)==16 and all(len(g)==7 for g in groups)
    for g in groups:
        for u,z,t in g:check_value(u,z)
    if not instrument([z for g in groups for u,z,t in g],112,107):return False
    legal=wide=0
    for g in groups:
        vals=[u if t.strip() and u is not None else None for u,z,t in g]
        if sum(z is not None for _,z,_ in g)<6:return False
        valid=[x for x in vals if x is not None];pair=design.pool_pair(vals,[t for u,z,t in g])
        if pair is not None:
            legal+=1;wide+=max(valid)-min(valid)>=.1
    return legal>=12 and wide>=8
def route(stage,complete,budget,passed):
    if not complete or not budget:return 'INCOMPLETE'
    return dict(D0=('STOP_D0','ONE_FIT'),CLOSED=('STOP_CLOSED','REGRESSION'),REGRESSION=('STOP_REGRESSION','POOL'),
                POOL=('STOP_POOL','REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY'))[stage][int(passed)]
def power(n,gain,loss):
    from scipy.stats import binom
    # Joint bound from two marginal tests, each at .025 (sufficient for Holm).
    # Random total discordants and their winner counts; all other outcomes are concordant.
    prob=0.;need=CLOSED_NET_MINIMUM
    for d in range(n+1):
        cutoff=next((g for g in range((d+need+1)//2,d+1) if pvalue(g,d-g)<=Fraction(1,40)),d+1)
        prob+=binom.pmf(d,n,gain+loss)*binom.sf(cutoff-1,d,gain/(gain+loss))
    return dict(n=n,gain=gain,loss=loss,net_min=need,each_sufficient=float(prob),
                both_lower_bound=max(0.,float(2*prob-1)))

def regression(rows, scores, strata):
    from contract import design
    labels={r['id']:r for r in rows}
    measured={k for k in labels for k in (k+'_0',k+'_1')}
    if len(labels)!=291 or set(scores)!=measured:raise ValueError('public keys')
    public_ids=sorted(strata)
    if set(public_ids)!={k for k in labels if k.startswith('hs2-')}:raise ValueError('strata')
    anchors=sorted(set(labels)-set(public_ids))
    ok={};strict={}
    for k,r in labels.items():
        pair=[scores[k+'_'+str(i)] for i in (0,1)]
        for u,z in pair:check_value(u,z)
        w=design.winning_slot([x[0] for x in pair])
        ok[k]=w==r['direct_winner'];strict[k]=w is not None
    sub={'short':[k for k in public_ids if labels[k]['short']],
         'near':[k for k in public_ids if labels[k]['near']],
         'long':[k for k in public_ids if not labels[k]['short']]}
    measures={k:sum(ok[i] for i in v) for k,v in sub.items()}
    measures.update({k+'_n':len(v) for k,v in sub.items()})
    measures.update(public_n=len(public_ids),anchor_n=len(anchors),strict=sum(strict[k] for k in public_ids),mechanical=sum(ok[k] for k in anchors))
    for key,ids in [('public',public_ids),('anchor',anchors)]:
        measures[key+'_Z']=[scores[k+'_'+str(i)][1] for k in ids for i in (0,1)]
    debits={}
    for ref,col in [('base','original_correct'),('cal','correct')]:
        first=[ok[k] for k in public_ids];second=[labels[k][col] for k in public_ids]
        bounds=design.gain_interval(first,second);measures[ref+'_lo']=bounds[0]
        debits[ref]={'CI':bounds,'strata':{}}
        for bin_name in ('open','closed','mixed'):
            keys=[k for k in public_ids if strata[k]['stratum']==bin_name]
            debits[ref]['strata'][bin_name]={'n':len(keys),**paired({k:ok[k] for k in keys},{k:labels[k][col] for k in keys})}
    return public(measures),measures,debits

def check_value(u,z):
    if (u is None)!=(z is None) or u is not None and not(isfinite(u) and 0<=u<=5 and isfinite(z) and 0<=z<=1.000000000001):
        raise ValueError('unusable raw score tuple')
