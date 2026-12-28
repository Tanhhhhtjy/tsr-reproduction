"""Pre-specified descriptive decomposition on the same D1 data. Adds no selection gates."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,str(Path(__file__).resolve().parent.parent/'src'))
from base import *
import math,statistics
import jobs
tab=D/'tables'
def signs(t):
    return 'invalid' if t['gap']is None else 'tie'if t['gap']==0 else 'correct'if t['correct']else 'wrong'
def tally(x):return {k:v for k,v in sorted(Counter(x).items())}
def counts(v,arm):
    z=[r[arm]for r in v]
    return dict(n=len(z),correct=sum(x['correct']for x in z),same_strict=sum(x['order']=='same'for x in z),
       reversed=sum(x['order']=='opposite'for x in z),both_orders_correct=sum(x['both_orders']for x in z),
       both_claims=sum(x['extraction']for x in z),exact_two_line=sum(x['prefix']for x in z),
       accurate_prefix_and_wrong=sum(x['prefix']and not x['correct']for x in z),
       correct_if_claims=sum(x['extraction']and x['correct']for x in z),
       accurate_claims_but_wrong=sum(x['extraction']and not x['correct']for x in z),
       claims_wrong_ranked_right=sum(not x['extraction'] and x['correct']for x in z),
       correct_after_two_orders=sum(x['extraction']and x['both_orders']for x in z),
       by_claim_and_decision=tally(('faithful' if x['extraction']else 'other')+'/'+signs(x)for x in z))
def cross(x,y,name='correct'):
    count=Counter((int(u[name]),int(v[name]))for u,v in zip(x,y,strict=True))
    return dict(retained=count[1,1],gained=count[0,1],lost=count[1,0],neither=count[0,0])
def analyze():
    clear_devices();verify_pin()
    assert read(tab/'verification.json')['success']is True
    primary=read(tab/'metrics.json');by=read(tab/'views.json')
    data=read(tab/'directions.json');idx=read(D/'seals/pair-index.json')
    q=read(D/'seals/blind-notes.json')
    rows=list(by.values())
    assert len(rows)==96
    controls=[v['control']for v in rows];native=[v['native']for v in rows]
    detailed={};counts_same=Counter()
    failures=[];single=[]
    def same_stem(xx):
        worker=[]
        for direction in xx:
            val=idx[direction['k']]
            worker.append(val['row'])
        return worker
    for i,(k,v)in enumerate(by.items()):
        nat=v['native'];gold=v['control']
        left,right=map(same_stem,(nat['orders'],gold['orders']))
        assert all(p['physical']==z['physical']and p['outside_left_pad']==z['outside_left_pad']for p,z in zip(left,right))
        matches=[a['layout']==b['layout']for a,b in zip(left,right)]
        assert matches[0]==matches[1]
        cat='correct'if v['first']['correct']else'wrong'if v['first']['valid_block']else 'absent'
        counts_same[cat]+=1
        if matches[0]:
            counts_same['same_input_views']+=1
            counts_same['same_ranking_result']+=int(nat['correct']==gold['correct'])
            for a,b in zip(left,right):
                counts_same['same_token_ids']+=int(a['ids']==b['ids'])
                counts_same['same_full_logits']+=int(a['logits_sha256']==b['logits_sha256'])
        detail=dict(view=k,source=v['source'],variant=v['variant'],style=v['style'],family=v['family'],
            first=cat,note=q[k]['kind'],same_reference_and_layout=matches[0],native=signs(nat),oracle=signs(gold),
            faithful_both=gold['extraction'],exact_both=gold['prefix'],debiased_gap=gold['gap'],both_orders_correct=gold['both_orders'])
        if not gold['correct']:failures.append(k)
        if v['style']=='dual_front':
            post=v['post']
            detail.update(post=signs(post),post_faithful=post['extraction'],post_exact=post['prefix'])
            single.append(dict(key=k,source=v['source'],family=v['family'],pre=gold['extraction'],
                post=post['extraction'],pre_rank=gold['correct'],post_rank=post['correct']))
        detailed[k]=detail
    assert counts_same['same_input_views']<=counts_same['correct']
    rows24=[z for z in rows if z['style']=='dual_front'];assert len(rows24)==24
    af=[z['post']for z in rows24];be=[z['control']for z in rows24]
    movements={metric:cross(be,af,metric)for metric in ('extraction','prefix','correct','both_orders')}
    assert movements['extraction']['gained']==primary['dual_front']['delta']['gained']
    pre_n=sum(t['pre']for t in single);post_n=sum(t['post']for t in single)
    assert pre_n==primary['dual_front']['base']['extraction']and post_n==primary['dual_front']['post']['extraction']
    # Cluster-aware descriptive sensitivity: count paired gains by independent program source.
    def twins(z,a):
        ids=sorted({r['source']for r in z})
        return [{name:all(r[a][name]for r in z if r['source']==i)for name in ('extraction','correct','prefix')}for i in ids]
    both={name:cross(twins(rows24,'control'),twins(rows24,'post'),name)for name in ('extraction','correct','prefix')}
    factors={cat:{arm:counts([v for v in rows if fn(v)],arm)for arm in ('control','native')}
             for cat,fn in [('first_right',lambda v:v['first']['correct']),('first_wrong',lambda v:v['first']['valid_block'] and not v['first']['correct']),
               ('no_reference',lambda v:not v['first']['valid_block']),('all',lambda v:True)]}
    by_family={}
    for f in OLD+PROXY:
        z=[t for t in rows24 if t['family']==f]
        assert len(z)==2
        by_family[f]={k:counts(z,k)for k in ('control','post')}
    positions=Counter()
    detail_rows=[]
    truth=read(PRIV/'witness-program.json')
    for k,r in by.items():
        t=truth[k]
        for arm in ('native','control','post'):
            if arm not in r:continue
            for j,w in enumerate(r[arm]['orders']):
                cl=w['claim']['found'];wanted=t['claims'][::1-2*j]
                if not cl:err='unparsed'
                elif cl==wanted:err='accurate'
                elif cl==wanted[::-1]:err='swapped'
                elif cl[0]==cl[1]:err='both_same'
                else:err='unlisted_or_one_wrong'
                positions[arm+'/'+r['style']+'/'+err]+=1
                detail_rows.append(dict(id=k,arm=arm,order=j,code=err,line2_match=w['claim']['reference_line'],direction=w['k']))
    assert len(detail_rows)==432
    write(tab/'case-classifications.json',detailed)
    write(tab/'claim-error-classes.json',detail_rows)
    extra=dict(protocol=pin(),operation='secondary_report_only',primary=hashfile(tab/'metrics.json'),
       cases=hashfile(tab/'case-classifications.json'),orientations=hashfile(tab/'claim-error-classes.json'),arm_input_parity=counts_same,
       conditional=factors,front_view_transitions=movements,front_both_variant_transitions=both,
       front_by_family=by_family,categories=positions,untrained_control_failures=failures,raw_to_control=cross(native,controls),
       front_post=counts(rows24,'post'),front_pre=counts(rows24,'control'),script=hashfile(Path(__file__)))
    write(tab/'mechanism.json',extra)
    print(compact({k:extra[k]for k in ['arm_input_parity','raw_to_control','front_view_transitions']}))
if __name__=='__main__':analyze()
