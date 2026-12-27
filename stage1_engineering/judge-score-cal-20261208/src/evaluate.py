"""Fixed-denominator gates. Evaluation workers supply receipts; only the scorer sees labels."""
from collections import defaultdict
from core import parent, read, PUBLIC
from power import paired_lower

def health(rows,n,floor):
    if len(rows)!=n:raise ValueError('incomplete direction set')
    if any((u is None)!=(z is None) for u,z in rows):raise ValueError('unbound score')
    import math
    if any(not math.isfinite(u) or not 0<=u<=5 for u,z in rows if u is not None):raise ValueError('invalid utility')
    return parent.instrument([z for u,z in rows],n,floor)

def flags(rows,observations):
    keys=[k for v in rows for k in v['keys']]
    if len(set(keys))!=len(keys) or set(keys)!=set(observations):raise ValueError('unmatched evaluation directions')
    result=[]
    for row in rows:
        a,b=(observations[k][0] for k in row['keys']);w=row.get('winner_slot',row.get('winner'))
        if w not in (0,1):raise ValueError('invalid annotated slot')
        valid=a is not None and b is not None and a!=b
        result.append((bool(valid and (a>b if w==0 else b>a)),valid))
    return result

def closed_panel(views,arms):
    if len(views)!=384 or set(arms)!={'raw_verify','terminal','raw_D','Cal_D'}:raise ValueError('closed panels incomplete')
    outcomes={};healthy={}
    for a,observations in arms.items():
        healthy[a]=health(list(observations.values()),768,730)
        grouped=defaultdict(list)
        for row,(win,_) in zip(views,flags(views,observations)):
            grouped[row['source']].append((row['variant'],win))
        if len(grouped)!=192 or any(sorted(i for i,w in r)!=[0,1] for r in grouped.values()):raise ValueError('source flip not complete')
        outcomes[a]={k:all(w for _,w in r) for k,r in grouped.items()}
    term=outcomes['terminal'];ids=set(term)
    sets=[ids,{r['source'] for r in views if r['style'] in ('dual_front','dual_back')},
          {r['source'] for r in views if r['family'] in ('xor','majority','checksum')},{r['source'] for r in views if r['style']=='natural_cot'}]
    if list(map(len,sets))!=[192,96,96,48]:raise ValueError('closed strata mismatch')
    counts=[sum(term[k] for k in cell) for cell in sets]
    transitions={a:[sum(term[k] and not ws[k] for k in ids),sum(ws[k] and not term[k] for k in ids)] for a,ws in outcomes.items() if a!='terminal'}
    g,l=transitions['raw_verify']
    return dict(counts=counts,transitions=transitions,p=float(parent.mcnemar(g,l)),health=healthy,
                scientific_pass=parent.closed(counts,g,l,all(healthy.values())))

def public_panel(rows,observations,anchors,anchor_observations,control_flags):
    rows=sorted(rows,key=lambda r:int(r['id'].split('-')[-1]))
    if len(rows)!=287 or len(anchors)!=4 or set(control_flags)!={'raw_D','Cal_D','raw_verify'}:
        raise ValueError('public panel incomplete')
    correct=flags(rows,observations);mech=sum(w for w,_ in flags(anchors,anchor_observations))
    if [sum(r['short'] for r in rows),sum(r['near'] for r in rows)]!=[115,73]:raise ValueError('public slices')
    short=sum(w for r,(w,_) in zip(rows,correct) if r['short']);near=sum(w for r,(w,_) in zip(rows,correct) if r['near'])
    n=sum(w for w,_ in correct);strict=sum(v for _,v in correct);ids=[r['id'] for r in rows]
    delta={};lower={}
    for a,control in control_flags.items():
        if set(control)!=set(ids):raise ValueError('public control coverage')
        d=[int(w)-int(control[k]) for (w,_),k in zip(correct,ids)];delta[a]={'gained':d.count(1),'lost':d.count(-1),'net':sum(d)}
        lower[a]=paired_lower(d)
    good=health(list(observations.values()),574,551) and health(list(anchor_observations.values()),8,8)
    return dict(correct=n,mech=mech,short=short,near=near,long=n-short,strict=strict,lower=lower,deltas=delta,
                healthy=good,scientific_pass=parent.public_gate(mech,short,near,n-short,strict,lower['raw_D'],lower['Cal_D'],good))

def pool_thresholds(valid,legal,wide_legal,wide_all,healthy):
    if len(valid)!=16 or any(n not in range(8) for n in valid) or not 0<=wide_legal<=legal<=10 or not wide_legal<=wide_all<=16:
        raise ValueError('pool denominator/count error')
    return healthy and sum(valid)>=107 and min(valid)>=6 and legal>=8 and wide_legal>=6 and wide_all>=11

def pool_panel(groups,records):
    keys=[s['key'] for g in groups for s in g['slots']]
    if len(groups)!=16 or len(keys)!=112 or set(records)!=set(keys) or len(set(keys))!=112:raise ValueError('pool coverage')
    good=health([(r['u3'],r['z']) for r in records.values()],112,107)
    feasible=[any(s['nonblank'] and s['chars']<=2500 for s in g['slots']) for g in groups]
    if sum(feasible)!=10:raise ValueError('frozen structural denominator must be 10')
    valid=[];panels={}
    for tau in ('u3','u1'):
        group_metrics=[]
        for g in groups:
            slots=g['slots'];us=[records[s['key']][tau] for s in slots]
            if len(slots)!=7:raise ValueError('pool width')
            if tau=='u3':valid.append(sum(s['nonblank'] and u is not None for s,u in zip(slots,us)))
            group_metrics.append(parent.pool_group(slots,us))
        legal=sum(r['pair'] is not None for r in group_metrics);wide=sum(r['wide'] for r in group_metrics)
        if legal!=sum(r['pair'] is not None for ok,r in zip(feasible,group_metrics) if ok):raise ValueError('structural failure')
        panels[tau]=dict(legal=legal,wide=wide,
                         feasible_counts={'legal':legal,'legal_wide030':wide,'den':10},
                         all16_counts={'legal':legal,'legal_wide030':wide,'den':16},
                         unfiltered030=sum(r['spread'] is not None and r['spread']>=.30 for r in group_metrics),
                         unfiltered010=sum(r['spread'] is not None and r['spread']>=.10 for r in group_metrics),
                         wide010=sum(r['wide_010'] for r in group_metrics),groups=group_metrics)
    v=panels['u3']
    return dict(valid=valid,feasible=feasible,panels=panels,healthy=good,scientific_pass=pool_thresholds(valid,v['legal'],v['wide'],v['unfiltered030'],good))

route=parent.evaluation_route
