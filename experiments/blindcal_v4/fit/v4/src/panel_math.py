"""Same numerical definitions as PairCal, implemented without any file access or panel globals."""
from collections import Counter,defaultdict
from itertools import combinations
import math,random
from fractions import Fraction
EDGES=tuple(combinations(range(7),2))
FLOOR=dict(closed=(768,730),public=(544,518),anchor=(8,8),pool=(630,599),diverse=(386,367))

def bound(p,n):
    return sum(math.comb(n,k)for k in range(p,n+1))/2**n
def lower(flags,control):
    assert len(flags)==len(control)==272
    diff=[int(v)-int(b)for v,b in zip(flags,control)]
    g=random.Random(20261130)
    changes=sorted(sum(g.choices(diff,k=272))/272 for _ in range(10000))
    # np.quantile(0.05, method=linear), in exactly the signed row order.
    x=.05*(len(changes)-1);j=int(x)
    return changes[j+1]-(changes[j+1]-changes[j])*(1-(x-j))
def instrument(stage,n,valid,z):
    fixed,high=FLOOR[stage]
    if not (0<=valid<=n==fixed and len(z)==2*valid and all(0<=u<=1+1e-10 for u in z)):raise ValueError('bad denominators')
    return valid>=high and min(z)>=.5 and math.fsum(z)/len(z)>=.9
def link(u,v):
    if u is None or v is None:return dict(delta=None,order_class='invalid',f=None,r=None)
    assert len(u)==len(v)==2 and all(math.isfinite(z) and 0<=z<=5 for z in [*u,*v])
    x,y=u[0]-u[1],v[0]-v[1]
    return dict(delta=(x-y)/2,f=x,r=y,order_class=('tie' if x==0 or y==0 else 'opposite'if (x>0)==(y>0)else 'same'))
def right(z,winner):
    return z is not None and z*(1-2*winner)>0
def cpass(n,duals,rules,natural,gain,loss):
    if n!=100+gain-loss:raise ValueError('closed paired control mismatch')
    return n>=168 and duals>=84 and rules>=84 and natural>=42 and gain-loss>=22 and bound(gain,gain+loss)<=.05
def ppass(short,near,long,anc,raw,cal,base,valid,opp):
    return short>=61 and near>=47 and long>=141 and anc==8 and raw>0 and cal>-.08 and base>-.03 and valid>=259 and opp<=54
def spass(g,flips,n,f):
    return g>=6 and flips<=157 and n>=63 and 5*f<=n
def dpass(same,n,f,h):
    return same>=116 and n>=78 and 5*f<=n and h>=29
def post(loss,gain,two,right2,wrong2,prog,before=0):
    return loss<=4 and gain>=loss and (two>=3 if before<50 else two>=0 and before+two>=52) and right2>=0 and wrong2<=2 and prog>=-3
def overall(complete,readable,a,b,c,d,monitor):
    if not complete:return 'INCOMPLETE'
    if not readable:return 'MODEL_INSTRUMENT_FAIL'
    if all((a,b,c,d,monitor)):return 'REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY'
    return 'STOP_SCIENTIFIC'
def group_stats(scores,slots):
    if set(scores)!=set(EDGES) or len(slots)!=7:raise ValueError('missing pair')
    if any(scores[k] is None for k in EDGES):
        return dict(complete=False,both_wide=False,relative=None,direct=None,constrained_spread=None)
    def delta(a,b):
        if a==b:return 0.
        return scores[(a,b)] if a<b else -scores[(b,a)]
    rel=[math.fsum(delta(i,j)for j in range(7))/7 for i in range(7)]
    nonblank=[i for i in range(7)if slots[i]['nonblank']]
    kept=[i for i in nonblank if slots[i]['chars']<=2500]
    hi,lo=max(map(rel.__getitem__,nonblank)),min(map(rel.__getitem__,nonblank))
    chosen=max(kept,key=rel.__getitem__)if kept else None
    rejected=min(nonblank,key=rel.__getitem__)
    split=lambda i,j:i is not None and i!=j and slots[i]['strip_sha']!=slots[j]['strip_sha']
    conventional=next(([i,j]for i in kept if rel[i]==hi for j in nonblank if rel[j]==lo and hi>lo and split(i,j)),None)
    legal=split(chosen,rejected)
    p=[chosen,rejected]if legal else None
    direct=delta(*p)if legal else None
    spread=rel[chosen]-rel[rejected]if legal else None
    return dict(complete=True,relative=rel,spread=hi-lo,legal=conventional is not None,
        wide=conventional is not None and hi-lo>=.30,pair=conventional,constrained=p,direct=direct,
        constrained_spread=spread,both_wide=legal and direct>=.30 and spread>=.30)
def subset(ids,edges,votes=None):
    if len(set(ids))!=len(ids):raise ValueError('duplicate ID')
    v=votes or {}
    agreed={k:r['votes'][0]for k,r in v.items()if k in ids and r.get('votes') is not None and r['votes'][0]*r['votes'][1]==1}
    wide=[k for k in ids if edges[k]['delta']is not None and abs(edges[k]['delta'])>=.30]
    classes=Counter(edges[k]['order_class']for k in ids)
    return dict(n=len(ids),flips=classes['opposite'],invalid=classes['invalid'],strict_same=classes['same'],ties=classes['tie'],
        wide=len(wide),wide_flips=sum(edges[k]['order_class']=='opposite'for k in wide),
        consensus=len(agreed),matches=sum(edges[k]['delta'] is not None and edges[k]['delta']*ans>0 for k,ans in agreed.items()))
def reduce_all(e,closed,public,anchors,groups,feasible,slots,s_votes,diverse):
    # Truth is joined by caller only after every live output has a byte seal.
    assert len(closed)==192 and len(public)==272 and len(anchors)==4
    ck=[k for sc in closed for k,_ in sc['views']]
    pk=[x['pid']for x in public];sk=[k for a in groups.values()for k in a.values()]
    ids=ck+pk+list(anchors)+sk+list(diverse)
    assert len(ids)==len(set(ids))==1276 and set(e)==set(ids)
    assert len(groups)==15 and len(feasible)==10 and set(feasible)<=set(groups)==set(slots)
    assert len(ck)==384 and len(sk)==315
    assert [sum(c[x]for c in closed)for x in ['dual','discrete','natural','base']]==[96,96,48,100]
    assert [sum(v[k] for v in public)for k in ('short','near','long','raw','cal','untrained')]==[107,69,165,195,213,208]
    assert [int(x['source'].split('-')[-1])for x in public]==sorted(int(x['source'].split('-')[-1])for x in public)
    good=[all(right(e[k]['delta'],w)for k,w in c['views'])for c in closed]
    changes=Counter(int(x)-int(y['base'])for x,y in zip(good,closed))
    cs=[sum(good)]+[sum(x and y[t]for x,y in zip(good,closed)) for t in ('dual','discrete','natural')]+[changes[1],changes[-1]]
    pk_flags=[right(e[r['pid']]['delta'],r['winner'])for r in public]
    asc=sum(right(e[k]['f'],w)+right(e[k]['r'],w^1) for k,w in anchors.items())
    pinfo=subset(pk,e)
    ps=[sum(v and a[k]for v,a in zip(pk_flags,public))for k in ('short','near','long')]+[asc]
    ps+=[lower(pk_flags,[x[t]for x in public])for t in ('raw','cal','untrained')]+[272-pinfo['invalid'],pinfo['flips']]
    ranks={k:group_stats({ij:e[pid]['delta']for ij,pid in links.items()},slots[k])for k,links in groups.items()}
    ad=subset(sk,e,s_votes)
    ds={nm:subset([k for k,y in diverse.items()if pred(y)],e,diverse)for nm,pred in (
        ('different',lambda v:not v['brief'] and not v['same_source']),('default',lambda v:not v['brief']),
        ('brief',lambda v:v['brief']),('all',lambda v:True))}
    z=ds['default']
    assert (ad['consensus'],z['n'],z['consensus'],ds['brief']['n'],ds['different']['n'])==(43,193,39,108,169)
    same=[sum(ranks[g]['both_wide']for g in feasible),ad['flips'],ad['wide'],ad['wide_flips']]
    other=[z['strict_same'],z['wide'],z['wide_flips'],z['matches']]
    gs=[cpass(*cs),ppass(*ps),spass(*same),dpass(*other)]
    return dict(closed=cs,closed_detail=subset(ck,e),closed_exact_p=bound(changes[1],changes[1]+changes[-1]),public=ps,
                public_correct=sum(pk_flags),public_detail=pinfo,pool=same+other,pool_detail=ad,diverse=ds,
                gates=gs[:2]+[gs[2]and gs[3]],separate=gs,pool_by_group=ranks)
def eval_measure(rows,new_keys):
    # Evaluated for both natural and fixed-text readbacks, never mixing missing directions into wins.
    assert set(new_keys)==set(rows)
    diagnostics={};edges={}
    by=defaultdict(list)
    for k,panel in sorted(new_keys.items()):
        pair=rows[k]
        assert len(pair)==2
        if panel in FLOOR:by[panel].extend(pair)
        edges[k]=link(*(x['u']if x is not None else None for x in pair))
    for t,arr in by.items():
        vv=[x for x in arr if x is not None];z=[v for x in vv for v in x['Z']]
        diagnostics[t]=dict(n=len(arr),valid=len(vv),min_Z=min(z)if z else None,mean_Z=math.fsum(z)/len(z) if z else None,
                            pass_read=instrument(t,len(arr),len(vv),z))
    assert set(diagnostics)==set(FLOOR)
    return edges,diagnostics
