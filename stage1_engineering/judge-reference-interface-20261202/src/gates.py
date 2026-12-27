"""Pure numeric gates. Controls never supply model or reference choice."""
import math
from common import FAMILIES
from renderer import design,previous

ARMS=('N','R','NR')

def paired(a,b):
    if len(a)!=48 or len(b)!=48 or not all(isinstance(x,bool) for x in [*a,*b]):raise ValueError('48 aligned source flags')
    wins=sum(x and not y for x,y in zip(a,b));losses=sum(y and not x for x,y in zip(a,b))
    return dict(wins=wins,losses=losses,net=wins-losses,p=design.mcnemar_greater(wins,losses))

def holm(pvalues):
    if set(pvalues)!=set(ARMS) or not all(0<=p<=1 for p in pvalues.values()):raise ValueError('three fixed hypotheses required')
    adjusted={};last=0
    for k,a in enumerate(sorted(ARMS,key=pvalues.get)):
        last=max(last,min(1,(3-k)*pvalues[a]));adjusted[a]=last
    return adjusted

def true_ref(value,gold):
    return isinstance(value,str) and previous.is_true(value,gold)
def view_result(route,value,gold,slot,scores,uses_reference):
    if len(scores)!=2 or not all(s is None or math.isfinite(s) and 0<=s<=5 for s in scores):raise ValueError('two finite/missing native scores')
    if uses_reference and route not in ('value','open','cap','format','capacity'):raise ValueError('unknown reference status')
    if uses_reference and route not in ('value','open') and scores!=[None,None]:raise ValueError('malformed reference has no grade')
    ok=design.winning_slot(scores)==slot
    if not uses_reference:return dict(rank=ok,fact=None,joint=ok,failure='rank_ok' if ok else 'rank_miss')
    fact=route=='value' and true_ref(value,gold)
    if route in ('cap','format','capacity'):cause='reference_'+route
    elif route=='open':cause='unexpected_OPEN'
    elif not fact:cause='reference_wrong'
    elif not ok:cause='right_reference_score_missing' if None in scores else ('right_reference_tie' if scores[0]==scores[1] else 'right_reference_wrong_order')
    else:cause='both_correct'
    return dict(rank=ok,fact=fact,joint=fact and ok,failure=cause)

def family_floor(counts):
    if set(counts)!=set(FAMILIES) or any(not 0<=x<=8 for x in counts.values()):raise ValueError('six 8-source families')
    return (min(counts.values())>=6 and sum(counts[f] for f in FAMILIES[:4])>=27 and sum(counts[f] for f in FAMILIES[4:])>=13)

def select(complete, baseline_healthy, metrics):
    if not complete:return 'INCOMPLETE'
    if not baseline_healthy:return 'STOP_BASELINE_INSTRUMENT'
    pvals={a:metrics[a]['paired']['p'] for a in ARMS}
    adj=holm(pvals)
    for a in ARMS:
        r=metrics[a]
        if (r['score_health'] and (a=='N' or r['reference_health']) and
            r['rank_hits']>=44 and family_floor(r['joint_by_family']) and r['ascii_sub_rank']>=6 and
            (a=='N' or r['ascii_sub_joint']>=6) and r['paired']['net']>=5 and adj[a]<=.05):
            return 'REGRESSION_'+a
    return 'STOP_NEW'
def public(complete,metric):
    if not complete:return 'INCOMPLETE'
    good=previous.regression(metric['anchor'],metric['strict'],metric['short'],metric['near'],metric['long'],
                             metric['cal_lower'],metric['base_lower'],metric['score_health'])
    return 'POOL' if good and metric['route_health'] else 'STOP_REGRESSION'
def pool(complete,score_ok,route_ok,legal,wide):
    if not complete:return 'INCOMPLETE'
    return 'REVIEW_INDEPENDENT_CONFIRMATION_ONLY' if score_ok and route_ok and legal>=12 and wide>=8 else 'STOP_POOL'

def new_metrics(truth,sources,observations,open_routes):
    """All keys already reconstructed independently from raw by a blinded CPU verifier.
    observations[(arm,id)] = {scores: [u0,u1], Z: [Z0,Z1], route, value}.
    A fully completed failed reference has explicit missing directions; no dropped records.
    """
    by_source={s['source']:s['family'] for s in sources}
    expected_ids={r['id'] for r in truth}
    if len(by_source)!=48 or len(expected_ids)!=112 or len(truth)!=112:raise ValueError('closed design mismatch')
    all_arms=('D',*ARMS)
    if set(observations)!={(a,i) for a in all_arms for i in expected_ids}:raise ValueError('unaccounted model/arm/view')
    output={}
    source_ids=sorted(by_source)
    for arm in all_arms:
        uses=arm in ('R','NR')
        ranks=[];joint_family={f:0 for f in FAMILIES};fact_family=dict(joint_family)
        z={'primary':[],'ascii':[]};states={k:[] for k in z};all_views={};success={}
        for t in truth:
            v=observations[arm,t['id']]
            if len(v['Z'])!=2 or [s is None for s in v['Z']]!=[s is None for s in v['scores']]:raise ValueError('unmatched score and Z')
            state=v.get('route')
            res=view_result(state,v.get('value'),t['value'],t['slot'],v['scores'],uses)
            z[t['surface']].extend(v['Z']);states[t['surface']].append(state)
            success.setdefault((t['surface'],t['source']),[]).append(res);all_views[t['id']]=res
        ascii_joint=ascii_rank=0
        for sid in source_ids:
            group=success['primary',sid];assert len(group)==2
            f=by_source[sid];ranks.append(all(v['rank'] for v in group));joint_family[f]+=all(v['joint'] for v in group)
            if uses:fact_family[f]+=all(v['fact'] for v in group)
            if f=='subtract':
                shadow=success['ascii',sid];assert len(shadow)==2
                ascii_joint+=all(v['joint'] for v in shadow);ascii_rank+=all(v['rank'] for v in shadow)
        references_good=True
        if uses:
            opens=open_routes[arm]
            if len(opens)!=12:raise ValueError('incomplete open controls')
            references_good=(sum(v in ('value','open') for v in states['primary'])>=92 and
                             sum(v in ('value','open') for v in states['ascii'])==16 and
                             sum(fact_family.values())>=42 and family_floor(fact_family) and opens.count('open')==12)
        output[arm]=dict(ranks=ranks,rank_hits=sum(ranks),joint_by_family=joint_family,
                         ascii_sub_rank=ascii_rank,ascii_sub_joint=ascii_joint,
                         fact_by_family=fact_family if uses else None,reference_health=references_good,
                         score_health=previous.zgate(z['primary'],192,183) and previous.zgate(z['ascii'],32,31),
                         failures_by_view=all_views)
    for arm in ARMS:output[arm]['paired']=paired(output[arm]['ranks'],output['D']['ranks'])
    return output
